from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class StockLot(models.Model):
    _inherit = 'stock.lot'

    certificat_bio_num = fields.Char('N° Certificat Bio', tracking=True)
    certificat_bio_date = fields.Date('Date Certificat Bio', tracking=True)
    pays_destination_id = fields.Many2one(
        'res.country',
        string='Pays de destination',
        tracking=True,
    )
    is_eu_destination = fields.Boolean(
        'Destination Union européenne',
        compute='_compute_is_eu_destination',
        store=True,
    )

    analyse_ids = fields.One2many(
        'coop.analyse',
        'lot_id',
        string='Analyses laboratoire',
    )
    derniere_analyse_id = fields.Many2one(
        'coop.analyse',
        string='Dernière analyse',
        compute='_compute_analyse_status',
        store=True,
    )
    resultat_analyse = fields.Selection([
        ('en_attente', 'En attente'),
        ('conforme', 'Conforme'),
        ('non_conforme', 'Non conforme'),
    ], string="Résultat d'analyse", compute='_compute_analyse_status', store=True, default='en_attente')

    livraison_origine_ids = fields.Many2many(
        'coop.livraison',
        'coop_lot_livraison_rel',
        'lot_id',
        'livraison_id',
        string="Livraisons d'origine",
    )
    adherente_origine_ids = fields.Many2many(
        'coop.adherente',
        string="Adhérentes d'origine",
        compute='_compute_adherente_origine_ids',
    )
    export_state = fields.Selection([
        ('draft', 'En préparation'),
        ('ready', 'Prêt export'),
        ('exported', 'Exporté'),
    ], string='Statut export', default='draft', tracking=True)

    @api.depends('pays_destination_id')
    def _compute_is_eu_destination(self):
        eu_group = self.env.ref('base.europe', raise_if_not_found=False)
        eu_countries = eu_group.country_ids if eu_group else self.env['res.country']
        for rec in self:
            rec.is_eu_destination = bool(rec.pays_destination_id and rec.pays_destination_id in eu_countries)

    @api.depends('analyse_ids.date', 'analyse_ids.conforme', 'analyse_ids.state')
    def _compute_analyse_status(self):
        for rec in self:
            analyses = rec.analyse_ids.sorted(key=lambda a: (a.date or fields.Date.today(), a.id), reverse=True)
            validees = analyses.filtered(lambda a: a.state == 'done')
            cible = validees[:1] if validees else analyses[:1]
            rec.derniere_analyse_id = cible
            if not cible:
                rec.resultat_analyse = 'en_attente'
            elif cible.conforme:
                rec.resultat_analyse = 'conforme'
            else:
                rec.resultat_analyse = 'non_conforme'

    @api.depends('livraison_origine_ids', 'livraison_origine_ids.adherente_id')
    def _compute_adherente_origine_ids(self):
        for rec in self:
            rec.adherente_origine_ids = rec.livraison_origine_ids.mapped('adherente_id')

    @api.constrains('pays_destination_id', 'certificat_bio_num', 'certificat_bio_date')
    def _check_certificat_bio_eu(self):
        for rec in self:
            if rec.is_eu_destination and (not rec.certificat_bio_num or not rec.certificat_bio_date):
                raise ValidationError(
                    f"Le certificat bio (numéro et date) est obligatoire pour le lot {rec.name} "
                    f"destiné à un pays de l'Union européenne ({rec.pays_destination_id.name})."
                )

    def write(self, vals):
        export_fields = {
            'certificat_bio_num',
            'certificat_bio_date',
            'pays_destination_id',
            'livraison_origine_ids',
            'export_state',
        }
        if not self.env.su and (export_fields & set(vals.keys())):
            if not self.env.user.has_group('coop_export_lot.group_coop_qualite_user'):
                raise AccessError(
                    "Seuls les utilisateurs du groupe Qualité peuvent modifier les informations "
                    "export et traçabilité d'un lot."
                )
        return super().write(vals)

    def action_proposer_livraisons(self):
        """Propose les livraisons d'origine à partir des ordres de fabrication du lot."""
        MrpProduction = self.env['mrp.production']
        CoopLivraison = self.env['coop.livraison']

        for rec in self:
            productions = MrpProduction.search([
                '|',
                ('lot_producing_ids', 'in', rec.id),
                ('move_finished_ids.move_line_ids.lot_id', '=', rec.id),
            ])
            livraisons = CoopLivraison.browse()

            if productions:
                # 1. Si les lots de composants consommés portent déjà des livraisons d'origine, on les hérite
                comp_lots = productions.mapped('move_raw_ids.move_line_ids.lot_id')
                livraisons |= comp_lots.mapped('livraison_origine_ids')

                # 2. Sinon, on propose les livraisons validées/payées antérieures ou contemporaines de la fabrication
                if not livraisons:
                    max_date = max(
                        [(p.date_finished or p.date_start).date() for p in productions if (p.date_finished or p.date_start)],
                        default=fields.Date.context_today(self),
                    )
                    livraisons = CoopLivraison.search([
                        ('state', 'in', ('validated', 'paid')),
                        ('date', '<=', max_date),
                    ], order='date desc', limit=10)
            else:
                livraisons = CoopLivraison.search([
                    ('state', 'in', ('validated', 'paid')),
                ], order='date desc', limit=5)

            if not livraisons:
                raise UserError(
                    f"Aucune livraison validée ou payée trouvée à proposer pour le lot {rec.name}."
                )

            rec.livraison_origine_ids = [(4, liv.id) for liv in livraisons]
        return True

    def action_mark_ready(self):
        for rec in self:
            if rec.resultat_analyse != 'conforme':
                raise ValidationError(
                    f"Le lot {rec.name} ne peut pas être marqué prêt pour l'export : "
                    "une analyse conforme (acidité ≤ 0,8 %) est requise."
                )
            if rec.is_eu_destination and (not rec.certificat_bio_num or not rec.certificat_bio_date):
                raise ValidationError(
                    f"Le certificat bio (numéro et date) est obligatoire pour {rec.pays_destination_id.name}."
                )
            rec.export_state = 'ready'
        return True

    def action_mark_exported(self):
        for rec in self:
            if rec.resultat_analyse != 'conforme':
                raise ValidationError(
                    f"Un lot non conforme ({rec.name}) ne peut pas être exporté."
                )
            if rec.is_eu_destination and (not rec.certificat_bio_num or not rec.certificat_bio_date):
                raise ValidationError(
                    f"Le certificat bio (numéro et date) est obligatoire pour {rec.pays_destination_id.name}."
                )
            rec.export_state = 'exported'
        return True

    def action_reset_draft(self):
        self.write({'export_state': 'draft'})
        return True

    def get_tracabilite_adherentes_summary(self):
        """Retourne la synthèse par adhérente pour la fiche PDF de traçabilité du lot."""
        self.ensure_one()
        summary = {}
        for liv in self.livraison_origine_ids.sorted('date'):
            adh = liv.adherente_id
            if adh.id not in summary:
                summary[adh.id] = {
                    'adherente': adh,
                    'poids_total': 0.0,
                    'nb_livraisons': 0,
                    'qualites': set(),
                }
            summary[adh.id]['poids_total'] += liv.poids
            summary[adh.id]['nb_livraisons'] += 1
            summary[adh.id]['qualites'].add(liv.qualite)

        result = []
        for item in summary.values():
            item['qualites_str'] = ', '.join(sorted(item['qualites']))
            result.append(item)
        return sorted(result, key=lambda x: x['adherente'].code or '')
