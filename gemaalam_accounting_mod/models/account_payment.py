from odoo import models, api, _
from odoo.exceptions import ValidationError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    @api.model
    def create(self, vals_list):
        payments = super().create(vals_list)

        for payment in payments:
            if payment.destination_account_id:
                continue

            invoice = payment.approval_invoice_id or payment.invoice_origin_ids[:1]
            if not invoice:
                continue

            partner = invoice.partner_id
            if not partner:
                continue

            if payment.payment_type == 'outbound':
                dest_account = partner.property_account_payable_id
            else:
                dest_account = partner.property_account_receivable_id

            if not dest_account:
                raise ValidationError(_(
                    "Destination Account is empty and partner %s has no payable/receivable account set."
                ) % partner.display_name)

            payment.destination_account_id = dest_account.id

        return payments
