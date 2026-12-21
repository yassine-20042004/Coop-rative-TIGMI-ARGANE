from odoo import api, fields, models
from odoo.exceptions import ValidationError


class CoopAnalyse(models.Model):
    _name = 'coop.analyse'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Analyse laboratoire d'un lot d'huile d'argan"
    _order = 'date desc, id desc'

    name = fields.Char(
        'Référence analyse',
        required=True,
        copy=False,
        readonly=True,
        default='Nouveau',
    )
    lot_id = fields.Many2one(
        'stock.lot',
        string='Lot',
        required=True,
        index=True,
        ondelete='cascade',
        tracking=True,
    )
    product_id = fields.Many2one(
        related='lot_id.product_id',
        string='Produit',
        store=True,
        readonly=True,
    )
    laboratoire = fields.Char('Laboratoire', required=True, tracking=True)
    date = fields.Date(
        "Date d'analyse",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    acidite = fields.Float('Acidité (%)', digits=(5, 3), required=True, tracking=True)
    indice_peroxyde = fields.Float('Indice de peroxyde (meq O2/kg)', digits=(6, 2))
    conforme = fields.Boolean(
        'Conforme',
        compute='_compute_conforme',
        store=True,
        help="Un lot est conforme si son acidité est inférieure ou égale à 0,8 %.",
    )
    state = fields.Selection([
        ('draft', 'En cours'),
        ('done', 'Validée'),
    ], string='État', default='draft', required=True, copy=False, tracking=True)
    remarques = fields.Text('Remarques')

    @api.depends('acidite')
    def _compute_conforme(self):
        for rec in self:
            rec.conforme = rec.acidite is not False and rec.acidite <= 0.8

    @api.constrains('acidite')
    def _check_acidite(self):
        for rec in self:
            if rec.acidite < 0:
                raise ValidationError("Le taux d'acidité ne peut pas être négatif.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nouveau') == 'Nouveau':
                vals['name'] = self.env['ir.sequence'].next_by_code('coop.analyse') or 'Nouveau'
        return super().create(vals_list)

    def action_valider(self):
        self.write({'state': 'done'})
        return True

    def action_remettre_en_cours(self):
        self.write({'state': 'draft'})
        return True
