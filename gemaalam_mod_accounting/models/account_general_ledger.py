from odoo import models, api


class GeneralViewInherit(models.TransientModel):
    _inherit = 'account.general.ledger'

    def get_filter_data(self, option):
        result = super(GeneralViewInherit, self).get_filter_data(option)
        
        allowed_branch_ids = self.env.context.get('allowed_branch_ids', [])
        
        if allowed_branch_ids:
            filtered_branchs_list = [
                branch for branch in result.get('branchs_list', [])
                if branch[0] in allowed_branch_ids
            ]
            result['branchs_list'] = filtered_branchs_list
        
        return result
