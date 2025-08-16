from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class accountmultipaymentcredit(models.Model):
    _inherit = "account.multipayment.credit"

    ref = fields.Char('Invoice Number', related="invoice_id.ref")