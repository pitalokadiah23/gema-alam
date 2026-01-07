from odoo import api, fields, models, _
import logging
from odoo.tools.float_utils import float_is_zero
_logger = logging.getLogger(__name__)

class StockPicking(models.Model):
    _inherit = 'stock.picking'


    delivery_order_fields = fields.Char(string="Delivery Order Vendor")
    fields_air_waybill = fields.Char(string="Air Way Bill")
    fields_courier_vendors = fields.Many2one('res.partner',domain=[('is_vendor', '=', True)],string='Courier')
    fields_extra_bill = fields.One2many('account.move','fields_extra_bill_id')


    @api.model
    def create(self, vals):
        # Only derive asset when not explicitly provided
        if vals.get('transfer_id'):
            tf_id = vals.get('transfer_id')

            if tf_id:
                tf_req = self.env['internal.transfer'].browse(tf_id)
                tf_req_id = tf_req

                if tf_req_id:
                    vals['fields_air_waybill'] = tf_req_id.fields_air_waybill
                    vals['fields_courier_vendors'] = tf_req_id.fields_courier_vendors.id

        return super(StockPicking, self).create(vals)

class StockMove(models.Model):
    _inherit = 'stock.move'
    
    figure_fields = fields.Char(related="product_id.figure_fields")
    index_fields = fields.Char(related="product_id.index_fields")
    delivery_order_fields = fields.Char(string="Delivery Order Vendor")

class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    # def _action_done(self):
    #     zero_lines = self.filtered(
    #         lambda l: float_is_zero(
    #             l.qty_done,
    #             precision_rounding=l.product_uom_id.rounding
    #         )
    #     )
    #     if zero_lines:
    #         zero_lines.unlink()

    #     res = super()._action_done()

    #     Quant = self.env['stock.quant']

    #     for ml in self.filtered(lambda x: x.qty_done > 0):
    #         if ml.location_dest_id.usage != 'internal':
    #             continue
    #         if ml.product_id.type not in ('product', 'consu'):
    #             continue

    #         qty = ml.product_uom_id._compute_quantity(
    #             ml.qty_done,
    #             ml.product_id.uom_id
    #         )

    #         Quant._update_available_quantity(
    #             ml.product_id,
    #             ml.location_dest_id,
    #             qty,
    #             lot_id=ml.lot_id or False,
    #             owner_id=ml.owner_id or False,
    #             in_date=ml.date,
    #         )

    #     return res
