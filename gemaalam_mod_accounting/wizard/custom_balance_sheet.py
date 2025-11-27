import time
from odoo import fields, models, api, _
import io
import json
from odoo.exceptions import AccessError, UserError, AccessDenied
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
import calendar
from odoo.tools.misc import formatLang, format_date
from odoo.tools import config, date_utils, get_lang
from babel.dates import get_quarter_names
import datetime
import re, copy
from collections import defaultdict
import logging
_logger = logging.getLogger(__name__)   
try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    import xlsxwriter


class BalanceSheetView(models.TransientModel):
    _inherit = 'ctm.dynamic.balance.sheet.report'

    end_page = fields.Integer(string="End Page", default=5)

    ytd_new = fields.Selection([
        ('off', 'YTD Off'),
        ('on', 'YTD On'),
    ], string='YTD', default='off')

    analytic_groups_comparison = fields.Many2many(
        'account.analytic.tag',
        'analytic_tag_balance_sheet_report_rel_v2',  # NEW name
        'balance_sheet_report_id',
        'analytic_tag_id',
        string='Analytic Group Comparison',
    )

    @api.model
    def view_report(self, option, tag, is_period_value=False, **kw):
        r = self.env['ctm.dynamic.balance.sheet.report'].search([('id', '=', option[0])])
        data = {
                    'display_account': r.display_account if r.budget == 'off' else 'all',
                    'model': self,
                    'journals': r.journal_ids,
                    'branch_ids': r.branch_ids,
                    'branch_ids_comparison': r.branch_ids_comparison,
                    'analytic_groups_comparison': r.analytic_groups_comparison,
                    'target_move': r.target_move,
                    'accounts': r.account_ids,
                    'account_tags': r.account_tag_ids,
                    'analytic_ids': r.analytic_ids,
                    'analytic_tag_ids': r.analytic_tag_ids,
                    'analytic_group_ids': r.analytic_group_ids,
                    'comparison': r.comparison,
                    'previous': r.previous,
                    'current_period': r.current_period,
                    'opening_balance_comparasion': r.opening_balance_comparasion,
                    'currency_id': r.report_currency_id,
                    'book': r.book,
                    'consolidate': r.consolidate,
                    'entities_comparison': r.entities_comparison,
                    'intercompany_transaction': r.intercompany_transaction,
                    'closing_balance_filter': r.closing_balance_filter,
                    'ojk_report': 'on' if 'OJK' in tag else 'off',
                    'comp_detail': r.comp_detail,
                    'filter_budget': r.filter_budget,
                    'date_from': r.date_from,
                    'date_to': r.date_to,
                    'report_name': tag,
                    'budget': r.budget,
                    'budget_new': r.budget_new,
                    'debit_credit': r.debit_credit,
                    'all_account': r.all_account,
                    'currencies': r.currency_ids,
                    'date_from': r.date_from,
                    'date_to': r.date_to,                    
                }

        if r.entities_comparison and r.entities_comparison == 'on':
            account_map = self.env['account.account.map'].search([('company_id', '=', self.env.company.id)])
            consolidate_comps_ids = [self.env.company.id]
            for acc_map in account_map:
                consolidate_comps_ids.append(acc_map.child_company_id.id)
            cop_ids = self.env['res.company'].search([('id', 'in', consolidate_comps_ids), ('active', '=', True)])
            company_domain = [('company_id', 'in', consolidate_comps_ids), ('active', '=', True)]
        elif r.consolidate and r.consolidate == 'on':
            consolidate_comps_ids = [self.env.company.id]
            account_map = self.env['account.account.map'].search([('company_id', '=', self.env.company.id)])
            for acc_map in account_map:
                consolidate_comps_ids.append(acc_map.child_company_id.id)
            cop_ids = self.env['res.company'].search([('id', 'in', consolidate_comps_ids)])
            company_domain = [('company_id', 'in', consolidate_comps_ids)]

        else:
            company_domain = [('company_id', '=', self.env.company.id)]
            cop_ids = self.env.company

        if r.account_tag_ids:
            company_domain.append(('tag_ids', 'in', r.account_tag_ids.ids))
        
        if r.account_ids:
            company_domain.append(('id', 'in', r.account_ids.ids))
                
        parent_account = []
        if data.get('consolidate') == 'on':
            comp_ids = self.env['account.account.map'].search([('company_id', 'in', cop_ids.ids)])
            for comp_id in comp_ids:
                child_line = comp_id.line_ids
                parent = child_line.filtered(lambda x: x['account_id'])
                parent = parent.filtered(lambda x: x['account_id'].user_type_id.type != 'view' and x['account_id'].user_type_id.internal_group != 'off_balance')
                list_account = parent.mapped('account_id.code')
                parent_account.extend(list_account)
        data['parent_account'] = parent_account

        new_account_ids = self.env['account.account'].search(company_domain)
        data.update({'accounts': new_account_ids,})

        comp_vals_rep = []
        vals_rep = []
        list_cop_names = []
        list_cop_ids = []
        filters = False
        currency = False
        currency_id = False
        years_preview = False
        for company_id in cop_ids:            
            cek_accounts = self.env['account.account'].sudo().search([('company_id', '=', company_id.id)])
            if not cek_accounts:
                continue
            
            list_cop_names.append(company_id.name)
            list_cop_ids.append(company_id.id)
            filters = self._get_filter(option, company_id, tag)
            list_data_branch = []
            if data.get('branch_ids_comparison'):
                list_data_branch = data.get('branch_ids_comparison')
                data['comparison'] = len(data.get('branch_ids_comparison'))
            data['branch_ids_comparison'] = self.env['res.branch']

            # 1
            list_data_analytic_tag = []
            if data.get('analytic_groups_comparison'):
                list_data_analytic_tag = data.get('analytic_groups_comparison')
                data['comparison'] = len(data.get('analytic_groups_comparison'))
            data['analytic_groups_comparison'] = self.env['account.analytic.tag']

            datareport = {}
            if data.get('comp_detail') == 'custom_comp':
                data['comparison'] +=1
            if data.get('analytic_group_ids'):
                listanalyticgroup = data.get('analytic_group_ids')
                listfilteranalyticgroup = filters.get('analytic_group_ids')
                for group_anl in data.get('analytic_group_ids'):
                    get_filter_date = self._init_filter_date(data, data.get('comp_detail'))
                    date_comp = fields.Date.from_string(get_filter_date['date_from'])
                    data.update({
                                    'date_from': False if 'Balance Sheet' in tag else fields.Date.from_string(get_filter_date['date_from']),
                                    'date_to': fields.Date.from_string(get_filter_date['date_to']),
                                    })
                    filters.update({
                                    'date_from': False if 'Balance Sheet' in tag else fields.Date.from_string(get_filter_date['date_from']),
                                    'date_to': fields.Date.from_string(get_filter_date['date_to']),
                                })
                    if group_anl.analyticnew_ids:
                        listanalytic = data.get('analytic_ids')
                        listfilteranalytic = filters.get('analytic_ids')
                        for group_anl_line in group_anl.analyticnew_ids:
                            if listanalytic.ids and group_anl_line.name.id not in listanalytic.ids:
                                continue
                            data.update({
                                        'analytic_ids': self.env['account.analytic.account'].browse(group_anl_line.name.ids)
                                        })
                            filters.update({
                                        'analytic_ids': self._init_filter_date(data, data.get('comp_detail'))
                                        })
                            
                            nameanl = group_anl_line.name.name
                            d_report = self.rec_report(nameanl, company_id, data, filters, tag, kw, is_period_value=is_period_value)
                            data.update({'date_from': date_comp})
                            filters.update({'date_from': date_comp})
                            if 'name' not in datareport:
                                datareport['name'] = d_report['tag']
                            if 'type' not in datareport:
                                datareport['type'] = 'ir.actions.client'
                            if 'tag' not in datareport:
                                datareport['tag'] = d_report['tag']
                            if 'filters' not in datareport:
                                datareport['filters'] = d_report['filters']
                            if 'currency' not in datareport:
                                datareport['currency'] = d_report['currency']
                            if 'currency_id' not in datareport:
                                datareport['currency_id'] = d_report['currency_id']
                            if 'preview_acc' not in datareport:
                                datareport['preview_acc'] = [nameanl]
                            else:
                                datareport['preview_acc'].append(nameanl)
                            if 'lines' not in datareport:
                                datareport['lines'] = []
                            for x in d_report['bs_lines']:
                                x['rprt_lines']=[]
                                res_tmp_rprt = {}
                                res_tmp_rprt['report_line'] = nameanl
                                res_tmp_rprt[nameanl] = x[nameanl]
                                res_tmp_rprt['debit'] = x['debit']
                                res_tmp_rprt['credit'] = x['credit']
                                if 'planned_amount' in x:
                                    res_tmp_rprt['planned_amount'] = x['planned_amount']
                                    res_tmp_rprt['actual_amount'] =  x['actual_amount']
                                    res_tmp_rprt['usage_percentage'] = x['usage_percentage']
                                    res_tmp_rprt['difference_amount'] = x['difference_amount']
                                x['rprt_lines'].append({'company' : company_id.name, 'company_id' : company_id.id, company_id.id : {nameanl : res_tmp_rprt}})
                                cek_acc_key = list(filter(lambda y: y['number_id'] == x['number_id'], datareport['lines']))
                                if cek_acc_key:
                                    for cek_acc_key_line in (cek_acc_key[0]['rprt_lines']):
                                        if company_id.id in cek_acc_key_line:
                                            (cek_acc_key_line[company_id.id])[nameanl] = res_tmp_rprt

                                    target_values = []
                                    for item in cek_acc_key[0]['rprt_lines']:
                                        inner_dict = item.get(1, {})
                                        for inner_key, inner_value in inner_dict.items():
                                            if isinstance(inner_value, dict) and inner_key in inner_value:
                                                target_values.append(inner_value[inner_key])

                                    total_analytic = 0
                                    for value in target_values:
                                        total_analytic += value

                                    currency = data['currency_id']
                                    symbol = currency.symbol
                                    position = currency.position
                                    if position == "before":
                                        total_analytic = symbol + " " + "{:,.2f}".format(total_analytic)
                                    else:
                                        total_analytic = "{:,.2f}".format(total_analytic) + " " + symbol
                                    cek_acc_key_line['total_analytic'] = total_analytic
                                    continue
                                else:
                                    currency = data['currency_id']
                                    symbol = currency.symbol
                                    position = currency.position
                                    if position == "before":
                                        total_analytic = symbol + " " + "{:,.2f}".format(res_tmp_rprt[nameanl])
                                    else:
                                        total_analytic = "{:,.2f}".format(res_tmp_rprt[nameanl]) + " " + symbol
                                    x['rprt_lines'][0]['total_analytic'] = total_analytic
                                datareport['lines'].append(x)
                        data.update({'analytic_ids': listanalytic})
                        filters.update({'analytic_ids': listfilteranalytic})

                    else:
                        nameanl = group_anl.name
                        d_report = self.rec_report(nameanl, company_id, data, filters, tag, kw, is_period_value=is_period_value)
                        data.update({'date_from': date_comp})
                        filters.update({'date_from': date_comp})
                        if 'name' not in datareport:
                            datareport['name'] = d_report['tag']
                        if 'type' not in datareport:
                            datareport['type'] = 'ir.actions.client'
                        if 'tag' not in datareport:
                            datareport['tag'] = d_report['tag']
                        if 'filters' not in datareport:
                            datareport['filters'] = d_report['filters']
                        if 'currency' not in datareport:
                            datareport['currency'] = d_report['currency']
                        if 'currency_id' not in datareport:
                            datareport['currency_id'] = d_report['currency_id']
                        if 'preview_acc' not in datareport:
                            datareport['preview_acc'] = [nameanl]
                        else:
                            datareport['preview_acc'].append(nameanl)
                        if 'lines' not in datareport:
                            datareport['lines'] = []
                        for x in d_report['bs_lines']:
                            x['rprt_lines']=[]
                            res_tmp_rprt = {}
                            res_tmp_rprt['report_line'] = nameanl
                            res_tmp_rprt[nameanl] = x[nameanl]
                            res_tmp_rprt['debit'] = x['debit']
                            res_tmp_rprt['credit'] = x['credit']
                            if 'planned_amount' in x:
                                res_tmp_rprt['planned_amount'] = x['planned_amount']
                                res_tmp_rprt['actual_amount'] =  x['actual_amount']
                                res_tmp_rprt['usage_percentage'] = x['usage_percentage']
                                res_tmp_rprt['difference_amount'] = x['difference_amount']
                            x['rprt_lines'].append({'company' : company_id.name, 'company_id' : company_id.id, company_id.id : {nameanl : res_tmp_rprt}})
                            cek_acc_key = list(filter(lambda y: y['number_id'] == x['number_id'], datareport['lines']))
                            if cek_acc_key:
                                for cek_acc_key_line in (cek_acc_key[0]['rprt_lines']):
                                    if company_id.id in cek_acc_key_line:
                                        (cek_acc_key_line[company_id.id])[nameanl] = res_tmp_rprt
                                continue
                            datareport['lines'].append(x)
                data.update({'analytic_group_ids': listanalyticgroup})
                filters.update({'analytic_group_ids': listfilteranalyticgroup})
            else:
                numb_comp = data['comparison'] + 1
                for numb_comp in range(0,data['comparison'] + 1):
                    if numb_comp > 0:
                        if list_data_branch:
                            if len(list_data_branch) == numb_comp:
                                continue
                            if not list_data_branch:
                                if data.get('previous'):
                                    get_filter_date = self._get_dates_previous_period(data, data.get('comp_detail'))
                                else:
                                    if data.get('comp_detail') == 'custom_comp':
                                        get_filter_date = self._get_dates_previous_period(data, data.get('comp_detail'))
                                    else:
                                        get_filter_date = self._get_dates_previous_year(data, data.get('comp_detail'))
                            date_comp = fields.Date.from_string(get_filter_date['date_from'])
                            if list_data_branch:
                                data.update({'branch_ids_comparison' : list_data_branch[numb_comp]})

                        # 2
                        if list_data_analytic_tag:
                            if len(list_data_analytic_tag) == numb_comp:
                                continue
                            if not list_data_analytic_tag:
                                if data.get('previous'):
                                    get_filter_date = self._get_dates_previous_period(data, data.get('comp_detail'))
                                else:
                                    if data.get('comp_detail') == 'custom_comp':
                                        get_filter_date = self._get_dates_previous_period(data, data.get('comp_detail'))
                                    else:
                                        get_filter_date = self._get_dates_previous_year(data, data.get('comp_detail'))
                            date_comp = fields.Date.from_string(get_filter_date['date_from'])
                            if list_data_analytic_tag:
                                data.update({'analytic_groups_comparison': list_data_analytic_tag[numb_comp]})
                            
                            data.update({
                                        'date_from': False if 'Balance Sheet' in tag else fields.Date.from_string(get_filter_date['date_from']),
                                        'date_to': data.get('date_to') if data.get('opening_balance_comparasion') else fields.Date.from_string(get_filter_date['date_to']),
                                        })
                            filters.update({
                                            'date_from': False if 'Balance Sheet' in tag else fields.Date.from_string(get_filter_date['date_from']),
                                            'date_to': data.get('date_to') if data.get('opening_balance_comparasion') else fields.Date.from_string(get_filter_date['date_to']),
                                        })

                            if data.get('current_period') or data.get('opening_balance_comparasion'):
                                get_filter_date['string'] = 'Initial Balance'
                                data.update({
                                             'date_from': False, 
                                             'init_balance': True if data.get('opening_balance_comparasion') else False
                                            })
                                filters.update({'date_from': False})                            
                    else:
                        if list_data_branch:
                            data.update({'branch_ids_comparison' : list_data_branch[numb_comp]})

                        # 3
                        if list_data_analytic_tag:
                            data.update({'analytic_groups_comparison': list_data_analytic_tag[numb_comp]})

                        get_filter_date = self._init_filter_date(data, data.get('comp_detail'))
                        date_comp = fields.Date.from_string(get_filter_date['date_from'])
                        data.update({
                                    'date_from': False if 'Balance Sheet' in tag else fields.Date.from_string(get_filter_date['date_from']),
                                    'date_to': fields.Date.from_string(get_filter_date['date_to']),
                                    })
                        filters.update({
                                        'date_from': False if 'Balance Sheet' in tag else fields.Date.from_string(get_filter_date['date_from']),
                                        'date_to': fields.Date.from_string(get_filter_date['date_to']),
                                    })

                    # THIS IS FOR GENERATE NAME
                    if list_data_branch:
                        string_name_report = (
                            filters['branch_ids_comparison'][numb_comp] + ' ' + get_filter_date['string']
                        )
                    elif list_data_analytic_tag:
                        string_name_report = (
                            filters['analytic_groups_comparison'][numb_comp] + ' ' + get_filter_date['string']
                        )
                    else:
                        string_name_report = get_filter_date['string']


                    # HINT 1
                    d_report = self.rec_report(string_name_report, company_id, data, filters, tag, kw, is_period_value=is_period_value)
                    

                    if 'Balance Sheet' in tag:
                        if data.get('comp_detail') == 'today':
                            data.update({'date_from': fields.Date.from_string(get_filter_date['date_to']),
                                         'date_to': fields.Date.from_string(get_filter_date['date_to'])})
                            filters.update({'date_from': fields.Date.from_string(get_filter_date['date_to']),
                                            'date_to': fields.Date.from_string(get_filter_date['date_to'])})
                        else:
                            data.update({'date_from': date_comp})
                            filters.update({'date_from': date_comp})
                    else:
                        data.update({'date_from': date_comp})
                        filters.update({'date_from': date_comp})

                    if 'name' not in datareport:
                        datareport['name'] = d_report['tag']
                    if 'type' not in datareport:
                        datareport['type'] = 'ir.actions.client'
                    if 'tag' not in datareport:
                        datareport['tag'] = d_report['tag']
                    if 'filters' not in datareport:
                        datareport['filters'] = d_report['filters']
                    if 'currency' not in datareport:
                        datareport['currency'] = d_report['currency']
                    if 'currency_id' not in datareport:
                        datareport['currency_id'] = d_report['currency_id']
                    if 'preview_acc' not in datareport:
                        datareport['preview_acc'] = [string_name_report]
                    else:
                        datareport['preview_acc'].append(string_name_report)
                    if 'lines' not in datareport:
                        datareport['lines'] = []
                    for x in d_report['bs_lines']:
                        x['rprt_lines']=[]
                        res_tmp_rprt = {}
                        res_tmp_rprt['report_line'] = string_name_report
                        res_tmp_rprt[string_name_report] = x[string_name_report]
                        res_tmp_rprt['debit'] = x['debit']
                        res_tmp_rprt['credit'] = x['credit']
                        res_tmp_rprt['balance'] = x['balance']
                        res_tmp_rprt['plus_minus'] = 'minus' if x['balance'] * x['report_sign'] < 0 else 'plus'
                        if 'planned_amount' in x:
                            res_tmp_rprt['planned_amount'] = x['planned_amount']
                            if data['budget_new'] == 'on':
                                res_tmp_rprt['actual_amount'] = res_tmp_rprt['balance'] * x['report_sign']
                            else:
                                if 'Balance Sheet' in tag:
                                    res_tmp_rprt['actual_amount'] =  x['actual_amount']
                                else:
                                    res_tmp_rprt['actual_amount'] = res_tmp_rprt['balance'] * x['report_sign']
                            account_type = False
                            if x.get('id'):
                                account_type = self.env['account.account'].browse(x['id']).user_type_id.internal_group
                            res_tmp_rprt['usage_percentage'] = (res_tmp_rprt['actual_amount'] / res_tmp_rprt['planned_amount']) * 100 if res_tmp_rprt['planned_amount'] else 0
                            res_tmp_rprt['difference_amount'] = res_tmp_rprt['actual_amount'] - res_tmp_rprt['planned_amount']                            

                        x['rprt_lines'].append({'company' : company_id.name, 'company_id' : company_id.id, company_id.id : {string_name_report : res_tmp_rprt}})

                        percentage_difference = 'n/a'
                        cek_acc_key = list(filter(lambda y: y['number_id'] == x['number_id'], datareport['lines']))
                        if cek_acc_key:
                            for cek_acc_key_line in (cek_acc_key[0]['rprt_lines']):
                                if company_id.id in cek_acc_key_line:
                                    (cek_acc_key_line[company_id.id])[string_name_report] = res_tmp_rprt

                            target_values = []
                            for item in cek_acc_key[0]['rprt_lines']:
                                inner_dict = item.get(1, {})
                                for inner_key, inner_value in inner_dict.items():
                                    if isinstance(inner_value, dict) and inner_key in inner_value:
                                        target_values.append(inner_value[inner_key])

                            if len(target_values) == 2:
                                percentage_difference = self.calculate_percentage_change(target_values[0], target_values[1])
                                cek_acc_key_line['comparison_percentage'] = percentage_difference
                            continue
                        x['rprt_lines'][0]['comparison_percentage'] = percentage_difference
                        datareport['lines'].append(x)

            if len(comp_vals_rep) > 0:
                for dump_lines in datareport['lines']:
                    cek_dump_lines = list(filter(lambda y: y['number_id'] == dump_lines['number_id'], comp_vals_rep))
                    if cek_dump_lines:
                        (cek_dump_lines[0]['rprt_lines']).append((dump_lines['rprt_lines'])[0])
                    else:
                        comp_vals_rep.append(dump_lines)
            else:
                if datareport:
                    comp_vals_rep = datareport['lines']

            filters = datareport['filters']
            currency = datareport['currency']
            currency_id = datareport['currency_id']
            years_preview = datareport['preview_acc']
        list_company_detail = list(filter(lambda y: y['parentid'] == False, comp_vals_rep))
        if list_company_detail:
            list_company_detail = list_company_detail[0]['rprt_lines']
        comp_vals_rep = sorted(comp_vals_rep, key=lambda d: d.get('sequence', float('inf')))
        def _get_children_by_ord(pid,vals_tmp_data):
            res = [pid]
            children = list(filter(lambda x: x['parentid'] == pid, vals_tmp_data))
            for child in children:
                res += _get_children_by_ord(child['number_id'],vals_tmp_data)
            return res

        numb_rep = 0
        currency = data['currency_id']
        symbol = currency.symbol
        position = currency.position
        blank_field = 0.0
        if comp_vals_rep:
            sortview = _get_children_by_ord((comp_vals_rep[0])['number_id'], comp_vals_rep)
            for rec_Rep in sortview:
                mid = list(filter(lambda x: x['number_id'] == rec_Rep, comp_vals_rep))
                if mid:
                    vals_rep += mid
            numb_rep = 0
            for rec_Rep in vals_rep:
                for company_detail in list_company_detail:
                    cek_company_detail = list(filter(lambda x: x['company_id'] == company_detail['company_id'], rec_Rep['rprt_lines']))
                    if not cek_company_detail:
                        if filters['consolidate'] == 'on' or filters['entities_comparison'] == 'on':
                            company_detail[company_detail['company_id']][years_preview[0]][years_preview[0]] = 0
                            company_detail[company_detail['company_id']][years_preview[0]]['debit'] = 0
                            company_detail[company_detail['company_id']][years_preview[0]]['credit'] = 0
                            company_detail[company_detail['company_id']][years_preview[0]]['balance'] = 0
                            company_detail[company_detail['company_id']][years_preview[0]]['plus_minus'] = 'plus'
                            rec_Rep['rprt_lines'].append(company_detail)
                        else:
                            rec_Rep['rprt_lines'].append(company_detail)
                    if cek_company_detail:
                        for years in years_preview:
                            if not cek_company_detail[0].get(company_detail['company_id']).get(years):
                                res_anl_det = {}
                                res_anl_det['report_line'] = years
                                res_anl_det[years] = blank_field
                                res_anl_det['credit'] = blank_field
                                res_anl_det['debit'] = blank_field
                                cek_company_detail[0].get(company_detail['company_id'])[years] = res_anl_det                                
                        for group_anl in data.get('analytic_group_ids'):
                            for group_anl_line in group_anl.analyticnew_ids:
                                if not cek_company_detail[0].get(company_detail['company_id']).get(group_anl_line.name.name):
                                    res_anl_det = {}
                                    res_anl_det['report_line'] = group_anl_line.name.name
                                    res_anl_det[group_anl_line.name.name] = blank_field
                                    res_anl_det['credit'] = blank_field
                                    res_anl_det['debit'] = blank_field
                                    cek_company_detail[0].get(company_detail['company_id'])[group_anl_line.name.name] = res_anl_det                                                
                numb_rep +=1
                children_list = _get_children_by_ord(rec_Rep['number_id'],vals_rep)
                get_children_number = len(children_list)
                if 'code' in rec_Rep:
                       cek = list(filter(lambda x: x['number_id'] == rec_Rep['parentid'], vals_rep))
                       cek[0]["is_parent"] = True
                if get_children_number > 1:
                    tmp_rec_Rep = {}
                    tmp_rec_Rep_head = {}
                    tmp_rec_Rep["total_value"] = 'total'
                    for key_rec_Rep, value_rec_Rep in rec_Rep.items():
                        tmp_rec_Rep[key_rec_Rep] = value_rec_Rep
                    tmp_rec_Rep["parentid"] = tmp_rec_Rep["number_id"]
                    tmp_rec_Rep["name"] = "Total " + tmp_rec_Rep["name"]
                    tmp_rec_Rep["number_id"] = "total " + tmp_rec_Rep["number_id"]
                    if rec_Rep['parentid'] != False:
                        vals_rep.insert(numb_rep+get_children_number-1,tmp_rec_Rep)
                        if rec_Rep['level'] <= 2:
                            rec_Rep['rprt_lines'] = []
            del vals_rep[0]
                
        if (filters['currencies'])[0] != 'All':
            curr_list = [list_curr for list_curr in filters['currencies']]
        else:
            curr_list = [self.env.company.currency_id.name]

        if filters['consolidate'] == 'on' or filters['entities_comparison'] == 'on':
            # Group records by their "code"
            grouped_records = defaultdict(list)

            for entry in vals_rep:
                if isinstance(entry, dict) and "code" in entry:
                    grouped_records[entry["code"]].append(entry)

            # Process each group of records with the same code
            for name, records in grouped_records.items():
                if len(records) > 1: 
                    base_record = records[0]
                    for record in records[1:]:
                        if len(base_record["rprt_lines"]) > 1:
                            base_record["rprt_lines"].pop(1)
                        if len(record["rprt_lines"]) > 1:
                            record["rprt_lines"].pop(1)
                        base_record["rprt_lines"].extend(record["rprt_lines"])

                    for record in records[1:]:
                        vals_rep.remove(record)

        for tmp_vals in vals_rep:
            new_vals_rep = {}
            tmp_vals_copy = copy.deepcopy(tmp_vals['rprt_lines'])
            subtotal_report_line = 0

            report_sign = float(tmp_vals['report_sign'])
            ytd = tmp_vals['ytd'] * report_sign
            
            for curr in curr_list:
                currency_vals = self.env['res.currency'].search([('name', '=', curr)])
                if self.env.company.currency_id.name != curr: 
                    rate_ids = currency_vals.rate_ids.sorted(key=lambda r: r.company_id.id == self.env.company.id and r.name)
                    if 'Balance Sheet' in tag:
                        if data.get('date_to'):
                            rate_ids = currency_vals.rate_ids.filtered(lambda r: r.company_id.id == self.env.company.id and r.name <= fields.Date.from_string(data.get('date_to'))).sorted(key=lambda r: r.name)
                    else:
                        if data.get('date_from') and data.get('date_to'):
                            rate_ids = currency_vals.rate_ids.filtered(lambda r: r.company_id.id == self.env.company.id and r.name >= fields.Date.from_string(data.get('date_from')) and r.name <= fields.Date.from_string(data.get('date_to'))).sorted(key=lambda r: r.name)                
                    if rate_ids:
                        rate_curr_ids = rate_ids[len(rate_ids)-1].rate
                    else:
                        rate_curr_ids = currency_vals.rate
                else:
                    rate_curr_ids = 1
                len_origin = len(currency.name)
                vals = copy.deepcopy(tmp_vals_copy)
                subtotal_report_line = 0
                for comps_list in list_cop_ids:
                    if not tmp_vals_copy:
                        break
                    for value_tmp_vals in vals:
                        if comps_list in value_tmp_vals:
                            for preview in years_preview:
                                if ((value_tmp_vals.get(comps_list)).get(preview)).get('planned_amount') and ((value_tmp_vals.get(comps_list)).get(preview)).get('actual_amount'):
                                    ((value_tmp_vals.get(comps_list)).get(preview))['planned_amount'] = (((value_tmp_vals.get(comps_list)).get(preview))['planned_amount']) * rate_curr_ids
                                    ((value_tmp_vals.get(comps_list)).get(preview))['actual_amount'] = (((value_tmp_vals.get(comps_list)).get(preview))['actual_amount']) * rate_curr_ids
                                    ((value_tmp_vals.get(comps_list)).get(preview))['difference_amount'] = (((value_tmp_vals.get(comps_list)).get(preview))['difference_amount']) * rate_curr_ids
                                    ((value_tmp_vals.get(comps_list)).get(preview))['usage_percentage'] = (((value_tmp_vals.get(comps_list)).get(preview))['usage_percentage']) * rate_curr_ids
                                ((value_tmp_vals.get(comps_list)).get(preview))['debit'] = ((value_tmp_vals.get(comps_list)).get(preview))['debit'] * rate_curr_ids
                                ((value_tmp_vals.get(comps_list)).get(preview))['credit'] = ((value_tmp_vals.get(comps_list)).get(preview))['credit'] * rate_curr_ids
                                ((value_tmp_vals.get(comps_list)).get(preview))[preview] = (((value_tmp_vals.get(comps_list)).get(preview))[preview] * report_sign) * rate_curr_ids
                                subtotal_report_line += ((value_tmp_vals.get(comps_list)).get(preview))[preview]
                                ((value_tmp_vals.get(comps_list)).get(preview))['currency_id'] = currency_vals
                                if currency_vals.position == "before":
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('planned_amount'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['planned_amount'] = currency_vals.symbol + " " + "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['planned_amount'])
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('actual_amount'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['actual_amount'] = currency_vals.symbol + " " + "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['actual_amount'])
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('difference_amount'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['difference_amount'] = currency_vals.symbol + " " + "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['difference_amount'])
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('usage_percentage'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['usage_percentage'] = str(round(((value_tmp_vals.get(comps_list)).get(preview))['usage_percentage'], 2)) + " %"
                                    ((value_tmp_vals.get(comps_list)).get(preview))['debit'] = currency_vals.symbol + " " + "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['debit'])
                                    ((value_tmp_vals.get(comps_list)).get(preview))['credit'] = currency_vals.symbol + " " + "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['credit'])
                                    ((value_tmp_vals.get(comps_list)).get(preview))[preview] = currency_vals.symbol + " " + "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))[preview])
                                else:
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('planned_amount'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['planned_amount'] = "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['planned_amount']) + " " + currency_vals.symbol
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('actual_amount'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['actual_amount'] = "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['actual_amount']) + " " + currency_vals.symbol
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('difference_amount'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['difference_amount'] = "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['difference_amount']) + " " + currency_vals.symbol
                                    if ((value_tmp_vals.get(comps_list)).get(preview)).get('usage_percentage'):
                                        ((value_tmp_vals.get(comps_list)).get(preview))['usage_percentage'] = str(round(((value_tmp_vals.get(comps_list)).get(preview))['usage_percentage'], 2)) + " %"
                                    ((value_tmp_vals.get(comps_list)).get(preview))['debit'] = "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['debit']) + " " + currency_vals.symbol
                                    ((value_tmp_vals.get(comps_list)).get(preview))['credit'] = "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))['credit']) + " " + currency_vals.symbol
                                    ((value_tmp_vals.get(comps_list)).get(preview))[preview] = "{:,.2f}".format(((value_tmp_vals.get(comps_list)).get(preview))[preview]) + " " + currency_vals.symbol
                        
                new_vals_rep[curr] = vals

            if currency_vals.position == "before":
                subtotal_report_line = currency_vals.symbol + " " + "{:,.2f}".format(subtotal_report_line)
                ytd = currency_vals.symbol + " " + "{:,.2f}".format(ytd)
            else:
                subtotal_report_line = "{:,.2f}".format(subtotal_report_line) + " " + currency_vals.symbol
                ytd = "{:,.2f}".format(ytd) + " " + currency_vals.symbol


            tmp_vals['subtotal_report_line'] = subtotal_report_line
            tmp_vals['ytd'] = ytd
            tmp_vals['rprt_lines'] = new_vals_rep

        
        if 'Profit and Loss' in tag:
            account_report_id = self.env['account.financial.report'].search([('name', 'ilike', 'Profit and Loss')])
        elif 'Balance Sheet' in tag:
            account_report_id = self.env['account.financial.report'].search([('name', 'ilike', 'Balance Sheet')])
        else:
            account_report_id = self.env['account.financial.report'].search([('name', 'ilike', tag)])

        try:
            ojk_report_name = account_report_id.ojk_report_name_english
        except:
            ojk_report_name = ''

        if r.consolidate and r.consolidate == 'on':
            list_cop_ids = [list_cop_ids[-1]]
            list_cop_names = [list_cop_names[-1]]
        
        if data.get('current_period') or data.get('opening_balance_comparasion'):
            years_preview[:3] = [years_preview[1], years_preview[0]]
        return {
                'name': tag,
                'type': 'ir.actions.client',
                'tag': tag,
                'filters': filters,
                'currency': currency,
                'currency_id': currency_id,
                'bs_lines': vals_rep,
                'years_preview': years_preview,
                'currency_symbol': r.report_currency_id.symbol,
                'comps_list' : list_cop_ids,
                'comp_names' : list_cop_names,
                'curr_list' : curr_list,
                'active_company': self.env.company.name,
                'ojk_report_name': ojk_report_name
            }

    def rec_report(self, analytic_report_name, company_id, data, filters, tag, kw, is_period_value=False):
        records = self._get_report_values(data, company_id, is_period_value=is_period_value)
        currency = data['currency_id']
        symbol = currency.symbol
        rounding = currency.rounding
        position = currency.position
        currency_rate = 0
        currency_id = currency
        if 'Balance Sheet' in tag:
            rate_curr_ids = currency_id.rate_ids.filtered(lambda r: r.company_id.id == self.env.company.id and r.name <= fields.Date.from_string(data.get('date_to'))).sorted(key=lambda r: r.name)
        else:
            if data.get('date_from'):
                rate_curr_ids = currency_id.rate_ids.filtered(lambda r: r.company_id.id == self.env.company.id and r.name >= fields.Date.from_string(data.get('date_from')) and r.name <= fields.Date.from_string(data.get('date_to'))).sorted(key=lambda r: r.name)
            else:
                rate_curr_ids = currency_id.rate_ids.filtered(lambda r: r.company_id.id == self.env.company.id and r.name <= fields.Date.from_string(data.get('date_to'))).sorted(key=lambda r: r.name)

        if rate_curr_ids:
            currency_rate = rate_curr_ids[len(rate_curr_ids)-1].rate
        else:
            currency_rate = currency_id.rate
        if filters['account_tags'] != ['All']:
            tag_accounts = list(map(lambda x: x.code, new_account_ids))

            def filter_code(rec_dict):
                if rec_dict['code'] in tag_accounts:
                    return True
                else:
                    return False

            new_records = list(filter(filter_code, records['Accounts']))
            records['Accounts'] = new_records

        if 'Profit and Loss' in tag:
            account_report_id = self.env['account.financial.report'].search([('name', 'ilike', 'Profit and Loss')])
        elif 'Balance Sheet' in tag:
            account_report_id = self.env['account.financial.report'].search([('name', 'ilike', 'Balance Sheet')])
        else:
            account_report_id = self.env['account.financial.report'].search([('name', 'ilike', tag)])

        new_data = {
                        'id': self.id,
                        'enable_filter': True,
                        'date_from': False,
                        'date_to': False,
                        'account_report_id': account_report_id,
                        'target_move': filters['target_move'],
                        'filter_budget': data['filter_budget'],
                        'budget': data['budget'],
                        'budget_new': data['budget_new'],
                        'debit_credit': data['debit_credit'],
                        'view_format': 'vertical',
                        'company_id': company_id.id,
                        'consolidate': filters['consolidate'].lower(),
                        'entities_comparison': filters['entities_comparison'].lower(),
                        'intercompany_transaction': filters['intercompany_transaction'].lower(),
                        'closing_balance_filter': filters['closing_balance_filter'].lower(),
                        'opening_balance_comparasion': data.get('opening_balance_comparasion'),
                        'ojk_report': filters['ojk_report'].lower(),
                        'all_account': filters['all_account'].lower(),
                        'parent_account': data.get('parent_account') or [],
                        'init_balance': data.get('init_balance', False),
                        'used_context': {
                                            'journal_ids': False,
                                            'branch_ids': data.get('branch_ids'),
                                            'branch_ids_comparison': data.get('branch_ids_comparison'),
                                            'analytic_groups_comparison': data.get('analytic_groups_comparison'),
                                            'state': filters['target_move'].lower(),
                                            'date_from': False if 'Balance Sheet' in tag else data['date_from'],
                                            'date_to': data['date_to'],
                                            'filter_budget': data['filter_budget'],
                                            'budget': data['budget'],
                                            'budget_new': data['budget_new'],
                                            'debit_credit': data['debit_credit'],
                                            'strict_range': False,
                                            'company_id': company_id.id,
                                            'consolidate': filters['consolidate'].lower(),
                                            'entities_comparison': filters['entities_comparison'].lower(),
                                            'intercompany_transaction': filters['intercompany_transaction'].lower(),
                                            'closing_balance_filter': filters['closing_balance_filter'].lower(),
                                            'opening_balance_comparasion': data.get('opening_balance_comparasion'),
                                            'ojk_report': filters['ojk_report'].lower(),
                                            'lang': 'en_US',
                                            'all_account': filters['all_account'].lower(),
                                            'currency_ids': False,
                                            'parent_account': data.get('parent_account') or [],
                                            'init_balance': data.get('init_balance'),
                                        }
                    }

        if data['analytic_ids'] or data['analytic_tag_ids'] or data['analytic_group_ids']:
            new_data.update({
                                'analytic_ids': data['analytic_ids'],
                                'analytic_tag_ids': data['analytic_tag_ids'],
                                'analytic_group_ids': data['analytic_group_ids'],
                            })
            new_data['used_context'].update({
                                                'analytic_ids': data['analytic_ids'],
                                                'analytic_tag_ids': data['analytic_tag_ids'],
                                                'analytic_group_ids': data['analytic_group_ids'],
                                            })
        
        account_lines = self.get_account_lines(new_data)
        report_lines = self.view_report_pdf(account_lines, new_data)['report_lines']
        move_line_accounts = []
        move_lines_dict = {}

        for rec in records['Accounts']:
            move_line_accounts.append(rec['code'])
            move_lines_dict[rec['code']] = {}
            move_lines_dict[rec['code']]['debit'] = rec['debit']
            move_lines_dict[rec['code']]['credit'] = rec['credit']
            move_lines_dict[rec['code']]['balance'] = rec['balance']
            if 'ytd' in rec:
                move_lines_dict[rec['code']]['ytd'] = rec['ytd']
            else:
                move_lines_dict[rec['code']]['ytd'] = 0.0

        report_lines_move = []
        parent_list = []

        def filter_movelines_parents(obj):
            for each in obj:
                if each['report_type'] == 'accounts':
                    if 'code' in each:
                        if each['code'] in move_line_accounts:
                            parent_list.append(each['p_id'])
                report_lines_move.append(each)

        filter_movelines_parents(report_lines)

        for rec in report_lines_move:
            if rec['report_type'] == 'accounts':
                if 'code' in rec:
                    if rec['code'] in move_line_accounts:
                        rec['debit'] = move_lines_dict[rec['code']]['debit']
                        rec['credit'] = move_lines_dict[rec['code']]['credit']
                        rec['balance'] = move_lines_dict[rec['code']]['balance']
                        rec['ytd'] = move_lines_dict[rec['code']]['ytd']

        parent_list = list(set(parent_list))
        max_level = 0
        for rep in report_lines_move:
            if rep['level'] > max_level:
                max_level = rep['level']

        def get_parents(obj):
            for item in report_lines_move:
                for each in obj:
                    if each in item['c_ids']:
                        obj.append(item['r_id'])
                if item['report_type'] == 'account_report':
                    obj.append(item['r_id'])
                    # break

        get_parents(parent_list)

        for i in range(max_level):
            get_parents(parent_list)

        parent_list = list(set(parent_list))
        final_report_lines = []

        for rec in report_lines_move:
            if rec['report_type'] != 'accounts':
                if rec['r_id'] in parent_list:
                    final_report_lines.append(rec)
            else:
                final_report_lines.append(rec)

        
        def filter_sum(obj):
            sum_list = {}
            for pl in parent_list:
                sum_list[pl] = {}
                sum_list[pl]['s_debit'] = 0
                sum_list[pl]['s_credit'] = 0
                sum_list[pl]['s_balance'] = 0

            cek = 0
            d = 0
            c = 0
            for each in obj:
                if each['p_id'] and each['p_id'] in parent_list:
                    sum_list[each['p_id']]['s_debit'] += each['debit']
                    sum_list[each['p_id']]['s_credit'] += each['credit']
                    sum_list[each['p_id']]['s_balance'] += each['balance']
            return sum_list

        def assign_sum(obj):
            for each in obj:
                if each['r_id'] in parent_list and \
                        each['report_type'] != 'account_report':
                    each['debit'] = sum_list_new[each['r_id']]['s_debit']
                    each['credit'] = sum_list_new[each['r_id']]['s_credit']

        for p in range(max_level):
            sum_list_new = filter_sum(final_report_lines)
            assign_sum(final_report_lines)  

        for rec in final_report_lines:
            if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                budget_amount = {'planned_amount': 0.0, 'actual_amount': 0.0, 'usage_percentage': 0.0, 'difference_amount': 0.0}
                if rec['type'] == 'account':
                    budget_amount = self.get_budget_amount(rec['account'], data)
                rec['planned_amount'] = budget_amount.get('planned_amount')
                rec['actual_amount'] = budget_amount.get('actual_amount')

        cat_report_line = []
        res_rprt = {
            'anl_id': '00001',
            'anl_name': analytic_report_name,
            'report_lines': records['Accounts'],
            'final_report_lines': final_report_lines,
            'budget_name': ['Actual Amount', 'Planned Amount'],
        }
        cat_report_line.append(res_rprt)


        vals_tmp = []
        acc_new = []
        number = 1
        for s in cat_report_line:
            for q in s['final_report_lines']:
                if 'code' in q:
                    list_r = list(filter(lambda z: z['code'] == q['code'], s['report_lines']))
                    for r in list_r:
                        if r['code'] == q['code']:
                            code_acc = list(filter(lambda x: x['number'] == r['code'] and x['parentid'] == q['parent'], vals_tmp))
                            if code_acc:
                                code_acc[0][s['anl_name']] = q['balance']
                                if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                                    code_acc[0]['planned_amount'] = q['planned_amount']
                                    code_acc[0]['actual_amount'] = q['actual_amount']
                            else:
                                res={}
                                res['id'] = r['id']
                                res['code'] = r['code']
                                res['number'] = r['code']
                                res['number_id'] = str(q['a_id']) + str(q['parent'] if q['parent'] else '')
                                res['name'] = r['name']
                                res['ojk_report_name_english'] = r['ojk_report_name_english']
                                res['code_anl'] = analytic_report_name
                                res['debit'] = q['debit']
                                res['credit'] = q['credit']
                                res['balance'] = q['balance']
                                res['ytd'] = q['ytd']
                                res[s['anl_name']] = q['balance']
                                if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                                    res['planned_amount'] = q['planned_amount']
                                    res['actual_amount'] = q['actual_amount']
                                res['parentid'] = q['parent']
                                res['level'] = q['level']
                                res['sequence'] = 999
                                res['report_sign'] = q['report_sign']
                                vals_tmp.append(res)
                        if 'new_code' in r:
                            if r['new_code'] == True:
                                newacc = list(filter(lambda x: r['code'] in x, acc_new))
                                if not newacc:
                                    acc_new.append(r)
                else:
                    code_acc1 = list(filter(lambda x: x['name'] == q['name'] and x['parentid'] == q['parent'], vals_tmp))                   
                    if code_acc1:
                        code_acc1[0][str(s['anl_name'])] = q['balance']
                        if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                            code_acc1[0]['planned_amount'] = q['planned_amount']
                            code_acc1[0]['actual_amount'] = q['actual_amount']
                    else:
                        res={}
                        res['number'] = q['id']
                        res['number_id'] = q['id']
                        res['name'] = q['name']
                        res['code_anl'] = analytic_report_name
                        res['debit'] = q['debit']
                        res['credit'] = q['credit']
                        res['balance'] = q['balance']
                        res['ytd'] = q['ytd']
                        res[s['anl_name']] = q['balance']
                        if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                            res['planned_amount'] = q['planned_amount']
                            res['actual_amount'] = q['actual_amount']
                        res['parentid'] = q['parent']
                        res['ojk_report_name_english'] = q['ojk_report_name_english']
                        res['level'] = q['level']
                        res['sequence'] = q['sequence']
                        res['report_sign'] = q['report_sign']
                        vals_tmp.append(res)
                        number = number+1

                for newacc in acc_new:
                    children = self.env['account.financial.report'].search([('account_ids.code', 'in', [newacc['code']])], order='sequence ASC')
                    if not children:
                        childrenacc = self.env['account.account'].search([('code', 'in', [newacc['code']])])
                        children3 = self.env['account.financial.report'].search([('account_type_ids', 'in', [(tn.user_type_id.id) for tn in childrenacc])], order='sequence ASC')
                        for mnb in children3:
                            parent_rep = list(filter(lambda x: x['report_type'] != 'sum' and x['type'] == 'report' and x['name'] == mnb.name, s['final_report_lines']))
                            if parent_rep:
                                code_acc = list(filter(lambda x: x['number'] == newacc['code'] and x['parentid'] == parent_rep[0]['id'], vals_tmp))
                                if code_acc:
                                    code_acc[0][s['anl_name']] = newacc['balance']
                                    if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                                        code_acc[0]['planned_amount'] = newacc['planned_amount']
                                        code_acc[0]['actual_amount'] = newacc['actual_amount']
                                else:
                                    res={}
                                    res['id'] = newacc['id']
                                    res['code'] = newacc['code']
                                    res['name'] = newacc['name']
                                    res['ojk_report_name_english'] = newacc['ojk_report_name_english']
                                    res['code_anl'] = analytic_report_name
                                    res['debit'] = newacc['debit']
                                    res['credit'] = newacc['credit']
                                    res['balance'] = newacc['balance']
                                    res['ytd'] = newacc['ytd']
                                    res[s['anl_name']] = newacc['balance']
                                    if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                                        res['planned_amount'] = newacc['planned_amount']
                                        res['actual_amount'] = newacc['actual_amount']
                                    res['number'] = newacc['code']
                                    res['number_id'] = str(newacc['code']) + str(newacc['name']) + str(newacc['id']) + str(parent_rep[0]['id'] if parent_rep[0]['id'] else '')
                                    res['parentid'] = parent_rep[0]['id']
                                    res['level'] = parent_rep[0]['level'] + 1
                                    res['sequence'] = 999
                                    res['report_sign'] = newacc['report_sign']
                                    no=1
                                    for newtemp in vals_tmp:
                                        if newtemp['parentid'] == parent_rep[0]['id']:
                                            vals_tmp.insert(no, res)
                                            break
                                        no=no+1

                report_tmp = self._getcodeacc(q['name'])
                code_acc4 = list(filter(lambda x: x['name'] == q['name'], vals_tmp))                    
                if code_acc4:
                    code_acc3 = list(filter(lambda x: x['code'] in report_tmp, s['report_lines']))
                    if code_acc3:
                        code_acc4[0][s['anl_name']] = sum(list(map(lambda x: x['balance'], code_acc3)))
                        if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                            code_acc4[0]['planned_amount'] = sum(list(map(lambda x: x['planned_amount'], code_acc3)))
                            code_acc4[0]['actual_amount'] = sum(list(map(lambda x: x['actual_amount'], code_acc3)))

                code_acc2 = list(filter(lambda x: x['number'] == q['parent'], vals_tmp))
                if code_acc2:
                    code_acc5 = list(filter(lambda x: x['parentid'] == code_acc2[0]['number'], vals_tmp))
                    if code_acc5:
                        code_acc2[0][s['anl_name']] = sum(list(map(lambda x: x[analytic_report_name], code_acc5)))
                        if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                            code_acc2[0]['planned_amount'] = sum(list(map(lambda x: x['planned_amount'], code_acc5)))
                            code_acc2[0]['actual_amount'] = sum(list(map(lambda x: x['actual_amount'], code_acc5)))
            
            code_acc6 = list(filter(lambda x: x['number'] not in [(accres['code']) for accres in s['report_lines']] , vals_tmp))
            numb = len(code_acc6)-1
            while numb >= 0:
              code_acc7 = list(filter(lambda x: x['parentid'] == code_acc6[numb]['number'], vals_tmp))
              if code_acc7:
                code_acc6[numb][s['anl_name']] = sum(list(map(lambda x: x[analytic_report_name], code_acc7)))
                if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                    code_acc6[numb]['planned_amount'] = sum(list(map(lambda x: x['planned_amount'], code_acc7)))
                    code_acc6[numb]['actual_amount'] = sum(list(map(lambda x: x['actual_amount'], code_acc7)))
              numb -= 1
              
            code_acc8 = list(filter(lambda x: x['parentid'] == False, vals_tmp))
            if code_acc8:
                code_acc9 = list(filter(lambda x: x['parentid'] == code_acc8[0]['number'], vals_tmp))
                if code_acc9:                    
                    code_acc8[0][s['anl_name']] = sum(list(map(lambda x: x[analytic_report_name], code_acc9)))
                    if data.get('budget') == 'on' or data.get('budget_new') == 'on':
                        code_acc8[0]['planned_amount'] = sum(list(map(lambda x: x['planned_amount'], code_acc9)))
                        code_acc8[0]['actual_amount'] = sum(list(map(lambda x: x['actual_amount'], code_acc9)))
        sort = kw.get('sort')
        sort_type = kw.get('sort_type')

        if sort:
            vals_tmp_parent = [d for d in vals_tmp if d['level'] < 3]
            vals_tmp_child = [d for d in vals_tmp if d['level'] >= 3]
            if sort_type == 'desc':
                vals_tmp_child = sorted(vals_tmp_child, key=lambda d: d[sort], reverse=True)
            else:
                vals_tmp_child = sorted(vals_tmp_child, key=lambda d: d[sort])
            vals_tmp = vals_tmp_parent + vals_tmp_child

        return {
            'name': tag,
            'type': 'ir.actions.client',
            'tag': tag,
            'filters': filters,
            'currency': currency,
            'currency_id': currency.id,
            'bs_lines': vals_tmp,
            'cat_report_line': cat_report_line,
            'years_preview': False,
        }

    @api.model
    def _get_filter(self, option, company_id, tag):
        filters = super(BalanceSheetView, self)._get_filter(option, company_id, tag)
        data = self._get_filter_data(option, company_id, tag)

        filters['ytd_new'] = data.get('ytd_new') or 'off'

        if data.get('analytic_groups_comparison'):
            filters['analytic_groups_comparison'] = self.env['account.analytic.tag'].browse(data.get('analytic_groups_comparison')).mapped('name')
        else:
            filters['analytic_groups_comparison'] = ['All']

        filters['analytic_groups_comparison_list'] = data.get('analytic_groups_comparison_list')

        return filters

    @api.model
    def _get_filter_data(self, option, company_id, tag):
        filter_dict = super(BalanceSheetView, self)._get_filter_data(option, company_id, tag)

        analytic_tag_ids = self.analytic_tag_ids or self.env['account.analytic.tag'].sudo().search([
            '|', ('company_id', '=', company_id.id), ('company_id', '=', False)
        ])

        r = self.env['ctm.dynamic.balance.sheet.report'].browse(option[0])

        filter_dict.update({
            'ytd_new': r.ytd_new,
            'analytic_groups_comparison': r.analytic_groups_comparison.ids,
            'analytic_groups_comparison_list': [(b.id, b.name) for b in analytic_tag_ids],
        })

        return filter_dict

    def write(self, vals):
        for record in self:
            if vals.get('analytic_groups_comparison'):
                vals.update({'analytic_groups_comparison': [(6, 0, vals.get('analytic_groups_comparison'))]})
            else:
                vals.update({'analytic_groups_comparison': [(5,)]})
        return super(BalanceSheetView, self).write(vals)

    @api.model
    def _get_accounts(self, accounts, init_balance, display_account, data, company_id=False, is_period_value=False):
        if company_id == False:
            company_id = [self.env.company.id]
        context = dict(self.env.context)
        context.update({'allowed_company_ids' : company_id})
        self.env.context = context
        comp = self.env['res.company'].search([('id', 'in', company_id)])
        self.env.companies = comp
        tmp_result=[]
        comp_ids = self.env['account.account.map'].search([('company_id', '=', self.env.company.id)])
        for comp in company_id:
            accounts = self.env['account.account'].search([('company_id', '=', comp)])
            cr = self.env.cr
            result_query =[]
            sql = ""
            params = ""
            MoveLine = self.env['account.move.line']
            # MoveLine.env.context.update({'date_from':False,'date_to':False})

            move_lines = {x: [] for x in accounts.ids}

            # Prepare sql query base on selected parameters from wizard
            tables, where_clause, where_params = MoveLine.with_context(company_id=comp)._query_get()
            wheres = [""]

            # Remove branch filter from query
            pattern = r'"account_move_line__move_id"\."branch_id" in \(%s(?:,%s)*\)'
            where_clause = re.sub(pattern, '"account_move_line__move_id"."branch_id" in ()', where_clause)
            substring_to_remove = ' AND ("account_move_line__move_id"."branch_id" IS NULL  OR ("account_move_line__move_id"."branch_id" in ()))'
            where_clause = where_clause.replace(substring_to_remove, '')
            count = where_clause.count('%s')
            where_params = where_params[:count]

            if where_clause.strip():
                wheres.append(where_clause.strip())
            init_filters = " AND ".join(wheres)
            init_filters = init_filters.replace('account_move_line__move_id','m').replace('account_move_line', 'l')
            tables = "account_move_line " + tables.replace('account_move_line__move_id', 'm').replace('account_move_line', 'l').replace('"', '')
            
            sql = '''SELECT l.id AS lid,m.id AS move_id, l.account_id AS account_id,
                      l.date AS ldate, j.code AS lcode, l.currency_id, l.amount_currency, l.ref AS lref,
                      l.name AS lname, m.name AS move_name, c.symbol AS currency_code,c.position AS currency_position, p.name AS partner_name, '''

            tables += ''' LEFT JOIN res_currency c ON (l.currency_id=c.id)
                         LEFT JOIN res_partner p ON (l.partner_id=p.id)
                         LEFT JOIN account_journal j ON (m.journal_id=j.id)
                         LEFT JOIN account_account acc ON (l.account_id = acc.id)'''

            group_by = ''' GROUP BY l.id, m.id, l.account_id, l.date, j.code, l.currency_id, l.amount_currency, l.ref, l.name, m.name, c.symbol, c.position, p.name'''
            if data['consolidate'] == 'on':
                filters = "WHERE l.account_id IN %s"                
                params = (tuple(accounts.ids),) + tuple(where_params)
            else:
                if data.get('accounts'):
                    filters = "WHERE l.account_id IN %s" % str(tuple(data.get('accounts').ids) + tuple([0]))
                    params = tuple(where_params)
                else:
                    filters = "WHERE l.account_id IN %s"
                    params = (tuple(accounts.ids),) + tuple(where_params)

            tables += '''LEFT JOIN account_analytic_tag_account_move_line_rel as anltagrel ON (anltagrel.account_move_line_id = l.id) 
                             LEFT JOIN account_analytic_tag as anltag ON (anltagrel.account_analytic_tag_id = anltag.id) 
                             LEFT JOIN account_analytic_distribution as anldis ON (anltag.id = anldis.tag_id) 
                             LEFT JOIN account_analytic_group as anlgroup ON (anldis.analytic_group_id = anlgroup.id) 
                             LEFT JOIN account_analytic_account as anlacc ON  (anldis.account_id = anlacc.id)'''

            if data['analytic_ids'] or data['analytic_tag_ids'] or data['analytic_group_ids'] or data['analytic_groups_comparison']:
                sql += ''' COALESCE(SUM((anldis.percentage/100) * l.debit),0) AS debit, 
                           COALESCE(SUM((anldis.percentage/100) * l.credit),0) AS credit, 
                           (COALESCE(SUM((anldis.percentage/100) * l.debit),0) - COALESCE(SUM((anldis.percentage/100) * l.credit),0)) AS balance '''
                
                if data['consolidate'] != 'on':
                    if data['analytic_ids']:
                        filters += ' AND anlacc.id IN %s' % str(tuple(data.get('analytic_ids').ids) + tuple([0]))
                    if data['analytic_tag_ids']:
                        filters += ' AND anltag.id IN %s' % str(tuple(data.get('analytic_tag_ids').ids) + tuple([0]))
                    if data.get('analytic_groups_comparison'):
                        analytic_groups_comparison_ids = data.get('analytic_groups_comparison').ids
                        if analytic_groups_comparison_ids:
                            filters += ' AND anltag.id IN %s' % str(tuple(analytic_groups_comparison_ids) + tuple([0]))

            else:
                sql += ''' COALESCE(SUM(l.debit),0) AS debit, 
                           COALESCE(SUM(l.credit),0) AS credit, 
                           (COALESCE(SUM(l.debit),0) - COALESCE(SUM(l.credit),0)) AS balance '''

            if  "Balance Sheet" in data.get('report_name'):
                last_period = False
                last_period = self._check_last_period(comp, data.get('date_to'))
                if last_period:
                    last_period = last_period[0]
                    last_period = (last_period['date_end'] + timedelta(days=1)).strftime("%Y-%m-%d")
                    data.update({'date_from' : last_period})

            if data['target_move'] == 'posted':
                filters += " AND m.state = 'posted'"
            else:
                filters += " AND m.state in ('draft','posted')"

            if data['intercompany_transaction'] == 'on':
                filters += " AND (m.is_intercompany_transaction != true or m.is_intercompany_transaction isnull) "

            if data['closing_balance_filter'] == 'on':
                filters += " AND j.type != 'opening' "

            if data.get('opening_balance_comparasion'):
                if init_balance:
                    filters += " AND j.type = 'opening_balance' "
                else:
                    filters += " AND j.type != 'opening_balance' "

            if data['consolidate'] != 'on':
                if data['journals']:
                    filters += ' AND j.id IN %s' % str(tuple(data['journals'].ids) + tuple([0]))

            if data['book'] == 'fiscal':
                filters += " AND (m.is_fiscal_book_exclude isnull or m.is_fiscal_book_exclude = false)"

            if data.get('date_from'):
                filters += " AND l.date >= '%s'" % data.get('date_from')
            if data.get('date_to'):
                filters += " AND l.date <= '%s'" % data.get('date_to')
            
            if data.get('branch_ids'):
                filters += ' AND m.branch_id IN %s' % str(tuple(data.get('branch_ids').ids) + tuple([0]))

            if data.get('branch_ids_comparison'):
                filters += ' AND m.branch_id IN %s' % str(tuple(data.get('branch_ids_comparison').ids) + tuple([0]))

            sql_query = sql +" FROM "+ tables + filters + init_filters + group_by
            cr.execute(sql_query, params)
            result_query = cr.dictfetchall()
            category_res = []
            move_cat=[]

            sql_move_lines = '''SELECT 
                                    tb.account_id as m_id, 
                                    COALESCE(SUM(tb.debit),0) AS debit, 
                                    COALESCE(SUM(tb.credit),0) AS credit,                                             
                                    (COALESCE(SUM(tb.debit),0) - COALESCE(SUM(tb.credit),0)) AS balance 
                                from 
                                    (''' + sql_query + ''') as tb 
                                where 
                                    tb.account_id in %s 
                                GROUP BY tb.account_id '''

            if data['report_name'] == "Balance Sheet" and (not data.get('branch_ids_comparison') or not data.get('analytic_groups_comparison')):
                if data.get('date_from'):
                    filter_fs = ""
                    filter_fs += " AND sap.valid_value = true AND sap.date_end < '%s' " % data.get('date_from')
                    filter_fs += " AND ibl.report_name = '%s' " % data.get('report_name')
                    if not is_period_value:
                        sql_move_lines = '''SELECT     
                                                tb.m_id as m_id,
                                                COALESCE(SUM(tb.debit),0) AS debit, 
                                                COALESCE(SUM(tb.credit),0) AS credit, 
                                                COALESCE(SUM(tb.balance),0) AS balance
                                            from
                                                (
                                                    (
                                                        SELECT 
                                                            tb.account_id as m_id, 
                                                            COALESCE(SUM(tb.debit),0) AS debit, 
                                                            COALESCE(SUM(tb.credit),0) AS credit, 
                                                            (COALESCE(SUM(tb.debit),0) - COALESCE(SUM(tb.credit),0)) AS balance 
                                                        from 
                                                            (''' + sql_query + ''') as tb 
                                                        where 
                                                            tb.account_id in %s 
                                                        GROUP BY tb.account_id 
                                                    )
                                                    UNION
                                                    (
                                                        SELECT 
                                                            ibl.account_id as m_id,
                                                            ibl.debit_amount as debit,
                                                            ibl.credit_amount as credit,
                                                            ibl.balance_amount as balance
                                                        FROM sh_fiscal_year sfy 
                                                        inner join sh_account_period sap on sfy.id = sap.fiscal_year_id
                                                        inner join initial_balance_line ibl on sap.id = ibl.period_id
                                                        WHERE sfy.company_id = ''' +str(comp)+ ''' AND sap.date_start != sap.date_end
                                                        ''' + filter_fs + ''' 
                                                        order by sap.date_start desc
                                                    )
                                                ) as tb
                                            GROUP BY tb.m_id '''

            params_move_lines = params + (tuple(move_lines),)
            cr.execute(sql_move_lines, params_move_lines)

            new_move_lines = cr.dictfetchall()

            for row in result_query:
                balance = 0
                move_line_value = list(filter(lambda x: x['m_id'] == row['account_id'], new_move_lines))
                row['debit'] = (round(move_line_value[0]['debit'], 2)) if move_line_value else 0
                row['credit'] = (round(move_line_value[0]['credit'], 2)) if move_line_value else 0
                row['balance'] = (round(move_line_value[0]['balance'], 2)) if move_line_value else 0
                row['m_id'] = row['account_id']
                move_lines[row.pop('account_id')].append(row)
            # Calculate the debit, credit and balance for Accounts
            account_res = []
            for account in accounts:
                currency = account.currency_id and account.currency_id or account.company_id.currency_id
                res = dict((fn, 0.0) for fn in ['debit', 'credit', 'balance'])
                res['company_id'] = comp
                res['code'] = account.code
                res['name'] = account.name
                res['id'] = account.id
                res['ojk_report_name_english'] = ''
                res['move_lines'] = move_lines[account.id]
                move_line_value = list(filter(lambda x: x['m_id'] == account.id, new_move_lines))
                if move_line_value :
                    res['debit'] = (round(move_line_value[0]['debit'], 2))
                    res['credit'] = (round(move_line_value[0]['credit'], 2))
                    res['balance'] = (round(move_line_value[0]['balance'], 2))
                else:
                    res['debit'] = 0
                    res['credit'] = 0
                    res['balance'] = 0
                    res['amount_currency'] = 0
                if data.get('consolidate') == 'on' or data.get('entities_comparison') == 'on':
                    if comp != self.env.company.id:
                        parent = comp_ids.filtered(lambda z: z['child_company_id'].id == comp).line_ids.filtered(lambda x: x['target_account'].code == account.code and x['account_id'])
                        if parent:
                            res['code'] = parent.sudo().account_id.code
                            res['name'] = parent.sudo().account_id.name
                            res["debit"] = parent.map_id.child_company_id.currency_id._convert(res["debit"], parent.map_id.company_id.currency_id, parent.map_id.company_id, fields.Date.context_today(self)) * (parent.map_id.ownership / 100)
                            res["credit"] = parent.map_id.child_company_id.currency_id._convert(res["credit"], parent.map_id.company_id.currency_id, parent.map_id.company_id, fields.Date.context_today(self)) * (parent.map_id.ownership / 100)
                            res["balance"] = parent.map_id.child_company_id.currency_id._convert(res["balance"], parent.map_id.company_id.currency_id, parent.map_id.company_id, fields.Date.context_today(self)) * (parent.map_id.ownership / 100)
                            if 'move_lines' in res:
                                for mv in res['move_lines']:
                                    mv['amount_currency'] = mv['amount_currency'] * (parent.map_id.ownership / 100)
                                    mv['debit'] = parent.map_id.child_company_id.currency_id._convert(mv['debit'], parent.map_id.company_id.currency_id, parent.map_id.company_id, fields.Date.context_today(self)) * (parent.map_id.ownership / 100)
                                    mv['credit'] = parent.map_id.child_company_id.currency_id._convert(mv['credit'], parent.map_id.company_id.currency_id, parent.map_id.company_id, fields.Date.context_today(self)) * (parent.map_id.ownership / 100)
                                    mv['balance'] = parent.map_id.child_company_id.currency_id._convert(mv['balance'], parent.map_id.company_id.currency_id, parent.map_id.company_id, fields.Date.context_today(self)) * (parent.map_id.ownership / 100)
                    else:
                        account_map_line = self.env['account.account.map.line'].search([('target_account','=',account.id),('target_company','=',self.env.company.id)], limit=1)
                        if account_map_line:
                            res["debit"] = account_map_line.map_id.child_company_id.currency_id._convert(res["debit"], account_map_line.map_id.company_id.currency_id, account_map_line.map_id.company_id, fields.Date.context_today(self)) * (account_map_line.map_id.ownership / 100)
                            res["credit"] = account_map_line.map_id.child_company_id.currency_id._convert(res["credit"], account_map_line.map_id.company_id.currency_id, account_map_line.map_id.company_id, fields.Date.context_today(self)) * (account_map_line.map_id.ownership / 100)
                            res["balance"] = account_map_line.map_id.child_company_id.currency_id._convert(res["balance"], account_map_line.map_id.company_id.currency_id, account_map_line.map_id.company_id, fields.Date.context_today(self)) * (account_map_line.map_id.ownership / 100)
                            if 'move_lines' in res:
                                for mv in res['move_lines']:
                                    mv['amount_currency'] = mv['amount_currency'] * (account_map_line.map_id.ownership / 100)
                                    mv['debit'] = account_map_line.map_id.child_company_id.currency_id._convert(mv['debit'], account_map_line.map_id.company_id.currency_id, account_map_line.map_id.company_id, fields.Date.context_today(self)) * (account_map_line.map_id.ownership / 100)
                                    mv['credit'] = account_map_line.map_id.child_company_id.currency_id._convert(mv['credit'], account_map_line.map_id.company_id.currency_id, account_map_line.map_id.company_id, fields.Date.context_today(self)) * (account_map_line.map_id.ownership / 100)
                                    mv['balance'] = account_map_line.map_id.child_company_id.currency_id._convert(mv['balance'], account_map_line.map_id.company_id.currency_id, account_map_line.map_id.company_id, fields.Date.context_today(self)) * (account_map_line.map_id.ownership / 100)

                if data['all_account'] == 'on':
                    account_res.append(res)
                elif res['credit'] != 0 or res['debit'] != 0 or res['balance'] != 0:
                    account_res.append(res)
                else:
                    if display_account == 'all':
                        account_res.append(res)
                    if display_account == 'movement' and res.get('move_lines'):
                        account_res.append(res)
                    if display_account == 'not_zero' and not currency.is_zero(res['balance']):
                        account_res.append(res)            
            tmp_result.append(account_res)
        result = tmp_result[0]

        if len(tmp_result) > 1:
            i = 1
            while i < len(tmp_result):
                for tmp_res in tmp_result[i]:
                    list_code_acc = list(filter(lambda x: x['code'] == tmp_res['code'], result))
                    if list_code_acc:
                        for code_acc in list_code_acc:
                            code_acc['debit'] += tmp_res['debit']
                            code_acc['credit'] += tmp_res['credit']
                            code_acc['balance'] += tmp_res['balance']
                            if "new_code" not in code_acc:
                                code_acc['new_code'] = False
                            if 'move_lines' in code_acc:
                                if 'move_lines' in tmp_res:
                                    for mv in tmp_res['move_lines']:
                                        (code_acc['move_lines']).append(mv)
                    else:
                        tmp_res['new_code'] = True
                        result.append(tmp_res)
                i += 1

        return result

    def _compute_account_balance_ytd(self, accounts):
        """Compute YTD balance for the provided accounts."""
        
        # mapping Standard (Dipakai jika tidak ada filter analytic)
        mapp = {
            'balance': "COALESCE(SUM(account_move_line.debit), 0) - COALESCE(SUM(account_move_line.credit), 0) as balance",
            'debit': "COALESCE(SUM(account_move_line.debit), 0) as debit",
            'credit': "COALESCE(SUM(account_move_line.credit), 0) as credit",
        }

        # Mapping Analytic (HANYA dipakai jika ada filter analytic AKTIF)
        mapp_analytic = {
            'balance': (
                "COALESCE(SUM((anldis.percentage/100) * account_move_line.debit),0) - "
                "COALESCE(SUM((anldis.percentage/100) * account_move_line.credit), 0) as balance"
            ),
            'debit': "COALESCE(SUM((anldis.percentage/100) * account_move_line.debit), 0) as debit",
            'credit': "COALESCE(SUM((anldis.percentage/100) * account_move_line.credit), 0) as credit",
        }

        ctx = self.env.context
        
        # ==============================================================================
        # FIX LOGICCC!!!: Gunakan .get() untuk mengecek nilai (Truthiness), bukan keberadaan key
        # masalah sebelumnya: ctx['analytic_ids'] = False dianggap True oleh 'in ctx'
        # ==============================================================================
        use_analytic_formula = (
            ctx.get('analytic_ids') or 
            ctx.get('analytic_tag_ids') or 
            ctx.get('analytic_group_ids') or 
            ctx.get('analytic_groups_comparison')
        )

        if use_analytic_formula:
            mapping = mapp_analytic
            join_analytic = (
                " LEFT JOIN account_analytic_tag_account_move_line_rel as anltagrel "
                " ON (anltagrel.account_move_line_id = account_move_line.id)"
                " LEFT JOIN account_analytic_tag as anltag "
                " ON (anltagrel.account_analytic_tag_id = anltag.id)"
                " LEFT JOIN account_analytic_distribution as anldis "
                " ON (anltag.id = anldis.tag_id)"
                " LEFT JOIN account_analytic_group as anlgroup "
                " ON (anldis.analytic_group_id = anlgroup.id)"
                " LEFT JOIN account_analytic_account as anlacc "
                " ON (anldis.account_id = anlacc.id)"
            )
        else:
            mapping = mapp
            join_analytic = ""

        res = {account.id: dict((fn, 0.0) for fn in mapping.keys()) for account in accounts}

        if not accounts:
            return res

        # Get default Odoo filters
        tables, where_clause, where_params = self.env['account.move.line']._query_get()
        tables = tables.replace('"', '') if tables else "account_move_line"

        # FIX BRANCH REGEX (just in case)
        if 'branch_id' in where_clause:
            clean_in_pattern = r'"account_move_line__move_id"\."branch_id" in \(%s(?:,%s)*\)'
            where_clause = re.sub(clean_in_pattern, ' 1=1 ', where_clause)
            clean_null_pattern = r'"account_move_line__move_id"\."branch_id" IS NULL'
            where_clause = re.sub(clean_null_pattern, ' 1=1 ', where_clause)
            final_count = where_clause.count('%s')
            where_params = where_params[:final_count]

        wheres = [where_clause.strip()] if where_clause.strip() else []
        filters = " AND ".join(wheres)
        filters = filters.replace('account_move_line__move_id', 'am')

        ytd_date_to = date.today()
        ytd_date_from = date(ytd_date_to.year, 1, 1)

        if len(where_params) >= 2:
            where_params[0] = ytd_date_to.strftime('%Y-%m-%d')
            where_params[1] = ytd_date_from.strftime('%Y-%m-%d')

        # Additional filters from context
        if 'all_account' in ctx and ctx['all_account'] == 'off':
            if ctx.get('analytic_groups_comparison'):
                filters += ' AND anltag.id IN %s ' % str(tuple(ctx['analytic_groups_comparison'].ids) + tuple([0]))
            if ctx.get('analytic_ids'):
                filters += ' AND anlacc.id IN %s ' % str(tuple(ctx['analytic_ids'].ids) + (0,))
            if ctx.get('analytic_tag_ids'):
                filters += ' AND anltag.id IN %s ' % str(tuple(ctx['analytic_tag_ids'].ids) + (0,))
        
        if 'consolidate' in ctx and ctx['consolidate'] == 'on':
            filters += " AND (am.is_intercompany_transaction != true or am.is_intercompany_transaction isnull) "
        if 'intercompany_transaction' in ctx and ctx['intercompany_transaction'] == 'on':
            filters += " AND (am.is_intercompany_transaction != true or am.is_intercompany_transaction isnull) "
        if 'closing_balance_filter' in ctx and ctx['closing_balance_filter'] == 'on':
            filters += " AND j.type != 'opening' "
        if ctx.get('opening_balance_comparasion'):
            if ctx.get('init_balance'):
                filters += " AND j.type = 'opening_balance' "
            else:
                filters += " AND j.type != 'opening_balance' "

        # Build SQL query
        request = (
            "SELECT account_move_line.account_id as id, "
            + ', '.join(mapping.values())
            + " FROM account_move_line account_move_line "
            + " JOIN account_move am ON account_move_line.move_id=am.id "
            + " JOIN account_journal j ON am.journal_id=j.id "
            + " JOIN account_account as acc ON acc.id = account_move_line.account_id "
            + join_analytic
            + " WHERE account_move_line.account_id IN %s "
            + (" AND " + filters if filters else "")
            + " GROUP BY account_move_line.account_id"
        )

        params = (tuple(accounts._ids),) + tuple(where_params)

        self.env.cr.execute(request, params)
        query_res = self.env.cr.dictfetchall()

        for row in query_res:
            res[row['id']] = row

        return res

    def _compute_account_balance(self, accounts):
        """ compute the balance, debit and credit for the provided accounts """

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
        
        # ==============================================================================
        # FXING: gunakan .get() untuk check nilai True/False, bukan 'in ctx'
        # ==============================================================================
        use_analytic_formula = (
            ctx.get('analytic_ids') or 
            ctx.get('analytic_tag_ids') or 
            ctx.get('analytic_group_ids') or 
            ctx.get('analytic_groups_comparison')
        )

        if use_analytic_formula:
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
            # tables = tables.replace('"', '') if tables else "account_move_line"
            
            if 'branch_id' in where_clause:
                clean_in_pattern = r'"account_move_line__move_id"\."branch_id" in \(%s(?:,%s)*\)'
                where_clause = re.sub(clean_in_pattern, ' 1=1 ', where_clause)
                clean_null_pattern = r'"account_move_line__move_id"\."branch_id" IS NULL'
                where_clause = re.sub(clean_null_pattern, ' 1=1 ', where_clause)
                final_count = where_clause.count('%s')
                where_params = where_params[:final_count]

            wheres = [""]
            if where_clause.strip():
                wheres.append(where_clause.strip())
            filters = " AND ".join(wheres)
            filters = filters.replace('account_move_line__move_id','am').replace('account_move_line', 'account_move_line')
            
            if 'all_account' in ctx:
                if ctx['all_account'] == 'off':
                    if ctx.get('analytic_groups_comparison'):
                        filters += ' AND anltag.id IN %s ' % str(tuple(ctx['analytic_groups_comparison'].ids) + tuple([0]))
                    if ctx.get('analytic_ids'):
                        filters += ' AND anlacc.id IN %s ' % str(tuple(ctx['analytic_ids'].ids) + tuple([0]))
                    if ctx.get('analytic_tag_ids'):
                        filters += ' AND anltag.id IN %s ' % str(tuple(ctx['analytic_tag_ids'].ids) + tuple([0]))                    
            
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

    def _compute_report_balance(self, reports):
        """returns a dictionary with key=the ID of a record and
         value=the credit, debit and balance amount
        computed for this record. If the record is of type :
        'accounts' : it's the sum of the linked accounts
        'account_type' : it's the sum of leaf accounts with
         such an account_type
        'account_report' : it's the amount of the related report
        'sum' : it's the sum of the children of this record
         (aka a 'view' record)"""

        res = {}
        fields = ['debit', 'credit', 'balance', 'ytd']
        for report in reports:
            if report.id in res:
                continue
            res[report.id] = dict((fn, 0.0) for fn in fields)
            if report.domain:
                acc_id_domain = self._add_account_from_domain(report.domain)
                acc_domain = self._compute_account_balance(acc_id_domain)
                acc_domain_ytd = self._compute_account_balance_ytd(acc_id_domain)

            if report.account_ids:
                account_balance = self._compute_account_balance(report.account_ids)
                account_balance_ytd = self._compute_account_balance_ytd(report.account_ids)

                res[report.id]= {'account': account_balance, 'debit': 0.0, 'credit': 0.0, 'balance': 0.0, 'ytd': 0.0}
                dr_sum = sum([ v.get('debit', 0.0) for v in account_balance.values()])
                cr_sum = sum([ v.get('credit', 0.0) for v in account_balance.values()])
                balance_sum = sum([ v.get('balance', 0.0) for v in account_balance.values()])
                ytd_sum = sum([ v.get('balance', 0.0) for v in account_balance_ytd.values()])
                res[report.id]['debit'] += dr_sum
                res[report.id]['credit'] += cr_sum
                res[report.id]['balance'] += balance_sum
                res[report.id]['ytd'] += ytd_sum
                if report.domain:
                    res[report.id]['debit'] += sum([ v.get('debit', 0.0) for v in acc_domain.values()])
                    res[report.id]['credit'] += sum([ v.get('credit', 0.0) for v in acc_domain.values()])
                    res[report.id]['balance'] += sum([ v.get('balance', 0.0) for v in acc_domain.values()])
                    res[report.id]['ytd'] += sum([ v.get('balance', 0.0) for v in acc_domain_ytd.values()])

            if report.account_type_ids:
                accounts = self.env['account.account'].search([('user_type_id', 'in', report.account_type_ids.ids)])
                account_balance = self._compute_account_balance(accounts)
                account_balance_ytd = self._compute_account_balance_ytd(accounts)

                res[report.id]= {'account': account_balance, 'debit': 0.0, 'credit': 0.0, 'balance': 0.0, 'ytd': 0.0}
                dr_sum = sum([ v.get('debit', 0.0) for v in account_balance.values()])
                cr_sum = sum([ v.get('credit', 0.0) for v in account_balance.values()])
                balance_sum = sum([ v.get('balance', 0.0) for v in account_balance.values()])
                ytd_sum = sum([ v.get('balance', 0.0) for v in account_balance_ytd.values()])
                res[report.id]['debit'] += dr_sum
                res[report.id]['credit'] += cr_sum
                res[report.id]['balance'] += balance_sum
                res[report.id]['ytd'] += ytd_sum
                if report.domain:
                    res[report.id]['debit'] += sum([ v.get('debit', 0.0) for v in acc_domain.values()])
                    res[report.id]['credit'] += sum([ v.get('credit', 0.0) for v in acc_domain.values()])
                    res[report.id]['balance'] += sum([ v.get('balance', 0.0) for v in acc_domain.values()])
                    res[report.id]['ytd'] += sum([ v.get('balance', 0.0) for v in acc_domain_ytd.values()])
            
            if report.account_report_id:
                res_account_report = self._compute_report_balance(report.account_report_id)
                if res_account_report:
                    res[report.id]['debit'] += res_account_report[report.account_report_id.id]['debit']
                    res[report.id]['credit'] += res_account_report[report.account_report_id.id]['credit']
                    res[report.id]['balance'] += res_account_report[report.account_report_id.id]['balance']
                    res[report.id]['ytd'] += res_account_report[report.account_report_id.id]['ytd']
                    if report.domain:
                        res[report.id]['account'] = res_account_report[report.account_report_id.id]['account']
                        res[report.id]['debit'] += sum([ v.get('debit', 0.0) for v in acc_domain.values()])
                        res[report.id]['credit'] += sum([ v.get('credit', 0.0) for v in acc_domain.values()])
                        res[report.id]['balance'] += sum([ v.get('balance', 0.0) for v in acc_domain.values()])
                        res[report.id]['ytd'] += sum([ v.get('balance', 0.0) for v in acc_domain_ytd.values()])
            if report.children_ids:
                # it's the sum of the children of this account.report
                db_sum = cr_sum = bal_sum = ytd_sum = 0.0
                for children_id in report.children_ids:
                    res_sum = self._compute_report_balance(children_id)                    
                    db_sum += res_sum[children_id.id]['debit']
                    cr_sum += res_sum[children_id.id]['credit']
                    bal_sum += res_sum[children_id.id]['balance']
                    ytd_sum += res_sum[children_id.id]['ytd']
                res[report.id]['debit'] += db_sum
                res[report.id]['credit'] += cr_sum
                res[report.id]['balance'] += bal_sum
                res[report.id]['ytd'] += ytd_sum

            if report.formulas:
                formulas = report._split_formulas()                
                if report.code:
                    formula=[]
                    operator=[]
                    for v in formulas.values():
                        formula = self._split_formulas(v)
                        operator = self._split_operator(v)
                        no = 0
                        for f in formula:
                            rep_code = f.split('.')
                            rep_id = self.env['account.financial.report'].search([('code', '=', rep_code[0])])
                            if rep_id:
                                repo = self._compute_report_balance(rep_id)
                                if no == 0:
                                    res[report.id]['debit'] += repo[rep_id.id]['debit']
                                    res[report.id]['credit'] += repo[rep_id.id]['credit']
                                    res[report.id]['balance'] += repo[rep_id.id]['balance']
                                    res[report.id]['ytd'] += repo[rep_id.id]['ytd']
                                else:
                                    result_debit = str(res[report.id]['debit']) + str(operator[no-1]) + str(repo[rep_id.id]['debit'])
                                    result_credit = str(res[report.id]['credit']) + str(operator[no-1]) + str(repo[rep_id.id]['credit'])
                                    result_balance = str(res[report.id]['balance']) + str(operator[no-1]) + str(repo[rep_id.id]['balance'])
                                    result_ytd = str(res[report.id]['ytd']) + str(operator[no-1]) + str(repo[rep_id.id]['ytd'])
                                    res[report.id]['debit'] = eval(result_debit)
                                    res[report.id]['credit'] = eval(result_credit)
                                    res[report.id]['balance'] = eval(result_balance)
                                    res[report.id]['ytd'] = eval(result_ytd)
                            no += 1
            # if res[report.id]['balance'] != 0:
            #     res[report.id]['balance'] = res[report.id]['balance'] * int(report.sign)
        return res

    def get_account_lines(self, data):
        lines = []
        account_report = data['account_report_id']
        child_reports = account_report._get_children_by_order()
        res = self.with_context(data.get('used_context'))._compute_report_balance(child_reports)        
        for report in child_reports:
            r_name = str(report.name)
            r_name = re.sub('[^0-9a-zA-Z]+', '', r_name)
            if report.parent_id:
                p_name = str(report.parent_id.name)
                p_name = re.sub('[^0-9a-zA-Z]+', '', p_name) + str(report.parent_id.id)
            else:
                p_name = False

            child_ids = []
            for chd in report.children_ids:
                child_ids.append(chd.id)
                
            vals = {
                'r_id': report.id,
                'p_id': report.parent_id.id,
                'report_type': report.type,
                'c_ids': child_ids,
                'id': r_name + str(report.id),
                'sequence': report.sequence,
                'parent': p_name,
                'name': report.name,
                'balance': res[report.id]['debit']-res[report.id]['credit'],
                'ytd': res[report.id]['ytd'],
                'type': 'report',
                'level': report.level,
                'account_type': report.type or False,
                'is_present': False,
                'report_sign': float(report.sign),
                # used to underline the financial report balances
            }

            try:
                vals['ojk_report_name_english'] = report.ojk_report_name_english or ''
            except:
                vals['ojk_report_name_english'] = ''

            if data['debit_credit']:
                vals['debit'] = res[report.id]['debit']
                vals['credit'] = res[report.id]['credit']

            lines.append(vals)

            if res[report.id].get('account'):
                sub_lines = []
                for account_id, value in res[report.id]['account'].items():
                    # if there are accounts to display,
                    #  we add them to the lines with a level equals
                    #  to their level in
                    # the COA + 1 (to avoid having them with a too low level
                    #  that would conflicts with the level of data
                    # financial reports for Assets, liabilities...)
                    flag = False
                    account = self.env['account.account'].browse(account_id)
                    vals = {
                        'r_id': False,
                        'p_id': report.id,
                        'report_type': 'accounts',
                        'c_ids': [],
                        'account': account.id,
                        'code': account.code,
                        'a_id': account.code + re.sub('[^0-9a-zA-Z]+', 'acnt', account.name) + str(account.id),
                        'name': account.code + '-' + account.name,
                        'balance': value['debit']-value['credit'] or 0.0,
                        'ytd': res[report.id]['ytd'] or 0.0,
                        'type': 'account',
                        'parent': r_name + str(report.id),
                        'level': (report.display_detail == 'detail_with_hierarchy' and 5),
                        'account_type': account.internal_type,
                        'report_sign': float(report.sign),
                    }
                    account_map_line = self.env['account.account.map.line'].search([('target_account','=',account.id),('company_id','=',self.env.company.id)], limit=1)
                    if account_map_line and account_map_line.account_id:
                        vals['code'] = account_map_line.account_id.code
                        vals['name'] = account_map_line.account_id.code + '-' + account_map_line.account_id.name
                    if data.get('budget') == 'on':
                        flag = True
                    if data.get('all_account') == 'on':
                        flag = True                    
                    parent_account = data.get('used_context')
                    if data.get('consolidate') == 'on' and account.code in parent_account.get('parent_account'):
                        flag = True
                    if data['debit_credit']:
                        vals['debit'] = value['debit']
                        vals['credit'] = value['credit']
                        if not account.company_id.currency_id.is_zero(vals['debit']) or not account.company_id.currency_id.is_zero(vals['credit']):
                            flag = True
                    if not account.company_id.currency_id.is_zero(vals['balance']):
                        flag = True
                    if flag:
                        sub_lines.append(vals)
                lines += sorted(sub_lines,key=lambda sub_line: sub_line['name'])
        return lines

    @api.model
    def _get_report_values(self, data, company_id, is_period_value=False):
        docs = data['model']
        display_account = data['display_account']
        init_balance = data.get('init_balance', False)
        journals = data['journals']
        list_company=[]
        context = dict(self.env.context)
        if 'consolidate' in data:
            if data['consolidate'] == 'on':
                list_company.append(company_id.id)   
                comp_ids = self.env['account.account.map'].search([('company_id', '=', company_id.id)])
                for comp_id in comp_ids:
                    if comp_id.child_company_id:
                        if comp_id.child_company_id.id in context['allowed_company_ids']:
                            list_company.append(comp_id.child_company_id.id)
            else:
                list_company.append(company_id.id)
        else:
            list_company.append(company_id.id)

        context.update({'allowed_company_ids' : list_company})
        self.env.context = context
        comp = self.env['res.company'].search([('id', 'in', list_company)])
        self.env.companies = comp

        accounts = self.env['account.account'].sudo().search([('company_id', 'in', list_company)])
        if not accounts:
            raise UserError(_("No Accounts Found! Please Add One"))

        # --- 1st run: original period ---
        account_res = self._get_accounts(accounts, init_balance, display_account, data, list_company, is_period_value=is_period_value)

        # --- 2nd run: YTD ---
        ytd_data = data.copy()
        ytd_data['date_from'] = fields.Date.start_of(data['date_to'], 'year')  # Jan 1 of same year as date_to
        account_res_ytd = self._get_accounts(
            accounts, init_balance, display_account, ytd_data, list_company, is_period_value=is_period_value
        )

        # Create lookup for YTD balance and add to original account_res
        ytd_lookup = {acc['code']: acc['balance'] for acc in account_res_ytd}
        for acc in account_res:
            acc['ytd'] = ytd_lookup.get(acc['code'], 0.0)

        debit_total = 0
        debit_total = 0
        credit_total = 0
        debit_balance = 0

        total_all = []
        debit_total = sum(x['debit'] for x in account_res)
        credit_total = sum(x['credit'] for x in account_res)
        debit_balance = round(debit_total, 2) - round(credit_total, 2)

        final_account_res = account_res
        if data['budget'] == 'on' or data['budget_new'] == 'on':
            final_account_res = []
            date_from = fields.Date.from_string(data['date_from'])
            date_to = fields.Date.from_string(data['date_to'])
            if data['budget'] == 'on':
                where = ''
                if data['report_name']:
                    account_plan_id = ''
                    if 'Profit and Loss' in data['report_name']:
                        account_plan_id = 'profit_lose'
                    elif 'Balance Sheet' in data['report_name']:
                        account_plan_id = 'balance_sheet'
                    if account_plan_id:
                        where = where + ' AND ' if where else ''
                        where += "account_plan_id = '%s'" % account_plan_id
                month_range = []
                if date_from and date_to:
                    month_range = self.get_month_list(date_from, date_to)
                    year_list = []
                    for month in month_range:
                        year = month.split('-')[1]
                        year_list.append(year)
                    if year_list:
                        year_list = list(set(year_list))
                        if len(year_list) == 1:
                            where = where + ' AND ' if where else ''
                            where += "year_name = '%s'" % str(year_list[0])
                        elif len(year_list) > 1:
                            where = where + ' AND ' if where else ''
                            where += "year_name in %s" % str(tuple(year_list))
                if where:
                    where = ' WHERE ' + where
                sql = '''SELECT 
                    year_name, account_id, 
                    jan_month, jan_actual, 
                    feb_month, feb_actual, 
                    march_month, march_actual,
                    april_month, april_actual,
                    may_month, may_actual,
                    june_month, june_actual,
                    july_month, july_actual,
                    august_month, august_actual,
                    sep_month, sep_actual,
                    oct_month, oct_actual,
                    nov_month, nov_actual,
                    dec_month, dec_actual
                    FROM monthly_account_budget_lines
                '''
                self.env.cr.execute(sql + where)
                budget_res = self.env.cr.dictfetchall()

                for account_line in account_res:
                    planned_amount = 0.0
                    actual_amount = 0.0
                    if not month_range:
                        planned_list = [
                            'jan_month',
                            'feb_month',
                            'march_month',
                            'april_month',
                            'may_month',
                            'june_month',
                            'july_month',
                            'august_month',
                            'sep_month',
                            'oct_month',
                            'nov_month',
                            'dec_month',
                        ]
                        actual_list = [
                            'jan_actual',
                            'feb_actual',
                            'march_actual',
                            'april_actual',
                            'may_actual',
                            'june_actual',
                            'july_actual',
                            'august_actual',
                            'sep_actual',
                            'oct_actual',
                            'nov_actual',
                            'dec_actual',
                        ]
                        for budget_line in budget_res:
                            for planned_item in planned_list:
                                planned_amount += budget_line.get(planned_item)
                            for actual_item in actual_list:
                                actual_amount += budget_line.get(actual_item)
                    if month_range:
                        for item in month_range:
                            item_split = item.split('-')
                            month_name = item_split[0]
                            year_name = item_split[1]
                            for budget_line in budget_res:
                                if budget_line.get('year_name') == year_name:
                                    if month_name == 'January':
                                        planned_amount += budget_line.get('jan_month')
                                        actual_amount += budget_line.get('jan_actual')
                                    elif month_name == 'February':
                                        planned_amount += budget_line.get('feb_month')
                                        actual_amount += budget_line.get('feb_actual')
                                    elif month_name == 'March':
                                        planned_amount += budget_line.get('march_month')
                                        actual_amount += budget_line.get('march_actual')
                                    elif month_name == 'April':
                                        planned_amount += budget_line.get('april_month')
                                        actual_amount += budget_line.get('april_actual')
                                    elif month_name == 'May':
                                        planned_amount += budget_line.get('may_month')
                                        actual_amount += budget_line.get('may_actual')
                                    elif month_name == 'June':
                                        planned_amount += budget_line.get('june_month')
                                        actual_amount += budget_line.get('june_actual')
                                    elif month_name == 'July':
                                        planned_amount += budget_line.get('july_month')
                                        actual_amount += budget_line.get('july_actual')
                                    elif month_name == 'August':
                                        planned_amount += budget_line.get('august_month')
                                        actual_amount += budget_line.get('august_actual')
                                    elif month_name == 'September':
                                        planned_amount += budget_line.get('sep_month')
                                        actual_amount += budget_line.get('sep_actual')
                                    elif month_name == 'October':
                                        planned_amount += budget_line.get('oct_month')
                                        actual_amount += budget_line.get('oct_actual')
                                    elif month_name == 'November':
                                        planned_amount += budget_line.get('nov_month')
                                        actual_amount += budget_line.get('nov_actual')
                                    elif month_name == 'December':
                                        planned_amount += budget_line.get('dec_month')
                                        actual_amount += budget_line.get('dec_actual')
                    account_line['planned_amount'] = planned_amount
                    account_line['actual_amount'] = actual_amount
                    final_account_res.append(account_line)

            elif data['budget_new'] == 'on':
                for account_line in account_res:
                    final_account_res.append(account_line)

        res_result = {
                        'doc_ids': self.ids,
                        'docs': docs,
                        'time': time,
                        'debit_total': debit_total,
                        'credit_total': credit_total,
                        'debit_balance': debit_balance,
                        'Accounts': final_account_res,
                        'total_all': total_all,
                     }

        return res_result