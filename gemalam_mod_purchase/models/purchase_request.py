from odoo import api, fields, models, _


class InheritedPurchaseRequest(models.Model):
    _inherit = "purchase.request"


    asset_category=fields.Many2one('maintenance.equipment.category',string="Asset Category")
    asset_item_id = fields.Many2one('maintenance.equipment',string="Asset Id")
    asset_model = fields.Char(related='asset_item_id.model')
    asset_engine_number = fields.Char(related='asset_item_id.engine_number')
    asset_code = fields.Char(related='asset_item_id.asset_code')


class InheritedPurchaseRequestLine(models.Model):
    _inherit = "purchase.request.line"

    figure_fields = fields.Char(related="product_id.product_tmpl_id.figure_fields")
    index_fields = fields.Char(related="product_id.product_tmpl_id.index_fields")
    asset_category = fields.Many2one(related='product_id.product_tmpl_id.asset_control_category',string="Asset Category")
    asset_item_id = fields.Many2one('maintenance.equipment',string="Asset Id")
    asset_model = fields.Char(related='asset_item_id.model')
    asset_engine_number = fields.Char(related='asset_item_id.engine_number')
    asset_code = fields.Char(related='asset_item_id.asset_code')