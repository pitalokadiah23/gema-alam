from odoo import models, api, fields, _
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DF
from odoo.exceptions import ValidationError

stringed_df = f"'{DF}'"

import json
from datetime import datetime, date, timedelta
from io import BytesIO
from odoo.tools import xlsxwriter
import base64
from collections import defaultdict
from itertools import groupby
import re
import io, base64
import xlsxwriter

class reportModelViewSipuuh(models.TransientModel):
    _name = 'report.model.view.sipuuh'

    perusahaan_id = fields.Char(required=True, string='Perusahaan')
    date_from = fields.Datetime(string='Start Date', required=True)
    date_to   = fields.Datetime(string='End Date', required=True)
    report_table = fields.Html()
    xls_file = fields.Binary(string="XLS Export")

    # ---------- helpers ----------
    def _parse_any_date(self, s):
        """Best-effort parse for Char date fields. Return date() or None."""
        if not s or not isinstance(s, str):
            return None
        s = s.strip()
        fmt_try = [
            "%Y-%m-%d", "%Y/%m/%d",
            "%d-%m-%Y", "%d/%m/%Y",
            "%d-%m-%y", "%d/%m/%y",
            "%m-%d-%Y", "%m/%d/%Y",
        ]
        for fmt in fmt_try:
            try:
                return datetime.strptime(s, fmt).date()
            except Exception:
                continue
        # last resort: pull yyyy-mm-dd-ish with regex
        m = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", s)
        if m:
            y, mth, d = map(int, m.groups())
            try:
                return date(y, mth, d)
            except Exception:
                return None
        return None

    def _date_of_rec(self, rec):
        """Prefer tanggal_loading, else tanggal_lhp; both are Char in your model."""
        return self._parse_any_date(rec.tanggal_loading) or self._parse_any_date(rec.tanggal_lhp)

    def _empty_bucket(self):
        return {
            'meranti':   {'batang': 0, 'vol': 0.0},
            'rimba':     {'batang': 0, 'vol': 0.0},
            'bangkirai': {'batang': 0, 'vol': 0.0},
        }

    def _key_for_kelompok(self, name):
        """Normalize kelompok_jenis into one of meranti/rimba/bangkirai."""
        s = (name or "").strip().lower()
        if 'meranti' in s:
            return 'meranti'
        if 'rimba' in s:
            return 'rimba'
        if 'bangkirai' in s or 'bankirai' in s:
            return 'bangkirai'
        # if none matches, you can choose to ignore or map to rimba:
        return None

    # ---------- main action ----------
    def action_render_rekap_html(self):
        """
        Build the table exactly like the sample:
        - Columns: Perusahaan | (Jenis Kayu: Meranti[R/L], Rimba Campuran[R/L], Bangkirai[R/L]) | Total
        - Rows: Saldo Awal, Saldo Akhir
        Only include sipuuh.data where kode_skshhk is empty/False.
        """
        self.ensure_one()

        comp_name = (self.perusahaan_id or '').strip()
        dfrom = fields.Datetime.context_timestamp(self, self.date_from).date()
        dto   = fields.Datetime.context_timestamp(self, self.date_to).date()

        # Gather all candidate rows (filter company + empty kode_skshhk)
        Rec = self.env['sipuuh.data'].sudo()
        candidates = Rec.search([
            ('perusahaan', '=', comp_name),
            '|', ('kode_skshhk', '=', False), ('kode_skshhk', '=', ''),
        ])

        # Buckets
        awal = self._empty_bucket()
        akhir = self._empty_bucket()

        for rec in candidates:
            rec_dt = self._date_of_rec(rec)
            if not rec_dt:
                # If no parsable date, skip from dated buckets
                continue

            k = self._key_for_kelompok(rec.kelompok_jenis)
            if not k:
                continue

            vol = float(rec.diameter_volume or 0.0)

            # saldo awal: strictly before date_from
            if rec_dt < dfrom:
                awal[k]['batang'] += 1
                awal[k]['vol']    += vol

            # saldo akhir: up to and including date_to
            if rec_dt <= dto:
                akhir[k]['batang'] += 1
                akhir[k]['vol']    += vol

        def fmtn(x):
            return "{:,.3f}".format(float(x or 0.0))

        # Inline styles to survive Odoo HTML sanitize
        tbl='style="width:100%; border-collapse:collapse; font-size:12px;"'
        th='style="border:1px solid #000; padding:4px; text-align:center; font-weight:bold;"'
        td='style="border:1px solid #000; padding:4px;"'
        td_c='style="border:1px solid #000; padding:4px; text-align:center;"'
        td_r='style="border:1px solid #000; padding:4px; text-align:right;"'

        # Build header with merged cells (rowspans/colspans)
        html = f"""
        <table {tbl}>
          <thead>
            <tr>
              <th {th} rowspan="2" style="width:25%;">Perusahaan</th>
              <th {th} colspan="6" style="width:65%;">Jenis Kayu</th>
              <th {th} rowspan="2" style="width:10%;">Total</th>
            </tr>
            <tr>
              <th {th} colspan="2">Kelompok Meranti</th>
              <th {th} colspan="2">Kelompok Rimba Campuran</th>
              <th {th} colspan="2">Kelompok Bangkirai</th>
            </tr>
            <tr>
              <th {th}></th>
              <th {th}>Batang</th>
              <th {th}>Volume (M3)</th>
              <th {th}>Batang</th>
              <th {th}>Volume (M3)</th>
              <th {th}>Batang</th>
              <th {th}>Volume (M3)</th>
              <th {th}>Volume (M3)</th>
            </tr>
          </thead>
          <tbody>
        """

        # Leftmost "Perusahaan" cell spans the two data rows
        total_awal = awal['meranti']['vol'] + awal['rimba']['vol'] + awal['bangkirai']['vol']
        total_akhir = akhir['meranti']['vol'] + akhir['rimba']['vol'] + akhir['bangkirai']['vol']

        html += f"""
            <tr>
              <td {td} rowspan="2" style="vertical-align:middle;">{comp_name}</td>
              <td {td_c}>Saldo Awal</td>
              <td {td_r}>{fmtn(awal['meranti']['vol'])}</td>
              <td {td_c}>{awal['rimba']['batang']}</td>
              <td {td_r}>{fmtn(awal['rimba']['vol'])}</td>
              <td {td_c}>{awal['bangkirai']['batang']}</td>
              <td {td_r}>{fmtn(awal['bangkirai']['vol'])}</td>
              <td {td_r}>{fmtn(total_awal)}</td>
            </tr>
            <tr>
              <td {td_c}>Saldo Akhir</td>
              <td {td_r}>{fmtn(akhir['meranti']['vol'])}</td>
              <td {td_c}>{akhir['rimba']['batang']}</td>
              <td {td_r}>{fmtn(akhir['rimba']['vol'])}</td>
              <td {td_c}>{akhir['bangkirai']['batang']}</td>
              <td {td_r}>{fmtn(akhir['bangkirai']['vol'])}</td>
              <td {td_r}>{fmtn(total_akhir)}</td>
            </tr>
          </tbody>
        </table>
        """

        self.report_table = html
        return True

    # # --- small helper to reuse the same aggregation as HTML ---
    # def _collect_buckets(self):
    #     self.ensure_one()
    #     comp = (self.perusahaan_id or '').strip()
    #     dfrom = fields.Datetime.context_timestamp(self, self.date_from).date()
    #     dto   = fields.Datetime.context_timestamp(self, self.date_to).date()

    #     Rec = self.env['sipuuh.data'].sudo()
    #     rows = Rec.search([
    #         ('perusahaan', '=', comp),
    #         '|', ('kode_skshhk', '=', False), ('kode_skshhk', '=', ''),
    #     ])

    #     def empty():
    #         return {
    #             'meranti':   {'batang': 0, 'vol': 0.0},
    #             'rimba':     {'batang': 0, 'vol': 0.0},
    #             'bangkirai': {'batang': 0, 'vol': 0.0},
    #         }

    #     awal, akhir = empty(), empty()

    #     def parse_any_date(s):
    #         if not s or not isinstance(s, str): return None
    #         for fmt in ("%Y-%m-%d","%d-%m-%Y","%d/%m/%Y","%Y/%m/%d","%m/%d/%Y","%m-%d-%Y"):
    #             try: return datetime.strptime(s.strip(), fmt).date()
    #             except Exception: pass
    #         return None

    #     def get_date(rec):
    #         return parse_any_date(rec.tanggal_loading) or parse_any_date(rec.tanggal_lhp)

    #     def key_kelompok(name):
    #         s = (name or '').lower()
    #         if 'meranti' in s:   return 'meranti'
    #         if 'rimba' in s:     return 'rimba'
    #         if 'bangkirai' in s or 'bankirai' in s: return 'bangkirai'
    #         return None

    #     for r in rows:
    #         dt = get_date(r)
    #         if not dt:
    #             continue
    #         k = key_kelompok(r.kelompok_jenis)
    #         if not k:
    #             continue
    #         vol = float(r.diameter_volume or 0.0)
    #         if dt < dfrom:
    #             awal[k]['batang'] += 1
    #             awal[k]['vol']    += vol
    #         if dt <= dto:
    #             akhir[k]['batang'] += 1
    #             akhir[k]['vol']    += vol

    #     return comp, awal, akhir

    def action_export_rekap_xlsx(self):
        """Export the recap as XLSX (same numbers as the HTML table)."""
        self.ensure_one()
        comp, awal, akhir = self._collect_buckets()

        total_awal  = awal['meranti']['vol'] + awal['rimba']['vol'] + awal['bangkirai']['vol']
        total_akhir = akhir['meranti']['vol'] + akhir['rimba']['vol'] + akhir['bangkirai']['vol']

        # workbook in memory
        output = io.BytesIO()
        wb = xlsxwriter.Workbook(output, {'in_memory': True})
        ws = wb.add_worksheet('Rekap')

        # formats
        hdr = wb.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter',
                             'border': 1})
        cell = wb.add_format({'border': 1})
        num  = wb.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.000'})
        mid  = wb.add_format({'border': 1, 'align': 'center'})

        # widths
        ws.set_column('A:A', 28)   # Perusahaan
        ws.set_column('B:B', 14)   # label (Saldo)
        ws.set_column('C:H', 14)

        # header rows (3 rows)
        # Row index base (0-based)
        r0 = 0
        ws.merge_range(r0, 0, r0+2, 0, 'Perusahaan', hdr)          # A1:A3
        ws.merge_range(r0, 1, r0,   6, 'Jenis Kayu', hdr)          # B1:G1
        ws.merge_range(r0, 7, r0+2, 7, 'Total', hdr)               # H1:H3

        ws.write(r0+1, 1, '', hdr)  # keeps grid tidy
        ws.merge_range(r0+1, 2, r0+1, 2, 'Kelompok Meranti', hdr)  # C2
        ws.merge_range(r0+1, 3, r0+1, 4, 'Kelompok Rimba Campuran', hdr)  # D2:E2
        ws.merge_range(r0+1, 5, r0+1, 6, 'Kelompok Bangkirai', hdr)       # F2:G2

        ws.write(r0+2, 1, '', hdr)
        ws.write(r0+2, 2, 'Volume (M3)', hdr)
        ws.write(r0+2, 3, 'Batang', hdr)
        ws.write(r0+2, 4, 'Volume (M3)', hdr)
        ws.write(r0+2, 5, 'Batang', hdr)
        ws.write(r0+2, 6, 'Volume (M3)', hdr)

        # data rows
        r = r0 + 3
        ws.merge_range(r, 0, r+1, 0, comp, mid)        # company spanning two rows

        # Saldo Awal
        ws.write(r, 1, 'Saldo Awal', mid)
        ws.write_number(r, 2, awal['meranti']['vol'], num)
        ws.write_number(r, 3, awal['rimba']['batang'], mid)
        ws.write_number(r, 4, awal['rimba']['vol'], num)
        ws.write_number(r, 5, awal['bangkirai']['batang'], mid)
        ws.write_number(r, 6, awal['bangkirai']['vol'], num)
        ws.write_number(r, 7, total_awal, num)

        # Saldo Akhir
        r += 1
        ws.write(r, 1, 'Saldo Akhir', mid)
        ws.write_number(r, 2, akhir['meranti']['vol'], num)
        ws.write_number(r, 3, akhir['rimba']['batang'], mid)
        ws.write_number(r, 4, akhir['rimba']['vol'], num)
        ws.write_number(r, 5, akhir['bangkirai']['batang'], mid)
        ws.write_number(r, 6, akhir['bangkirai']['vol'], num)
        ws.write_number(r, 7, total_akhir, num)

        wb.close()
        output.seek(0)
        data = base64.b64encode(output.read())

        fname = f"Rekap_SIPUUH_{comp or 'Perusahaan'}.xlsx"
        att = self.env['ir.attachment'].create({
            'name': fname,
            'type': 'binary',
            'datas': data,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{att.id}?download=1',
            'target': 'self',
            'name': fname,
        }
    
    # ---- aggregation helpers (reused by XLSX and PDF) ----
    def _collect_buckets(self):
        """Return (company, awal, akhir) buckets; only kode_skshhk empty."""
        self.ensure_one()
        comp = (self.perusahaan_id or '').strip()
        dfrom = fields.Datetime.context_timestamp(self, self.date_from).date()
        dto   = fields.Datetime.context_timestamp(self, self.date_to).date()

        Rec = self.env['sipuuh.data'].sudo()
        rows = Rec.search([
            ('perusahaan', '=', comp),
            '|', ('kode_skshhk', '=', False), ('kode_skshhk', '=', ''),
        ])

        def empty():
            return {
                'meranti':   {'batang': 0, 'vol': 0.0},
                'rimba':     {'batang': 0, 'vol': 0.0},
                'bangkirai': {'batang': 0, 'vol': 0.0},
            }

        awal, akhir = empty(), empty()

        def parse_any_date(s):
            if not s or not isinstance(s, str): return None
            for fmt in ("%Y-%m-%d","%d-%m-%Y","%d/%m/%Y","%Y/%m/%d","%m/%d/%Y","%m-%d-%Y"):
                try: return datetime.strptime(s.strip(), fmt).date()
                except Exception: pass
            return None

        def get_date(rec):
            # use loading date; fallback to LHP date
            return parse_any_date(rec.tanggal_loading) or parse_any_date(rec.tanggal_lhp)

        def key_kelompok(name):
            s = (name or '').lower()
            if 'meranti' in s:   return 'meranti'
            if 'rimba' in s:     return 'rimba'
            if 'bangkirai' in s or 'bankirai' in s: return 'bangkirai'
            return None

        for r in rows:
            dt = get_date(r)
            if not dt:
                continue
            k = key_kelompok(r.kelompok_jenis)
            if not k:
                continue
            vol = float(r.diameter_volume or 0.0)
            if dt < dfrom:
                awal[k]['batang'] += 1
                awal[k]['vol']    += vol
            if dt <= dto:
                akhir[k]['batang'] += 1
                akhir[k]['vol']    += vol

        return comp, awal, akhir

    def _get_rekap_context(self):
        comp, awal, akhir = self._collect_buckets()
        total_awal  = awal['meranti']['vol'] + awal['rimba']['vol'] + awal['bangkirai']['vol']
        total_akhir = akhir['meranti']['vol'] + akhir['rimba']['vol'] + akhir['bangkirai']['vol']

        def _fmt(dt):
            if not dt:
                return ''
            dt_tz = fields.Datetime.context_timestamp(self, dt)
            return dt_tz.strftime('%d-%m-%Y')

        return {
            'company': comp,
            'awal': awal,
            'akhir': akhir,
            'total_awal': total_awal,
            'total_akhir': total_akhir,
            'date_from': self.date_from,
            'date_to': self.date_to,
            'date_from_str': _fmt(self.date_from),
            'date_to_str': _fmt(self.date_to),
        }

    # ---- button action to print PDF ----
    def action_print_rekap_pdf(self):
        self.ensure_one()
        return self.env.ref('gemaalam_sipuh_modifier.action_sipuuh_rekap_pdf').report_action(self)