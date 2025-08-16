from odoo import models, fields

class BillReference(models.Model):
    _name = 'bill.reference'
    _description = 'Bill Reference'
    _rec_name = 'cost_group'

    cost_group = fields.Char(string='Cost Group')
    request_type = fields.Selection(
        selection=[
            ('reimburse', 'Reimburse'),
            ('non_reimburse', 'Non-Reimburse')
        ],
        string='Request Type', default='non_reimburse'
    )
