from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class AccountMove(models.Model):
    _inherit = 'account.move'

    amt_in_words = fields.Char(
        string="Amount in Words (ID)",
        compute="_compute_amt_in_words",
        store=True
    )

    is_use_idn_words = fields.Boolean(
        string="Use Indonesian Amount to Words",
        default=False
    )


    @api.model
    def create(self, vals):
        if vals.get('ref'):
            vals['ref'] = vals['ref'].upper()
        move = super(AccountMove, self).create(vals)
        move._check_duplicate_vendor_ref()
        return move

    def write(self, vals):
        if vals.get('voucher_id'):
            voucher_wizard_validator = self.env['account.pettycash.voucher.wizard'].search([('id','=',int(vals.get('voucher_id')))])
            if not voucher_wizard_validator:
                vals['voucher_id'] = False
        if vals.get('ref'):
            vals['ref'] = vals['ref'].upper()
        res = super(AccountMove, self).write(vals)
        self._check_duplicate_vendor_ref()
        return res

    def _check_duplicate_vendor_ref(self):
        for record in self:
            if (
                record.move_type == 'in_invoice' and
                record.ref
            ):
                domain = [
                    ('id', '!=', record.id),
                    ('move_type', '=', 'in_invoice'),
                    ('ref', '=', record.ref),
                    # ('partner_id', '=', record.partner_id.id),
                    ('state', '!=', 'cancel')
                ]
                if self.search_count(domain):
                    raise ValidationError(
                        _("A vendor bill with reference '%s' already exists for this vendor.") % record.ref
                    )

    def _amount_to_text_id(self, amount):
        units = ["", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh", "Delapan", "Sembilan"]
        scales = ["", "Ribu", "Juta", "Milyar", "Triliun"]

        def split_thousands(n):
            while n > 0:
                yield n % 1000
                n //= 1000

        def convert_triplet(n):
            words = []
            hundreds, remainder = divmod(n, 100)
            tens, units_digit = divmod(remainder, 10)

            if hundreds:
                if hundreds == 1:
                    words.append("Seratus")
                elif 0 < hundreds < len(units):
                    words.append(units[hundreds] + " Ratus")

            if tens:
                if tens == 1:
                    if units_digit == 0:
                        words.append("Sepuluh")
                    elif units_digit == 1:
                        words.append("Sebelas")
                    else:
                        words.append(units[units_digit] + " Belas")
                else:
                    words.append(units[tens] + " Puluh")
                    if units_digit:
                        words.append(units[units_digit])
            elif units_digit:
                words.append(units[units_digit])

            return " ".join(words)

        negative = amount < 0
        amount = abs(amount)

        main = int(amount)
        fractional = int(round((amount - main) * 100))

        if main == 0:
            main_words = "Nol"
        else:
            parts = list(split_thousands(main))
            word_parts = []
            for i, part in enumerate(parts):
                if part == 0:
                    continue
                words = convert_triplet(part)
                scale = scales[i] if i < len(scales) else ""
                if i == 1 and part == 1:
                    words = "Seribu"
                    scale = ""
                if scale:
                    word_parts.insert(0, f"{words} {scale}")
                else:
                    word_parts.insert(0, words)
            main_words = " ".join(word_parts)

        result = main_words.strip()

        if fractional > 0:
            fractional_words = convert_triplet(fractional)
            result += f" {fractional_words} Sen"

        if negative:
            result = "Minus " + result

        return result

    @api.depends('amount_total', 'invoice_line_ids.price_subtotal', 'is_use_idn_words')
    def _compute_amt_in_words(self):
        for record in self:
            record.amt_in_words = record._amount_to_text_id(record.amount_total)