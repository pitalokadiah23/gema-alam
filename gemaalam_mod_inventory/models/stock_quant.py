from odoo import models, api

class StockQuant(models.Model):
    _inherit = 'stock.quant'

    @api.model
    def _get_quants_action(self, domain=None, extend=False):
        res = super(StockQuant, self)._get_quants_action(
            domain=domain, extend=extend)
        if self._is_inventory_mode():
            form_view = self.env.ref('stock.view_stock_quant_form_editable').id
        else:
            form_view = self.env.ref('stock.view_stock_quant_form').id
        if extend:
            res.update({
                'views': [
                          (self.env.ref('stock.view_stock_quant_tree').id, 'list'),
                          (form_view, 'form'),
                          (self.env.ref('stock.stock_quant_view_graph').id, 'graph'),
                          (self.env.ref('stock.view_stock_quant_pivot').id, 'pivot'),
                          ],
            }),
        return res

    # Override
    def _domain_location_id(self):
        if not self._is_inventory_mode():
            return
        return [('usage', 'in', ['internal'])]