from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class AccountPettycashVoucherhWizard(models.Model):
    _inherit = 'account.pettycash.voucher.wizard'

    partner_information = fields.Char(string='Partner Information')
    bill_reference_id = fields.Many2one('bill.reference', string='Reference')
    bill_id = fields.Many2one('account.move', string='Payment Reference')
    is_reimburse = fields.Boolean(string='Is Reimburse')
    total_amount = fields.Monetary(compute='_compute_total_amount', string='Voucher Total Amount', store=True)
    bill_amount = fields.Monetary('Bill Amount', related='bill_id.bill_voucher_total_amount')
    ba_ca_journal_id = fields.Many2one('account.journal', string='Bank/Cash Journal', related=False, readonly=False, domain="[('company_id', '=', company_id)]")
    currency_id = fields.Many2one('res.currency', string='Currency', related='company_id.currency_id',
                                  readonly=True, store=True)
    move_ids = fields.One2many('account.move', 'voucher_id', string="Generated Journal Entries", readonly=True)
    
    def action_generate_move(self):
        for voucher in self:
            # 1. Validasi minimal ada line
            if not voucher.voucher_line:
                raise UserError(_("Harus ada minimal satu line untuk petty cash."))

            # 2. Pastikan journal ada
            if not voucher.ba_ca_journal_id:
                raise UserError(_("Voucher harus terkait dengan BA/CA Journal."))

            # 3. Pastikan journal punya default account
            if not voucher.ba_ca_journal_id.default_account_id:
                raise UserError(_("Journal %s tidak punya Default Account.") % voucher.ba_ca_journal_id.display_name)

            line_ids = []

            # 4. Debit dari voucher_line
            for line in voucher.voucher_line:
                # Cek company account = company voucher
                if line.expense_account.company_id != voucher.company_id:
                    raise UserError(_(
                        "Account %s pada line '%s' bukan milik company %s."
                    ) % (
                        line.expense_account.display_name,
                        line.name or '/',
                        voucher.company_id.display_name
                    ))

                debit_line = (0, 0, {
                    'name': line.name or '/',
                    'account_id': line.expense_account.id,
                    'debit': self.total,
                    'credit': 0.0,
                })
                line_ids.append(debit_line)

            # 5. Credit ke journal default account
            default_account = voucher.ba_ca_journal_id.default_account_id
            if default_account.company_id != voucher.company_id:
                raise UserError(_(
                    "Default Account %s di journal %s bukan milik company %s."
                ) % (
                    default_account.display_name,
                    voucher.ba_ca_journal_id.display_name,
                    voucher.company_id.display_name
                ))

            credit_line = (0, 0, {
                'name': voucher.name or '/',
                'account_id': default_account.id,
                'debit': 0.0,
                'credit': voucher.total,
            })
            line_ids.append(credit_line)

            # 6. Buat account.move
            move_vals = {
                'journal_id': voucher.ba_ca_journal_id.id,
                'date': fields.Date.context_today(self),
                'ref': voucher.name or 'Petty Cash Voucher',
                'line_ids': line_ids,
                'voucher_id': voucher.id,   # supaya link ke move_ids jalan
                'company_id': voucher.company_id.id,
            }

            move = self.env['account.move'].create(move_vals)
            move.action_post()


    @api.depends('voucher_line')
    def _compute_total_amount(self):
        for record in self:
            record.total_amount = sum(line.amount for line in record.voucher_line)
    
    @api.onchange('bill_reference_id')
    def _onchange_is_reimburse(self):
        for record in self:
            record.is_reimburse = (
                record.bill_reference_id.request_type == 'reimburse'
                if record.bill_reference_id else False
            )

    @api.onchange('bill_reference_id', 'company_id')
    def _onchange_bill_reference_id(self):
        self.bill_id = False

        domain = [
            ('move_type', '=', 'in_invoice'),
            ('state', '=', 'posted'),
            ('company_id', '=', self.company_id.id),
        ]

        if self.bill_reference_id:
            domain.append(
                ('bill_reference_id', '=', self.bill_reference_id.id)
            )

        return {
            'domain': {
                'bill_id': domain
            }
        }


    def action_post(self):
        for record in self:
            bill = record.bill_id
            voucher_values = {
                'voucher_id': record.id,
                'voucher_name': record.voucher_name,
                'amount': record.total_amount,
            }
            if bill and record.bill_reference_id.request_type == 'non_reimburse':
                bill.bill_voucher_line_ids = [(0, 0, voucher_values)]
    
    def action_confirm(self):
        for rec in self:
            bill = rec.bill_id
            voucher_values = {
                'voucher_id': rec.id,
                'voucher_name': rec.voucher_name,
                'amount': rec.total_amount,
            }
            
            if bill and rec.bill_reference_id.request_type == 'non_reimburse':
                if rec.total_amount > rec.bill_amount:
                    raise ValidationError(_('Voucher Total Amount is bigger than Bill Amount! Please check again.'))
                bill.bill_voucher_line_ids = [(0, 0, voucher_values)]

            for line in rec.voucher_line:
                if not line.expense_account:
                    raise ValidationError('Fill the expense account!')
            rec.state = 'confirm'
            rec.expense_account_state = 'filled'
    
    def voucher_move_line_create(self, move_id, company_currency, current_currency):
        for line in self.voucher_line:
            if not line.amount:
                continue
            amount = (line.price_unit * line.quantity)
            # amount = self._convert(line.price_unit * line.quantity)
            move_line = self._prepare_voucher_move_line(line, amount, move_id, company_currency, current_currency)

            if (line.tax_ids):
                tax_group = line.tax_ids.compute_all(line.price_unit, line.currency_id, line.quantity, line.product_id,
                                                     self.partner_id)
                if move_line['debit']: move_line['debit'] = tax_group['total_excluded']
                if move_line['credit']: move_line['credit'] = tax_group['total_excluded']

                analytic_tag_ids = self.env['account.move'].browse(move_id).analytic_group_ids
                # if line.analytic_group_ids:
                #     analytic_tag_ids = line.analytic_group_ids
                # else:
                #     analytic_tag_ids = self.env['account.move'].browse(move_id).analytic_group_ids
                
                for tax_vals in tax_group['taxes']:
                    if tax_vals['amount']:
                        tax = self.env['account.tax'].browse([tax_vals['id']])
                        if not tax_vals['account_id']:
                            raise UserError(_('You have to setup account taxes for %s.' % tax_vals['name']))
                        account_id = (amount > 0 and tax_vals['account_id'])
                        if not account_id:
                            account_id = line.account_id.id
                        temp = {
                            'account_id': account_id,
                            'name': tax_vals['name'],
                            'tax_line_id': tax_vals['id'],
                            'move_id': move_id,
                            'date': self.date,
                            'partner_id': self.partner_id.partner_id.id,
                            'debit': self.voucher_type == 'sale' and self._convert(tax_vals['amount']) or 0.0,
                            'credit': self.voucher_type != 'sale' and self._convert(tax_vals['amount']) or 0.0,
                            'analytic_tag_ids': analytic_tag_ids,
                            'exclude_from_invoice_tab': True
                        }
                        
                        if company_currency != current_currency:
                            ctx = {}
                            if self.date:
                                ctx['date'] = self.date
                            temp['currency_id'] = current_currency
                            temp['amount_currency'] = tax_vals['amount']
                        else:
                            # When currencies are the same, ensure amount_currency matches the debit/credit amount exactly
                            temp['amount_currency'] = temp.get('debit', 0.0) - temp.get('credit', 0.0)
                        self.env['account.move.line'].create(temp)
            move_line['debit'] = self._convert(amount)
            res = self.env['account.move.line'].create(move_line)
        return res
    
    def _convert(self, amount):
        for rec in self:
            if rec.currency_id == rec.company_id.currency_id:
                return rec.currency_id._convert(amount, rec.company_id.currency_id, rec.company_id, rec.date or fields.Date.context_today(rec), round=False)
            else:
                raise UserError(_('No currency!'))
    
    def first_move_line_get(self, move_id, company_currency, current_currency):
        debit = credit = 0.0
        account_pettycash_id = self.env['account.pettycash'].browse([self._context.get('active_id')])
        if (self.voucher_type == 'sale' and self._convert(self.total) < 0.0) or (
                self.voucher_type == 'purchase' and self._convert(self.total) > 0.0):
            debit = self._convert(self.total)
        elif (self.voucher_type == 'sale' and self._convert(self.total) > 0.0) or (
                self.voucher_type == 'purchase' and self._convert(self.total) < 0.0):
            credit = self._convert(self.total)
        if debit < 0.0: debit = 0.0
        if credit < 0.0: credit = 0.0
        sign = debit - credit < 0 and -1 or 1
        # set the first line of the voucher

        analytic_tag_ids = self.env['account.move'].browse(move_id).analytic_group_ids
        # for line in self.voucher_line:
        #     if line.analytic_group_ids:
        #         analytic_tag_ids = line.analytic_group_ids
        #         break

        label_name = 'From Voucher: %s %s' % (self.voucher_name, self.name)

        move_line = {
            'ref': label_name,
            'name': label_name,
            'debit': debit,
            'credit': credit,
            'account_id': self.ba_ca_journal_id.default_account_id.id,
            'move_id': move_id,
            'journal_id': self.ba_ca_journal_id.id,
            'partner_id': self.partner_id.commercial_partner_id.id,
            'currency_id': company_currency != current_currency and current_currency or False,
            'amount_currency': (sign * abs(self.total)  # amount < 0 for refunds
                                if company_currency != current_currency else 0.0),
            'date': self.date,
            'analytic_tag_ids': analytic_tag_ids,
            'exclude_from_invoice_tab': True
        }

        return move_line
    
    def _prepare_voucher_move_line(self, line, amount, move_id, company_currency, current_currency):
        line_subtotal = line.amount
        if self.voucher_type == 'sale':
            line_subtotal = -1 * self._convert(line.amount)

        if (self.voucher_type == 'sale' and amount > 0.0) or (self.voucher_type == 'purchase' and amount < 0.0):
            debit = abs(amount)
            # debit = self._convert(abs(amount))
            credit = 0.0
        elif (self.voucher_type == 'sale' and amount < 0.0) or (self.voucher_type == 'purchase' and amount > 0.0):
            debit = 0.0
            # credit = self._convert(abs(amount))
            credit = abs(amount)

        analytic_tag_ids = self.env['account.move'].browse(move_id).analytic_group_ids
        # for line in self.voucher_line:
        #     if line.analytic_group_ids:
        #         analytic_tag_ids = line.analytic_group_ids
        #         break

        label_name = 'From Voucher: %s %s' % (self.voucher_name, self.name)
        name = line.name if line.name else label_name

        move_line = {
            'ref': label_name,
            'journal_id': self.ba_ca_journal_id.id,
            'name': name,
            'account_id': line.expense_account.id,
            'move_id': move_id,
            'quantity': line.quantity,
            'product_id': line.product_id.id,
            'partner_id': self.partner_id.commercial_partner_id.id,
            'credit': abs(amount) if credit > 0.0 else 0.0,
            'debit': abs(amount) if debit > 0.0 else 0.0,
            'date': self.date,
            'tax_ids': [(4, t.id) for t in line.tax_ids],
            'amount_currency': line_subtotal if current_currency != company_currency else 0.0,
            'currency_id': company_currency != current_currency and current_currency or False,
            'payment_id': self._context.get('payment_id'),
            'analytic_tag_ids': analytic_tag_ids
        }

        if company_currency != current_currency:
            ctx = {}
            if self.date:
                ctx['date'] = self.date
            move_line['amount_currency'] = amount
        return move_line
                    
