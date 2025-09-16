from odoo import models, fields, api, _

class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    extra_line_details = fields.Text(string="Details")