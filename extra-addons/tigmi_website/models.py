from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    x_tigmi_featured = fields.Boolean(string="Sélection TIGMI")
    x_tigmi_category = fields.Char(string="Catégorie TIGMI")
