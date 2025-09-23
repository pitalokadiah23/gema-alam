from odoo import api, fields, models, _


class InternalTransfer(models.Model):
    _inherit = 'internal.transfer'


    fields_air_waybill = fields.Char(string="Air Way Bill")
    fields_courier = fields.Char(string='Courier')
    fields_courier_vendors = fields.Many2one('res.partner',domain=[('is_vendor', '=', True)],string='Courier')
    fields_extra_bill = fields.One2many('account.move','fields_extra_bill_id')


class AccountMove(models.Model):
    _inherit = 'account.move'


    fields_extra_bill_id = fields.Many2one('internal.transfer',string="Internal Transfer Extra Bill")
    fields_vessel_name = fields.Char(string='Vessel Name')
    fields_port_of_discharge = fields.Char(string='Port Of Discharge')
    fields_port_of_loading = fields.Char(string='Port Of Loading')
    skshhk_reference = fields.Char(string='SKSHHK reference')