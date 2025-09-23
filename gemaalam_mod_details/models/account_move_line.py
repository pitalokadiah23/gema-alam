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
    diameter_volume = fields.Char(string="Volume (m3)", copy=True)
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