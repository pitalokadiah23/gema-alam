from odoo import models, fields

class AccountTax(models.Model):
    _inherit = 'account.tax'

    pph_type = fields.Selection(
        selection_add=[
            ('PPH21', 'PPh 21'),
        ],
    )