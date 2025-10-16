from odoo import api, fields, models, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    po_approver_id = fields.Many2one('res.users',string='Invoice Approver')

