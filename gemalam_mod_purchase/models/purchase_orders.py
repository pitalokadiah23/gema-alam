from odoo import api, fields, models, _
from datetime import datetime, date
from odoo.exceptions import ValidationError, UserError

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    @api.constrains('date_planned')
    def _check_expected_date(self):
        context = dict(self.env.context)
        for record in self:
            # bypass checking when create PO from PR
            if not context.get('skip_check_expiry'):
                if record.date_planned:
                    if record.date_planned.date() < datetime.today().date():
                        raise ValidationError("The expected date should be in the future. Please choose a valid date ahead!")

class PurchaseRequestLineMakePurchaseOrder(models.TransientModel):
    _inherit = "purchase.request.line.make.purchase.order"

    pr_company_id = fields.Many2one(
        'res.company',
        string='PR Company',
        compute='_compute_pr_company_id',
        store=False,
    )
    
    supplier_ids = fields.Many2many(
        'res.partner',
        string='Vendors',
        domain="[('is_vendor', '=', True), ('state', '=', 'approved'), "
               "'|', ('company_id', '=', False), ('company_id', '=', pr_company_id)]",
    )

    @api.depends('item_ids')
    def _compute_pr_company_id(self):
        for wizard in self:
            company_id = False
            if wizard.item_ids:
                for item in wizard.item_ids:
                    if item.line_id and item.line_id.request_id:
                        company_id = item.line_id.request_id.company_id.id
                        break
            wizard.pr_company_id = company_id

    @api.model
    def _prepare_purchase_order_line(self, po, item):
        res = super(PurchaseRequestLineMakePurchaseOrder, self)._prepare_purchase_order_line(po, item)
        
        res['pr_quantity'] = item.rem_qty

        return res
    
class InheritedPurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    #source_doc_fields = fields.Char(related='request_line_id.request_id.name')
    source_doc_fields = fields.Text(string='Source Document',compute="_get_source_document")
    figure_fields = fields.Char(related="product_template_id.figure_fields")
    pr_quantity = fields.Float(string="PR QUantity",readonly=True)
    index_fields = fields.Char(related="product_template_id.index_fields")

    def _get_source_document(self):
        for data in self:
            if data.request_line_id.request_id.name:
                data.source_doc_fields = data.request_line_id.request_id.name
            else:
                data.source_doc_fields = ""
class StockMove(models.Model):
    _inherit = 'stock.move'


    source_document_fields = fields.Text(related="purchase_line_id.source_doc_fields")

