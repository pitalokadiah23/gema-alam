from odoo import api, fields, models, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'


    delivery_order_fields = fields.Char(string="Delivery Order Vendor")


class StockMove(models.Model):
    _inherit = 'stock.move'

    figure_fields = fields.Char(related="product_id.figure_fields")
    index_fields = fields.Char(related="product_id.index_fields")
    delivery_order_fields = fields.Char(string="Delivery Order Vendor")
    extra_line_details = fields.Text(
        string="Details",
        compute="_compute_extra_line_details",
        inverse="_inverse_extra_line_details",
        store=True,
        readonly=False,   
    )

    @api.depends("origin", "product_id")
    def _compute_extra_line_details(self):
        for move in self:
            details = False
            if move.origin:
                purchase = self.env["purchase.order"].search([("name", "=", move.origin)], limit=1)
                if purchase:
                    po_line = purchase.order_line.filtered(lambda l: l.product_id == move.product_id)
                    if po_line:
                        details = po_line[0].extra_line_details
            move.extra_line_details = details

    def _inverse_extra_line_details(self):
        for move in self:
            if move.origin and move.extra_line_details:
                purchase = self.env["purchase.order"].search([("name", "=", move.origin)], limit=1)
                if purchase:
                    po_line = purchase.order_line.filtered(lambda l: l.product_id == move.product_id)
                    if po_line:
                        po_line[0].extra_line_details = move.extra_line_details