from odoo import api, fields, models, _


class InheritedPurchaseRequest(models.Model):
    _inherit = "purchase.request"


    asset_category=fields.Many2one('maintenance.equipment.category',string="Asset Category")
    

class InheritedPurchaseRequestLine(models.Model):
    _inherit = "purchase.request.line"

    # jalan
    @api.model
    def _default_domain(self):
        context = dict(self.env.context) or {}
        res = super(InheritedPurchaseRequestLine, self)._default_domain()
        domain = [('company_id','=',self.env.company.id)]
        if context.get('assets_orders'):
            return domain+[('type', '=', 'asset'),('product_tmpl_id.asset_control_category','=',self.request_id.asset_category.id)]
        return res

    product_id = fields.Many2one(domain=_default_domain, required=True)
    figure_fields = fields.Char(related="product_id.product_tmpl_id.figure_fields")
    index_fields = fields.Char(related="product_id.product_tmpl_id.index_fields")
    asset_category = fields.Many2one(related='product_id.product_tmpl_id.asset_control_category',string="Asset Category")
    asset_item_id = fields.Many2one('maintenance.equipment',string="Asset Id")
    asset_model = fields.Char(related='asset_item_id.model')
    asset_engine_number = fields.Char(related='asset_item_id.engine_number')
    asset_code = fields.Char(related='asset_item_id.asset_code')


    @api.onchange('product_id', 'asset_category')
    def _onchange_product_id_asset_category(self):
        domain = []
        if self.asset_category and self.product_id:
            tmpl_id = self.product_id.product_tmpl_id.id
            domain = [('product_template_id', '=', tmpl_id)]
        return {'domain': {'asset_item_id': domain}}


    @api.onchange('request_id','product_id')
    def set_domain_product_template(self):
        for rec in self:
            if rec.request_id and rec.request_id.asset_category:

                return {
                    'domain': {'product_id': [('company_id', '=', self.env.company.id), ('purchase_ok', '=', True),('type', '=', 'asset'),('product_tmpl_id.asset_control_category','=',self.request_id.asset_category.id)]}
                }