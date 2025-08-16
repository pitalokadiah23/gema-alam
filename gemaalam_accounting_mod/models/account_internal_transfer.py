from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class AccountInternalTransfer(models.Model):
    _inherit = "account.internal.transfer"

    bill_id = fields.Many2one('account.move', string='Payment Reference', domain="[('move_type', '=', 'in_invoice'), ('state', '=', 'posted')]")