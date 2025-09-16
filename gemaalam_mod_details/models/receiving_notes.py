from odoo import api, fields, models, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    extra_line_details = fields.Text(
        string="Details",
        readonly=False,   
    )


class StockMove(models.Model):
    _inherit = 'stock.move'

    extra_line_details = fields.Text(
        string="Details",
        compute="_compute_extra_line_details",
        store=True,
        readonly=False,   
    )

    @api.depends("origin", "product_id")
    def _compute_extra_line_details(self):
        for move in self:
            if not move.extra_line_details and move.origin:
                purchase = self.env["purchase.order"].search([("name", "=", move.origin)], limit=1)
                if purchase:
                    details_list = [
                        line.extra_line_details
                        for line in purchase.order_line
                        if line.product_id == move.product_id and line.extra_line_details
                    ]
                    move.extra_line_details = "\n".join(details_list) if details_list else False