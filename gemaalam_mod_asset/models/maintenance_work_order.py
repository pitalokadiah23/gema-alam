from odoo import models, fields, api, _

class MaintenanceWorkOrder(models.Model):
    _inherit = 'maintenance.work.order'

    def create_material_request(self):
        location_ids = []
        for line in self.maintenance_materials_list_ids:
            location_ids.append(line.location_id.id)

        warehouse_id = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id),
                                                        ('lot_stock_id', 'in', location_ids),],limit=1)
        product_line = []
        for record in self.maintenance_materials_list_ids:
            vals = {}
            vals['product'] = record.product_id.id
            vals['quantity'] = record.product_uom_qty
            vals['product_unit_measure'] = record.uom_id.id
            vals['destination_warehouse_id'] = warehouse_id.id
            product_line.append([0, 0, vals])
        ctx = {
            'default_destination_warehouse_id': warehouse_id.id,
            'default_company_id': self.company_id.id,
            'default_branch_id': self.branch_id.id,
            'default_schedule_date': fields.date.today(),
            'default_product_line': product_line,
            'default_maintenance_wo_id': self.id,
            'default_source_document': self.name,
        }
        view_id = self.env.ref('equip3_inventory_operation.material_request_form_view').id
        return {
            'name': 'Create Material Request',
            'type': 'ir.actions.act_window',
            'res_model': 'material.request',
            'view_mode': 'form',
            'view_type': 'form',
            'view_id': view_id,
            'target': 'new',
            'context': ctx,
        }