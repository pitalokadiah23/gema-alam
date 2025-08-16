from odoo import api, fields, models, _



class PurchaseRequestLineMakePurchaseOrder(models.TransientModel):
    _inherit = "purchase.request.line.make.purchase.order"

    @api.model
    def _prepare_purchase_order_line(self, po, item):
        res = super(PurchaseRequestLineMakePurchaseOrder, self)._prepare_purchase_order_line(po, item)
        
        res['pr_quantity'] = item.rem_qty

        return res
    
class InheritedPurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    source_doc_fields = fields.Text(related='order_id.origin')
    figure_fields = fields.Char(related="product_template_id.figure_fields")
    pr_quantity = fields.Float(string="PR QUantity",readonly=True)
    index_fields = fields.Char(related="product_template_id.index_fields")


class StockMove(models.Model):
    _inherit = 'stock.move'


    source_document_fields = fields.Text(related="purchase_line_id.source_doc_fields")