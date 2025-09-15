# # -*- coding: utf-8 -*-

import os
import tempfile
import base64
from openpyxl import Workbook
from openpyxl.styles import Border, Side, PatternFill, Font, GradientFill, Alignment, NamedStyle

from dateutil.relativedelta import relativedelta
from datetime import datetime, timezone, timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

MONTH = [   ('01', 'January'), ('02', 'February'), ('03', 'March'), ('04', 'April'),('05', 'May'),
            ('06', 'June'),('07', 'July'), ('08', 'August'), ('09', 'September'),
            ('10', 'October'), ('11', 'November'), ('12', 'December')]

class Equip3ReportingAssetwizard(models.TransientModel):
    _inherit = 'equip3.reporting.asset.wizard'

    report_month = fields.Selection(
        selection=MONTH,
        string='Month',
        required=False
    )

    def get_datas(self):
        _asset_value_residual = self._get_asset_value_residual()
        accumulation_previous = self.get_accumulation_previous_datas()
        accumulation_additional = self.get_accumulation_additional_datas()
        book_year_previous = self.get_book_year_previous_datas()
        depreciations = self.get_depreciation_datas()

        # Build dynamic WHERE clause
        where = f"WHERE to_char(d.depreciation_date, 'YYYY') = '{self.year.name}'"
        
        # Optional month filter
        if self.report_month:
            where += f" AND to_char(d.depreciation_date, 'MM') = '{self.report_month}'"

        # Optional asset posted state filters
        if self.asset_asset_pos:
            if self.asset_asset_pos == 'Posted':
                where += " AND ( asset.state NOT IN ('draft') AND asset.state IS NOT NULL ) "
            elif self.asset_asset_pos == 'Non Posted':
                where += " AND asset.state IN ('draft') "

        # SQL Query
        query = f'''
            SELECT
                asset.id,
                rp.name,
                asset.po_ref,
                asset.asset_sequence,
                asset.location,
                asset.asset_type_1,
                aac.name AS category_id,
                asset.name,
                asset.first_depreciation_manual_date,
                asset.method_number,
                asset.salvage_value,
                asset.value AS gross_value,
                to_char(d.depreciation_date, 'YYYY')
            FROM account_asset_depreciation_line AS d
            INNER JOIN account_asset_asset AS asset ON asset.id = d.asset_id
            LEFT JOIN res_partner AS rp ON rp.id = asset.partner_id
            LEFT JOIN account_asset_category AS aac ON aac.id = asset.category_id
            {where}
            GROUP BY
                asset.id,
                rp.name,
                asset.po_ref,
                asset.asset_sequence,
                asset.location,
                asset.asset_type_1,
                aac.name,
                asset.name,
                asset.first_depreciation_manual_date,
                asset.method_number,
                asset.salvage_value,
                asset.value,
                to_char(d.depreciation_date, 'YYYY')
            ORDER BY
                asset.id,
                to_char(d.depreciation_date, 'YYYY')
        '''
        self._cr.execute(query)
        results = self._cr.fetchall()

        values = []
        for res in results:
            asset_type = res[5]
            if asset_type == 'non_building':
                asset_type = 'Non-Building'
            value = {
                'id': res[0],
                'partner_id': res[1],
                'po_ref': res[2],
                'asset_sequence': res[3],
                'location': res[4],
                'asset_type_1': asset_type,
                'category_id': res[6],
                'name': res[7],
                'first_depreciation_manual_date': res[8],
                'method_number': int(res[9]),
                'salvage_value': float(res[10] or 0.0),
                'gross_value': float(res[11]),
                'finish_date': res[8] + relativedelta(years=int(res[9])),
            }
            value['asset_value_residual'] = _asset_value_residual.get(value['id'])

            value['cost_previous'] = round(value.get('gross_value', 0.00), 2)
            value['cost_additional'] = 0
            value['cost_deduction'] = 0
            value['cost_ending'] = round((value.get('gross_value', 0.00) + 0 - 0), 2)

            value['accu_previous'] = round(accumulation_previous.get(value['id'], 0.00), 2)
            value['accu_additional'] = round(accumulation_additional.get(value['id'], 0.00), 2)
            value['accu_deduction'] = 0
            value['accu_ending'] = round((value['accu_previous'] + value['accu_additional'] - 0), 2)

            value['book_year_previous'] = round(book_year_previous.get(value['id'], 0.00), 2)
            value['book_year'] = round(value['gross_value'] - value['salvage_value'] - value['accu_ending'], 2)

            display_months = self.get_months()
            month_datas = []

            for month in display_months:
                _date = month['field'].replace('depreciation_expense,', '')
                _key = str(value.get('id')) + ',' + str(_date)
                value_amount = round(depreciations.get(_key, 0.00), 2)
                if not value_amount:
                    value_amount = 0
                month_datas.append({'value': value_amount})

            value['month_datas'] = month_datas
            values.append(value)

        return values


    def get_months(self):
        if not self.year or not self.year.name:
            return []

        year = self.year.name
        display_month = []

        month = int(self.report_month) if self.report_month else 0

        if month not in range(0, 13):
            raise ValidationError(_("Invalid month value."))

        months = range(1, 13) if month == 0 else [month]

        for m in months:
            _month = f"{m:02d}"
            date = datetime.strptime(f"{year}-{_month}-01", "%Y-%m-%d")
            display_month.append({
                'name': date.strftime('%b-%Y'),
                'type': 'calc',
                'field': f"depreciation_expense,{date.strftime('%Y-%m')}",
                'alignment': 'right',
                'number_format': True,
            })

        return display_month