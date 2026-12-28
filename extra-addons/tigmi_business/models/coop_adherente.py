from odoo import fields, models


class CoopAdherente(models.Model):
    _inherit = 'coop.adherente'

    partner_id = fields.Many2one('res.partner', string="Contact associé", copy=False)
