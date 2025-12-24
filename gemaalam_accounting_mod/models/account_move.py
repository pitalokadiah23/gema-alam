from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class AccountMove(models.Model):
    _inherit = 'account.move'

    bill_reference_id = fields.Many2one('bill.reference', string='Reference')
    bill_voucher_line_ids = fields.One2many('bill.voucher.line', 'bill_id', string='Bill Voucher')
    is_reimburse = fields.Boolean(string='Is Reimburse')
    voucher_total_amount = fields.Monetary(compute='_compute_voucher_total_amount', string='Voucher Total Amount', store=True)
    bill_voucher_total_amount = fields.Monetary(compute='_compute_bill_voucher_total_amount', string='Bill Voucher Total Amount', store=True)
    # additional field from inherited view of equip3_accounting_salepurchase_operation
    # is_from_so = fields.Boolean(string="Is from SO", default=False)
    # kurs_hedging = fields.Boolean(string='Kurs Hedging', compute='_compute_kurs_hedging')
    # count_so = fields.Integer(string="Count SO", compute="_compute_count_so")
    # count_do = fields.Integer(string="Count DO", compute="_compute_count_do")
    remarks_user = fields.Char(string='Remarks')
    voucher_id = fields.Many2one(
        'account.pettycash.voucher.wizard',
        string="Petty Cash Voucher",
        ondelete="set null"
    )
    
    @api.depends(
        'total_ppn',
        'total_pph',
        'line_ids.debit',
        'line_ids.credit',
        'line_ids.amount_currency',
    )
    def _compute_amount(self):
        super()._compute_amount()

        for move in self:
            if not move.is_invoice(include_receipts=True):
                continue

            # Total pajak custom
            custom_tax = move.total_ppn + move.total_pph

            # Inject ke amount_tax
            move.amount_tax = custom_tax
            move.amount_tax_signed = -custom_tax

            # Recompute total
            move.amount_total = move.amount_untaxed + custom_tax
            move.amount_total_signed = (
                abs(move.amount_total)
                if move.move_type == 'entry'
                else -move.amount_total
            )

    
    @api.onchange('bill_reference_id')
    def _onchange_is_reimburse(self):
        for record in self:
            record.is_reimburse = (
                record.bill_reference_id.request_type == 'reimburse'
                if record.bill_reference_id else False
            )
    
    @api.depends('bill_voucher_line_ids')
    def _compute_voucher_total_amount(self):
        for record in self:
            record.voucher_total_amount = sum(line.amount for line in record.bill_voucher_line_ids)
    
    @api.depends('voucher_total_amount')
    def _compute_bill_voucher_total_amount(self):
        for record in self:
            record.bill_voucher_total_amount = record.amount_total - record.voucher_total_amount

    def action_post(self):
        res = super().action_post()
        if self.move_type == 'in_invoice' and self.is_reimburse:
            if len(self.bill_voucher_line_ids) > 0:
                for line in self.bill_voucher_line_ids:
                    line.voucher_id.bill_id = self.id
        return res
    
    # function from equip3_accounting_salepurchase_operation
    # def action_view_journal_entries_from_do(self):
    #     """Fetch journal entries related to the Delivery Order (DO)."""
    #     self.ensure_one()

    #     # Fetch journal entries from related Delivery Orders
    #     journal_entries = self.env['account.move'].search([
    #         ('stock_move_id', 'in', self.picking_ids.mapped('move_lines').ids),
    #         ('move_type', '=', 'entry'),
    #     ])

    #     if not journal_entries:
    #         raise ValidationError(_("No journal entries found for the related Delivery Order."))

    #     # Redirect to the journal entries
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': _('Journal Entries'),
    #         'res_model': 'account.move',
    #         'view_mode': 'tree,form',
    #         'domain': [('id', 'in', journal_entries.ids)],
    #         'target': 'current',
    #     }

    
    # def write(self, vals):
    #     is_reimburse_moves = self.filtered(lambda m: m.is_reimburse)
    #     res = super().write(vals)

    #     if is_reimburse_moves:
    #         is_reimburse_moves._recompute_tax_lines()
    #     return res
    
    
