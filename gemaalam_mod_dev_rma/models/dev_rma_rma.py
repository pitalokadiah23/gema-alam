from odoo import api, fields, models, _
from odoo.exceptions import UserError

class DevRmaRma(models.Model):
    _inherit = "dev.rma.rma"

    invoice_supplier = fields.Char('Invoice Supplier')
    bill_id = fields.Many2one(
        'account.move',
        string="Invoice Supplier",
        domain=lambda self: [
            ('move_type', '=', 'in_invoice'),
            ('state', '=', 'posted'),
            ('partner_id','=', self.partner_id.id)
            # ('branch_id', '=', self.branch_id.id)
        ]
    )

    @api.constrains('location_id')
    def contsrains_for_location_id(self):
        for data in self:
            if not data.location_id:
                raise UserError(_("Location Cannot be Empty"))
                

    @api.onchange('partner_id', 'branch_id')
    def _onchange_partner_or_branch(self):
        if not self.partner_id and not self.branch_id:
            return {'domain': {'bill_id': []}}
        domain = [
            ('move_type', '=', 'in_invoice'),
            ('state', '=', 'posted'),
        ]
        if self.partner_id:
            domain.append(('partner_id', '=', self.partner_id.id))
        if self.branch_id:
            domain.append(('branch_id', '=', self.branch_id.id))
        return {'domain': {'bill_id': domain}}