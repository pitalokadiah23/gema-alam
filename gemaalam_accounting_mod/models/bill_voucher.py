from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class BillVoucherLine(models.Model):
    _name = 'bill.voucher.line'
    _description = 'Bill Voucher Line'

    bill_id = fields.Many2one('account.move', string='Bill')
    voucher_id = fields.Many2one('account.pettycash.voucher.wizard', string='Voucher', domain="[('is_reimburse', '=', True), ('state', '=', 'confirm'), ('bill_id', '=', False)]")
    voucher_name = fields.Char('Voucher Name', related="voucher_id.voucher_name", store=True)
    amount = fields.Monetary('Voucher Amount', related="voucher_id.total_amount", store=True)
    currency_id = fields.Many2one('res.currency', string='Currency', related='voucher_id.currency_id', store=True)
    is_reimburse = fields.Boolean(string='Is Reimburse', related='bill_id.is_reimburse')

    # @api.onchange('bill_id')
    # def _onchange_is_reimburse(self):
    #     domain = []
    #     if self.bill_id and self.bill_id.is_reimburse:
    #         domain = [('is_reimburse', '=', True), ('state', '=', 'confirm'), ('bill_id', '=', False)]
    #     return {'domain': {'voucher_id': domain}}
    
    @api.model
    def create(self, vals):
        res = super().create(vals)
        if res.bill_id and res.bill_id.is_reimburse:
            for record in res.voucher_id:
                local_context = dict(self._context)
                company_currency = res.voucher_id.ba_ca_journal_id.company_id.currency_id.id
                current_currency = res.voucher_id.currency_id.id or company_currency
                # we select the context to use accordingly if it's a multicurrency case or not
                # But for the operations made by _convert, we always need to give the date in the context
                ctx = local_context.copy()
                ctx['date'] = res.voucher_id.date
                ctx['check_move_validity'] = False

                self.env['account.move.line'].with_context(ctx).create(
                    res.voucher_id.with_context(ctx).first_move_line_get(res.bill_id.id, company_currency, current_currency))
                    
                record.with_context(ctx).voucher_move_line_create(res.bill_id.id, company_currency, current_currency)

            # res.bill_id._recompute_tax_lines()
            # invoice_lines = []
            # for record in res.voucher_id:
            #     for line in record.voucher_line:
            #         invoice_line_values = {
            #             'product_id': line.product_id.id or False,
            #             'name': line.name,
            #             'quantity': line.quantity,
            #             'price_unit': line.price_unit,
            #             'analytic_tag_ids': [(6, 0, res.bill_id.analytic_group_ids.ids)],
            #             'tax_ids': [(6, 0, line.tax_ids.ids)],
            #             'price_tax': line.taxes,
            #         }
            #         invoice_lines.append((0, 0, invoice_line_values))

            # # Update invoice lines using context to skip move validity check
            # res.bill_id.with_context(check_move_validity=False).write({
            #     'invoice_line_ids': invoice_lines
            # })

            # # Force recompute to ensure the journal entries are correct
            # res.bill_id._onchange_invoice_line_ids()
            # res.bill_id._recompute_dynamic_lines(recompute_all_taxes=True)

        return res



class AccountPettycashVoucherhWizardLine(models.Model):
    _inherit = 'account.pettycash.voucher.wizard.line'

    product_id = fields.Many2one('product.product', string='Product', domain="[('company_id','=',company_id)]")