class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    # additional field from inherited view of equip3_accounting_salepurchase_operation
    # credit_kurs_hedging = fields.Monetary('Credit Kurs Hedging', compute="_compute_value_kurs_hedging", currency_field='company_currency_id')
    # debit_kurs_hedging = fields.Monetary('Debit Kurs Hedging', compute="_compute_value_kurs_hedging", currency_field='company_currency_id')
    # kurs_hedging = fields.Boolean(string='Kurs Hedging', related="move_id.kurs_hedging")
    _sql_constraints = [
        (
            'check_amount_currency_balance_sign',
            '''CHECK(
                (
                    (currency_id != company_currency_id)
                    AND
                    (
                        (debit - credit <= 0 AND amount_currency <= 0)
                        OR
                        (debit - credit >= 0 AND amount_currency >= 0)
                    )
                )
            )''',
            "The amount expressed in the secondary currency must be positive when account is debited and negative when "
            "account is credited. If the currency is the same as the one from the company, this amount must strictly "
            "be equal to the balance."
        ),
    ]

    # # amount_ppn field formula in accounting_efaktur
    def get_subtotal_amount(self):
        sub_amount = self.quantity * self.price_unit
        if self.tax_ids.filtered(lambda t: t.amount_type == 'percent' and t.non_luxury_goods and t.price_include):
            sub_amount /= (1 + 11 / self.tax_ids.amount * self.tax_ids.amount / 100)
        elif self.tax_ids.filtered(lambda t: t.amount_type == 'percent' and not t.non_luxury_goods and t.price_include):
            sub_amount /= (1 + self.tax_ids.amount / 100)
        return sub_amount


    # @api.model
    # def _get_price_total_and_subtotal_model_tax_config(self, price_unit, quantity, discount, currency, product, partner, taxes, move_type, discount_amt, company):
    #     res = super(AccountMoveLine, self)._get_price_total_and_subtotal_model(price_unit=price_unit, quantity=quantity, discount=discount, currency=currency, product=product, partner=partner, taxes=taxes, move_type=move_type)
    #     force_sign = -1 if move_type in ('out_invoice', 'in_refund', 'out_receipt') else 1
    #     line_discount_price_unit = (price_unit * (1 - (discount / 100.0)))
    #     subtotal = quantity * line_discount_price_unit
    #     res_config = company.tax_discount_policy or False
    #     total_ppn = 0.00
    #     total_pph = 0.00
    #     res['price_tax'] = 0
    #     res['price_tax_discount'] = 0
    #     # res['price_total'] = subtotal
    #     # res['price_subtotal'] = subtotal
    #     sub_amount = self.get_subtotal_amount()
    #     res['price_subtotal'] = sub_amount - self.discount_amt
    #     if res_config == 'untax':
    #         subtotal = subtotal - discount_amt
    #         if taxes:
    #             taxes_res = taxes._origin.with_context(force_sign=force_sign).compute_all(subtotal, quantity=1, currency=currency, product=product, partner=partner, is_refund=move_type in ('out_refund', 'in_refund'))
    #             res['price_tax'] = sum(list(map(lambda x: x['amount'], taxes_res['taxes'])))
    #             if self.tax_ids.filtered(lambda t: t.amount_type == 'percent' and t.non_luxury_goods):
    #                 tax_data = self.tax_ids.filtered(lambda t: t.amount_type == 'percent' and t.non_luxury_goods)
    #                 res['price_tax'] += self.price_subtotal * (11 / tax_data.amount * tax_data.amount / 100)
    #             elif self.tax_ids.filtered(lambda t: t.amount_type == 'percent' and not t.non_luxury_goods):
    #                 tax_data = self.tax_ids.filtered(lambda t: t.amount_type == 'percent' and not t.non_luxury_goods)
    #                 res['price_tax'] += self.price_subtotal * (tax_data.amount / 100)

    #             res['price_tax_discount'] = sum(list(map(lambda x: x['amount'], taxes_res['taxes'])))
    #             taxes_res2 = taxes._origin.with_context(force_sign=force_sign, force_price_tax=True).compute_all(taxes_res['total_excluded'] - discount_amt, quantity=1, currency=currency, product=product, partner=partner, is_refund=move_type in ('out_refund', 'in_refund'))
    #             for tax_line in taxes_res['taxes']:
    #                 tax = self.env['account.tax'].browse(tax_line['id'])
    #                 amount = taxes_res2['total_included'] - taxes_res2['total_excluded']
    #                 if tax.is_ppn:
    #                     total_ppn += amount
    #                 elif tax.is_pph:
    #                     total_pph += amount
    #         #     res['price_subtotal'] = taxes_res['total_excluded']
    #         #     res['price_total'] = taxes_res['total_included']
    #         # else:
    #         #     res['price_total'] = subtotal
    #         #     res['price_subtotal'] = subtotal
    #     elif res_config == 'tax':
    #         if taxes:
    #             taxes_res = taxes._origin.with_context(force_sign=force_sign).compute_all(subtotal, quantity=1, currency=currency, product=product, partner=partner, is_refund=move_type in ('out_refund', 'in_refund'))                    
    #             # res['price_subtotal'] = taxes_res['total_excluded']
    #             # res['price_total'] = taxes_res['total_included'] - discount_amt
    #             disc_tax_include = 0
    #             tax_include = taxes.filtered(lambda r: r.price_include == True)
    #             if tax_include:
    #                 taxes_in = tax_include._origin.with_context(force_sign=force_sign).compute_all(discount_amt, quantity=1, currency=currency, product=product, partner=partner, is_refund=move_type in ('out_refund', 'in_refund'))
    #                 disc_tax_include = sum(list(map(lambda x: x['amount'], taxes_in['taxes'])))
    #                 # res['price_total'] = taxes_res['total_included'] - taxes_in['total_included']
    #             res['price_tax'] = sum(list(map(lambda x: x['amount'], taxes_res['taxes'])))
    #             res['price_tax_discount'] = sum(list(map(lambda x: x['amount'], taxes_res['taxes'])))
    #         # else:
    #         #     res['price_subtotal'] = subtotal
    #         #     res['price_total'] = subtotal - discount_amt     
    #     res['price_total'] = res['price_subtotal'] + res['price_tax']
    #     res['ppn_tax'] = total_ppn
    #     res['pph_tax'] = total_pph
    #     if currency:
    #         res = {k: currency.round(v) for k, v in res.items()}
    #     return res