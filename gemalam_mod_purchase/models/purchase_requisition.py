from odoo import api, fields, models, _, tools
from datetime import timedelta, datetime, date

class PurchaseRequisition(models.Model):
    _inherit = 'purchase.requisition'


    @api.model
    def create(self, vals):
        vals['warehouse_id'] = vals['destination_warehouse'] 

        res = super(PurchaseRequisition, self).create(vals)

        return res