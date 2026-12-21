from calendar import monthrange
from datetime import date
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class CoopLivraison(models.Model):
    _name = 'coop.livraison'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Livraison de noix d'argan"
    _order = 'date desc, id desc'

    name = fields.Char(
        'Référence',
        required=True,
        copy=False,
        readonly=True,
        default='Nouveau',
    )
    adherente_id = fields.Many2one(
        'coop.adherente',
        string='Adhérente',
        required=True,
        index=True,
        ondelete='restrict',
        tracking=True,
    )
    date = fields.Date(
        'Date de livraison',
        required=True,
        default=fields.Date.context_today,
        index=True,
        tracking=True,
    )
    poids = fields.Float('Poids (kg)', digits=(10, 2), required=True, tracking=True)
    qualite = fields.Selection([
        ('A', 'Qualité A'),
        ('B', 'Qualité B'),
        ('C', 'Qualité C'),
    ], string='Qualité', required=True, default='A', tracking=True)

    bareme_id = fields.Many2one(
        'coop.bareme',
        string='Barème appliqué',
        compute='_compute_montant',
        store=True,
    )
    prix_kg = fields.Float(
        'Prix au kg (MAD)',
        digits=(10, 2),
        compute='_compute_montant',
        store=True,
    )
    montant = fields.Float(
        'Montant (MAD)',
        digits=(10, 2),
        compute='_compute_montant',
        store=True,
    )
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('validated', 'Validée'),
        ('paid', 'Payée'),
    ], string='État', default='draft', required=True, copy=False, tracking=True)
    date_paiement = fields.Date('Date de paiement', readonly=True, copy=False)
    notes = fields.Text('Observations')

    @api.depends('poids', 'qualite', 'date')
    def _compute_montant(self):
        Bareme = self.env['coop.bareme']
        for rec in self:
            bareme = Bareme.get_bareme_en_vigueur(rec.qualite, rec.date)
            rec.bareme_id = bareme
            rec.prix_kg = bareme.prix_kg if bareme else 0.0
            rec.montant = (rec.poids or 0.0) * rec.prix_kg

    @api.constrains('poids')
    def _check_poids(self):
        for rec in self:
            if rec.poids <= 0:
                raise ValidationError("Le poids livré doit être strictement positif.")

    @api.constrains('adherente_id')
    def _check_cotisation_adherente(self):
        for rec in self:
            if rec.adherente_id and not rec.adherente_id.cotisation_payee:
                raise ValidationError(
                    f"L'adhérente {rec.adherente_id.display_name} n'a pas encore réglé sa cotisation "
                    "et ne peut donc pas effectuer de livraison."
                )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nouveau') == 'Nouveau':
                vals['name'] = self.env['ir.sequence'].next_by_code('coop.livraison') or 'Nouveau'
        return super().create(vals_list)

    def write(self, vals):
        protected_fields = {'adherente_id', 'date', 'poids', 'qualite', 'state', 'date_paiement', 'notes'}
        if not self.env.context.get('allow_state_transition') and (protected_fields & set(vals.keys())):
            locked = self.filtered(lambda l: l.state != 'draft')
            if locked:
                raise UserError(
                    "Une livraison validée ou payée ne peut plus être modifiée "
                    f"({', '.join(locked.mapped('name'))})."
                )
        return super().write(vals)

    def unlink(self):
        locked = self.filtered(lambda l: l.state != 'draft')
        if locked:
            raise UserError(
                "Impossible de supprimer une livraison déjà validée ou payée "
                f"({', '.join(locked.mapped('name'))})."
            )
        return super().unlink()

    def action_valider(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError("Seule une livraison en brouillon peut être validée.")
            if not rec.adherente_id.cotisation_payee:
                raise ValidationError(
                    f"La cotisation de {rec.adherente_id.display_name} n'est pas payée."
                )
            if not rec.bareme_id or rec.prix_kg <= 0:
                raise ValidationError(
                    f"Aucun barème en vigueur trouvé pour la qualité {rec.qualite} à la date du {rec.date}."
                )
            rec.with_context(allow_state_transition=True).write({'state': 'validated'})
        return True

    def action_payer(self):
        """Regroupe et paie toutes les livraisons validées du mois pour chaque couple (adhérente, mois)."""
        today = fields.Date.context_today(self)
        validees = self.filtered(lambda l: l.state == 'validated')
        if not validees:
            raise UserError("Veuillez sélectionner au moins une livraison à l'état « Validée ».")

        processed_keys = set()
        for rec in validees:
            key = (rec.adherente_id.id, rec.date.year, rec.date.month)
            if key in processed_keys:
                continue
            processed_keys.add(key)

            last_day = monthrange(rec.date.year, rec.date.month)[1]
            date_start = date(rec.date.year, rec.date.month, 1)
            date_end = date(rec.date.year, rec.date.month, last_day)

            livraisons_mois = self.search([
                ('adherente_id', '=', rec.adherente_id.id),
                ('state', '=', 'validated'),
                ('date', '>=', date_start),
                ('date', '<=', date_end),
            ])
            if livraisons_mois:
                livraisons_mois.with_context(allow_state_transition=True).write({
                    'state': 'paid',
                    'date_paiement': today,
                })
                total_kg = sum(livraisons_mois.mapped('poids'))
                total_mad = sum(livraisons_mois.mapped('montant'))
                rec.adherente_id.message_post(
                    body=(
                        f"Paiement groupé ({rec.date.strftime('%m/%Y')}) : "
                        f"{len(livraisons_mois)} livraison(s), {total_kg:.2f} kg pour {total_mad:.2f} MAD."
                    )
                )
        return True
