from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    figure_fields = fields.Char(string="Figure")
    index_fields = fields.Char(string="Index")