from odoo import models, fields, api, _

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    # additional field from inherited view of equip3_accounting_salepurchase_operation
    # credit_kurs_hedging = fields.Monetary('Credit Kurs Hedging', compute="_compute_value_kurs_hedging", currency_field='company_currency_id')
    # debit_kurs_hedging = fields.Monetary('Debit Kurs Hedging', compute="_compute_value_kurs_hedging", currency_field='company_currency_id')
    # kurs_hedging = fields.Boolean(string='Kurs Hedging', related="move_id.kurs_hedging")

    extra_line_details = fields.Text(
        string="Details",
        compute="_compute_extra_line_details",
        store=True,
        readonly=True,  
    )
    diameter_volume = fields.Char(copy=True)
    volume_invoice = fields.Float(string="Volume (M3)")
    quantity_invoice = fields.Float(string="Quantity")
    @api.depends("move_id.write_date", "product_id")
    def _compute_extra_line_details(self):
        for line in self:
            details = False
            picking_ids = getattr(line.move_id, 'picking_ids', False)  
            if picking_ids:
                stock_moves = picking_ids.mapped("move_ids_without_package")
                sm_line = stock_moves.filtered(lambda m: m.product_id == line.product_id)
                if sm_line:
                    details = sm_line[0].extra_line_details
            line.extra_line_details = details

    # --- What you actually need ---
    @api.onchange("volume_invoice")
    def _onchange_volume_invoice_set_qty(self):
        for line in self:
            if getattr(line, 'display_type', False):
                continue
            line.quantity = line.volume_invoice or 0.0

    # Keep server-side in sync too (imported data, RPC writes, etc.)
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'volume_invoice' in vals and 'quantity' not in vals:
                vals['quantity'] = vals['volume_invoice'] or 0.0
        return super().create(vals_list)

    def write(self, vals):
        if 'volume_invoice' in vals and 'quantity' not in vals:
            vals = dict(vals)  # avoid mutating original
            vals['quantity'] = vals['volume_invoice'] or 0.0
        return super().write(vals)