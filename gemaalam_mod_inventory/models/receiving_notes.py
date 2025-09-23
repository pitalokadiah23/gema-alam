from odoo import api, fields, models, _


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
