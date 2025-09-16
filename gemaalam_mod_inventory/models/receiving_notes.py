from odoo import api, fields, models, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'


    delivery_order_fields = fields.Char(string="Delivery Order Vendor")


class StockMove(models.Model):
    _inherit = 'stock.move'

    figure_fields = fields.Char(related="product_id.figure_fields")
    index_fields = fields.Char(related="product_id.index_fields")
    delivery_order_fields = fields.Char(string="Delivery Order Vendor")
