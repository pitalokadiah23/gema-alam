from odoo import models, fields, api, _

class MaintenanceWorkOrder(models.Model):
    _inherit = 'maintenance.request'

    partner_custom_id = fields.Many2one(
        'res.partner',
        string='Customer',
        copy=True,
        domain="[('company_id', '=', company_id)]",
    )
