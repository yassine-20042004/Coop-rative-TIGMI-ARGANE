from datetime import date
from odoo import api, fields, models
from odoo.exceptions import UserError


class CoopAdherente(models.Model):
    _name = 'coop.adherente'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Adhérente de la coopérative'
    _order = 'code asc, name asc'

    code = fields.Char(
        'N° Adhérente',
        required=True,
        copy=False,
        readonly=True,
        default='Nouveau',
    )
    name = fields.Char('Nom complet', required=True, tracking=True)
    cin = fields.Char('CIN', required=True, tracking=True)
    douar = fields.Char('Douar', tracking=True)
    phone = fields.Char('Téléphone')
    date_adhesion = fields.Date(
        "Date d'adhésion",
        required=True,
        default=fields.Date.context_today,
    )
    active = fields.Boolean('Active', default=True)
    cotisation_payee = fields.Boolean(
        'Cotisation payée',
        default=False,
        tracking=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='Compte portail',
        help="Utilisateur portail permettant à l'adhérente de consulter ses livraisons.",
    )
    livraison_ids = fields.One2many(
        'coop.livraison',
        'adherente_id',
        string='Livraisons',
    )

    livraison_count = fields.Integer(
        'Nombre de livraisons',
        compute='_compute_totaux',
        store=True,
    )
    total_poids = fields.Float(
        'Total livré (kg)',
        digits=(12, 2),
        compute='_compute_totaux',
        store=True,
    )
    total_a_payer = fields.Float(
        'Montant à payer (MAD)',
        digits=(12, 2),
        compute='_compute_totaux',
        store=True,
    )
    total_paye = fields.Float(
        'Total payé (MAD)',
        digits=(12, 2),
        compute='_compute_totaux',
        store=True,
    )

    _sql_constraints = [
        ('cin_uniq', 'UNIQUE(cin)', 'Une adhérente avec ce numéro de CIN existe déjà.'),
        ('code_uniq', 'UNIQUE(code)', "Ce numéro d'adhérente existe déjà."),
    ]

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for rec in self:
            if rec.code and rec.code != 'Nouveau':
                rec.display_name = f"[{rec.code}] {rec.name or ''}".strip()
            else:
                rec.display_name = rec.name or ''

    @api.depends('livraison_ids.poids', 'livraison_ids.montant', 'livraison_ids.state')
    def _compute_totaux(self):
        for rec in self:
            livraisons = rec.livraison_ids
            rec.livraison_count = len(livraisons)
            rec.total_poids = sum(livraisons.filtered(lambda l: l.state != 'draft').mapped('poids'))
            rec.total_a_payer = sum(livraisons.filtered(lambda l: l.state == 'validated').mapped('montant'))
            rec.total_paye = sum(livraisons.filtered(lambda l: l.state == 'paid').mapped('montant'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('code', 'Nouveau') == 'Nouveau':
                vals['code'] = self.env['ir.sequence'].next_by_code('coop.adherente') or 'Nouveau'
        return super().create(vals_list)

    def action_payer_livraisons_mois(self):
        """Regroupe et paie les livraisons validées du mois pour chaque adhérente sélectionnée."""
        today = fields.Date.context_today(self)
        for rec in self:
            validees = rec.livraison_ids.filtered(lambda l: l.state == 'validated')
            if not validees:
                raise UserError(f"Aucune livraison validée à payer pour {rec.display_name}.")

            # Priorité au mois courant ; sinon on prend le mois le plus récent ayant des livraisons validées
            cible_mois = (today.year, today.month)
            livraisons_mois = validees.filtered(lambda l: l.date and (l.date.year, l.date.month) == cible_mois)
            if not livraisons_mois:
                latest_date = max(validees.mapped('date'))
                cible_mois = (latest_date.year, latest_date.month)
                livraisons_mois = validees.filtered(lambda l: l.date and (l.date.year, l.date.month) == cible_mois)

            livraisons_mois.with_context(allow_state_transition=True).write({
                'state': 'paid',
                'date_paiement': today,
            })
            total_kg = sum(livraisons_mois.mapped('poids'))
            total_mad = sum(livraisons_mois.mapped('montant'))
            rec.message_post(
                body=(
                    f"Paiement groupé du mois {cible_mois[1]:02d}/{cible_mois[0]} : "
                    f"{len(livraisons_mois)} livraison(s), {total_kg:.2f} kg pour {total_mad:.2f} MAD."
                )
            )
        return True

    def get_releve_mensuel_data(self):
        """Prépare les données groupées par mois pour le rapport PDF de relevé mensuel."""
        self.ensure_one()
        livraisons = self.livraison_ids.filtered(lambda l: l.state in ('validated', 'paid')).sorted('date')
        mois_map = {}
        for liv in livraisons:
            key = (liv.date.year, liv.date.month)
            if key not in mois_map:
                mois_map[key] = {
                    'label': liv.date.strftime('%m/%Y'),
                    'livraisons': self.env['coop.livraison'],
                    'total_poids': 0.0,
                    'total_montant': 0.0,
                    'montant_paye': 0.0,
                    'montant_du': 0.0,
                }
            bucket = mois_map[key]
            bucket['livraisons'] |= liv
            bucket['total_poids'] += liv.poids
            bucket['total_montant'] += liv.montant
            if liv.state == 'paid':
                bucket['montant_paye'] += liv.montant
            else:
                bucket['montant_du'] += liv.montant
        return [mois_map[k] for k in sorted(mois_map.keys())]
