import re
from odoo import models, fields, api
import ast

class BalanceSheet(models.TransientModel):
    _inherit = "ctm.dynamic.balance.sheet.report"

    def _compute_account_balance(self, accounts):
        """ compute the balance, debit
        and credit for the provided accounts
        """

        mapp = {
            'balance': "COALESCE(SUM(account_move_line.debit), 0) - COALESCE(SUM(account_move_line.credit), 0) as balance",
            'debit': "COALESCE(SUM(account_move_line.debit), 0) as debit",
            'credit': "COALESCE(SUM(account_move_line.credit), 0) as credit",
        }

        mapp_analytic = {
            'balance':
                "COALESCE(SUM((anldis.percentage/100) * account_move_line.debit),0) - COALESCE(SUM((anldis.percentage/100) * account_move_line.credit), 0)"
                " as balance",
            'debit': "COALESCE(SUM((anldis.percentage/100) * account_move_line.debit), 0) as debit",
            'credit': "COALESCE(SUM((anldis.percentage/100) * account_move_line.credit), 0) as credit",
        }

        ctx = self.env.context
        if 'analytic_ids' in ctx or 'analytic_tag_ids' in ctx or 'analytic_group_ids' in ctx:
            mapping = mapp_analytic
            join_analytic =   " left join account_analytic_tag_account_move_line_rel as anltagrel ON (anltagrel.account_move_line_id = account_move_line.id) "\
                            + " left join account_analytic_tag as anltag ON (anltagrel.account_analytic_tag_id = anltag.id) "\
                            + " left join account_analytic_distribution as anldis ON (anltag.id = anldis.tag_id) "\
                            + " left join account_analytic_group as anlgroup ON (anldis.analytic_group_id = anlgroup.id) "\
                            + " left join account_analytic_account as anlacc ON  (anldis.account_id = anlacc.id) "
        else:
            mapping = mapp
            join_analytic = " "

        res = {}
        for account in accounts:
            res[account.id] = dict((fn, 0.0)for fn in mapping.keys())
        if accounts:
            tables, where_clause, where_params = (self.env['account.move.line']._query_get())
            tables = tables.replace(
                '"', '') if tables else "account_move_line"
            tables
            wheres = [""]
            if where_clause.strip():
                wheres.append(where_clause.strip())
            filters = " AND ".join(wheres)
            filters = filters.replace('account_move_line__move_id','am').replace('account_move_line', 'account_move_line')
            # filters = filters.replace('account_analytic_tag_aml_rel', 'account_analytic_tag_account_move_line_rel')
            if 'all_account' in ctx:
                if ctx['all_account'] == 'off':
                    if 'analytic_ids' in ctx:
                        if ctx['analytic_ids']:
                            filters += ' AND anlacc.id IN %s ' % str(tuple(ctx['analytic_ids'].ids) + tuple([0]))
                    if 'analytic_tag_ids' in ctx:
                        if ctx['analytic_tag_ids']:
                            filters += ' AND anltag.id IN %s ' % str(tuple(ctx['analytic_tag_ids'].ids) + tuple([0]))                    
                    filters = filters.replace('account_analytic_tag_aml_rel', 'account_analytic_tag_account_move_line_rel')
            
            if 'analytic_groups_comparison' in ctx:
                if ctx['analytic_groups_comparison']:
                    filters += ' AND anltag.id IN %s ' % str(tuple(ctx['analytic_groups_comparison'].ids) + tuple([0]))

            if 'consolidate' in ctx:
                if ctx['consolidate'] == 'on':
                    filters += " AND (am.is_intercompany_transaction != true or am.is_intercompany_transaction isnull) "

            if 'intercompany_transaction' in ctx:
                if ctx['intercompany_transaction'] == 'on':
                    filters += " AND (am.is_intercompany_transaction != true or am.is_intercompany_transaction isnull) "
            
            if 'closing_balance_filter' in ctx:
                if ctx['closing_balance_filter'] == 'on':
                    filters += " AND j.type != 'opening' "

            if 'branch_ids' in ctx:
                if ctx['branch_ids']:
                    filters += ' AND am.branch_id IN %s ' % str(tuple(ctx['branch_ids'].ids) + tuple([0]))

            if 'branch_ids_comparison' in ctx:
                if ctx['branch_ids_comparison']:
                    filters += ' AND am.branch_id IN %s ' % str(tuple(ctx['branch_ids_comparison'].ids) + tuple([0]))
            
            if ctx.get('opening_balance_comparasion'):
                if ctx.get('init_balance'):
                    filters += " AND j.type = 'opening_balance' "
                else:
                    filters += " AND j.type != 'opening_balance' "

            request = ("SELECT account_move_line.account_id as id, " 
                       + ', '.join(mapping.values()) 
                       + " from account_move_line account_move_line "
                       + " join account_move am on (account_move_line.move_id=am.id) "
                       + " join account_journal j on (am.journal_id=j.id) "
                       + " join account_account as acc on (acc.id = account_move_line.account_id) "
                       + join_analytic
                       + " WHERE account_move_line.account_id IN %s "
                       + filters
                       + " GROUP BY account_move_line.account_id")

            params = (tuple(accounts._ids),) + tuple(where_params)
            self.env.cr.execute(request, params)
            for row in self.env.cr.dictfetchall():
                res[row['id']] = row
        return res