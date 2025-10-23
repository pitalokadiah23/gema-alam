from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta, date

class InheritedPurchaseRequest(models.Model):
    _inherit = "purchase.request"


    asset_category=fields.Many2one('maintenance.equipment.category',string="Asset Category")
    asset_item_id = fields.Many2one('maintenance.equipment',string="Asset Id")
    asset_model = fields.Char(related='asset_item_id.model')
    asset_engine_number = fields.Char(related='asset_item_id.engine_number')
    asset_code = fields.Char(related='asset_item_id.asset_code')


    # @api.model
    # def create(self, vals):
    #     # Only derive asset when not explicitly provided
    #     if vals.get('mr_id'):
    #         mtp_id = vals.get('mr_id').id

    #         if mtp_id:
    #             mtp = self.env['material.request'].browse(mtp_id)
    #             wo = mtp.maintenance_wo_id
    #             if wo:
    #                 line = wo.task_check_list_ids.filtered('equipment_id')[:1]
    #                 if line:
    #                     vals['asset_item_id'] = line.equipment_id.id

    #     return super(InheritedPurchaseRequest, self).create(vals)

    @api.model
    def create(self, vals):
        mr_value = vals.get('mr_id')
        mtp_id = False

        if isinstance(mr_value, int):
            mtp_id = mr_value

        elif isinstance(mr_value, list) and mr_value and isinstance(mr_value[0], (list, tuple)):
            # Look for the (6, 0, [ids]) command
            for cmd in mr_value:
                if cmd[0] == 6 and len(cmd) > 2:
                    ids = cmd[2]
                    mtp_id = ids and ids[0] or False
                    break

        if mtp_id:
            mtp = self.env['material.request'].browse(mtp_id)
            wo = mtp.maintenance_wo_id
            if wo:
                line = wo.task_check_list_ids.filtered('equipment_id')[:1]
                if line:
                    vals['asset_item_id'] = line.equipment_id.id

        return super(InheritedPurchaseRequest, self).create(vals)

    @api.onchange('line_ids')
    def set_asset_item_id(self):
        for data in self:
            if data.mrp_material_to_purchase_id and data.mrp_material_to_purchase_id.maintenance_wo_id:
                for item in data.mrp_material_to_purchase_id.maintenance_wo_id.task_check_list_ids:
                    if item.equipment_id:
                        data.asset_item_id = item.equipment_id.id


    @api.depends('state','is_approval_matrix_request','approval_matrix_id')
    def _compute_show_confirm(self):
        for rec in self:
            show_confirm = False
            if not rec.is_approval_matrix_request and rec.state == 'draft':
                show_confirm = True
            elif rec.is_approval_matrix_request and rec.approval_matrix_id and rec.state == 'approved':
                show_confirm = True
            elif rec.state == 'approved':
                show_confirm = True
            rec.show_confirm = show_confirm
            print("tessst confiirms: ",rec.show_confirm)

    def button_confirm_pr_dummy(self):
        for record in self:
            if record.budget_type == 'account_budget' and not record.is_approval_matrix_request :
                exceeding_lines = self.check_account_overbudget()
                if exceeding_lines and not self.env.context.get('is_checked'):
                    for line in exceeding_lines:
                        if line.account_budget_line:
                            line.account_budget_line.check_ratio_overbudget(line.price_total)
                        if line.monthly_account_budget_line:
                            line.monthly_account_budget_line.check_ratio_overbudget(line.price_total)
                    wizard = self.env['expense.request.warning'].create({
                        'warning_line_ids': [
                            (0, 0, {
                                'budgetary_position_id': line.general_budget_id.id,
                                'account_id': line.product_account_id.id,
                                'planned_budget': line.account_budget_amount,
                                'expense_budget': line.account_avail_budget_amount,
                                'realized_amount': line.price_total,
                            }) for line in exceeding_lines
                        ]
                    })
                    return {
                        'name': 'Warning',
                        'type': 'ir.actions.act_window',
                        'view_mode': 'form',
                        'res_model': 'expense.request.warning',
                        'res_id': wizard.id,
                        'target': 'new',
                    }
            else:
                for line in record.line_ids:
                    if line.product_qty <= 0:
                        raise ValidationError("Quantity should be greater then 0!")
                if not record.line_ids:
                    raise ValidationError("Please Enter Lines Data!")
                else:
                    record.write({'state': 'purchase_request', 'purchase_req_state': 'pending', 'confirmed_time': datetime.now()})
                    if record.pr_request_date and record.confirmed_time:
                        delta = record.confirmed_time - record.pr_request_date
                        days = delta.days
                        seconds = delta.seconds
                        hours = seconds // 3600
                        minutes = (seconds % 3600) // 60
                        seconds = seconds % 60
                        record.approval_gap_time = f"{days} day {hours} hrs {minutes} Minute {seconds} Second"



class InheritedPurchaseRequestLine(models.Model):
    _inherit = "purchase.request.line"

    figure_fields = fields.Char(related="product_id.product_tmpl_id.figure_fields")
    index_fields = fields.Char(related="product_id.product_tmpl_id.index_fields")
    asset_category = fields.Many2one(related='product_id.product_tmpl_id.asset_control_category',string="Asset Category")
    asset_item_id = fields.Many2one('maintenance.equipment',string="Asset Id")
    asset_model = fields.Char(related='asset_item_id.model')
    asset_engine_number = fields.Char(related='asset_item_id.engine_number')
    asset_code = fields.Char(related='asset_item_id.asset_code')