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

    def action_render_rekap_html(self):
        """
        Render table exactly like the screenshot:
        Perusahaan | Nilai | [Meranti(Batang,Vol) | Rimba Campuran(Batang,Vol) | Bangkirai(Batang,Vol)] | Total(Batang,Vol)
        with two data rows: Saldo Awal, Saldo Akhir
        """
        self.ensure_one()

        comp, awal, akhir = self._collect_buckets()

        # totals
        total_awal_batang  = awal['meranti']['batang'] + awal['rimba']['batang'] + awal['bangkirai']['batang']
        total_awal_vol     = awal['meranti']['vol']    + awal['rimba']['vol']    + awal['bangkirai']['vol']
        total_akhir_batang = akhir['meranti']['batang'] + akhir['rimba']['batang'] + akhir['bangkirai']['batang']
        total_akhir_vol    = akhir['meranti']['vol']    + akhir['rimba']['vol']    + akhir['bangkirai']['vol']

        def fmtn(x): return "{:,.3f}".format(float(x or 0.0))

        tbl   = 'style="width:100%; border-collapse:collapse; font-size:12px;"'
        base  = 'style="border:1px solid #000; padding:4px;"'
        th    = 'style="border:1px solid #000; padding:4px; text-align:center; font-weight:bold;"'
        td_c  = 'style="border:1px solid #000; padding:4px; text-align:center;"'
        td_r  = 'style="border:1px solid #000; padding:4px; text-align:right;"'

        html = f"""
        <table {tbl}>
        <thead>
            <tr>
            <th {th} rowspan="3" style="width:24%;">Perusahaan</th>
            <th {th} rowspan="3" style="width:8%;">Nilai</th>
            <th {th} colspan="6" style="width:54%;">Jenis Kayu</th>
            <th {th} colspan="2" style="width:14%;">Total</th>
            </tr>
            <tr>
            <th {th} colspan="2">Kelompok Meranti</th>
            <th {th} colspan="2">Kelompok Rimba Campuran</th>
            <th {th} colspan="2">Kelompok Bangkirai</th>
            <th {th} rowspan="1"></th>
            <th {th} rowspan="1"></th>
            </tr>
            <tr>
            <th {th}>Batang</th>
            <th {th}>Volume (M3)</th>
            <th {th}>Batang</th>
            <th {th}>Volume (M3)</th>
            <th {th}>Batang</th>
            <th {th}>Volume (M3)</th>
            <th {th}>Batang</th>
            <th {th}>Volume (M3)</th>
            </tr>
        </thead>
        <tbody>
            <tr>
            <td {base} rowspan="2" style="vertical-align:middle;">{comp}</td>
            <td {td_c}>Saldo Awal</td>
            <td {td_c}>{awal['meranti']['batang']}</td>
            <td {td_r}>{fmtn(awal['meranti']['vol'])}</td>
            <td {td_c}>{awal['rimba']['batang']}</td>
            <td {td_r}>{fmtn(awal['rimba']['vol'])}</td>
            <td {td_c}>{awal['bangkirai']['batang']}</td>
            <td {td_r}>{fmtn(awal['bangkirai']['vol'])}</td>
            <td {td_c}>{total_awal_batang}</td>
            <td {td_r}>{fmtn(total_awal_vol)}</td>
            </tr>
            <tr>
            <td {td_c}>Saldo Akhir</td>
            <td {td_c}>{akhir['meranti']['batang']}</td>
            <td {td_r}>{fmtn(akhir['meranti']['vol'])}</td>
            <td {td_c}>{akhir['rimba']['batang']}</td>
            <td {td_r}>{fmtn(akhir['rimba']['vol'])}</td>
            <td {td_c}>{akhir['bangkirai']['batang']}</td>
            <td {td_r}>{fmtn(akhir['bangkirai']['vol'])}</td>
            <td {td_c}>{total_akhir_batang}</td>
            <td {td_r}>{fmtn(total_akhir_vol)}</td>
            </tr>
        </tbody>
        </table>
        """

        self.report_table = html
        return True


    def action_export_rekap_xlsx(self):
        """Export with the same columns as the HTML (incl. Nilai and Total Batang+Volume)."""
        self.ensure_one()
        comp, awal, akhir = self._collect_buckets()

        total_awal_batang  = awal['meranti']['batang'] + awal['rimba']['batang'] + awal['bangkirai']['batang']
        total_awal_vol     = awal['meranti']['vol']    + awal['rimba']['vol']    + awal['bangkirai']['vol']
        total_akhir_batang = akhir['meranti']['batang'] + akhir['rimba']['batang'] + akhir['bangkirai']['batang']
        total_akhir_vol    = akhir['meranti']['vol']    + akhir['rimba']['vol']    + akhir['bangkirai']['vol']

        output = io.BytesIO()
        wb = xlsxwriter.Workbook(output, {'in_memory': True})
        ws = wb.add_worksheet('Rekap')

        hdr  = wb.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 1})
        mid  = wb.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1})
        cell = wb.add_format({'border': 1})
        num  = wb.add_format({'align': 'right', 'border': 1, 'num_format': '#,##0.000'})

        # widths: A Perusahaan, B Nilai, C-J data
        ws.set_column('A:A', 28)
        ws.set_column('B:B', 12)
        ws.set_column('C:J', 14)

        # header (3 rows)
        r0 = 0
        ws.merge_range(r0, 0, r0+2, 0, 'Perusahaan', hdr)   # A1:A3
        ws.merge_range(r0, 1, r0+2, 1, 'Nilai', hdr)        # B1:B3
        ws.merge_range(r0, 2, r0,   7, 'Jenis Kayu', hdr)   # C1:H1
        ws.merge_range(r0, 8, r0,   9, 'Total', hdr)        # I1:J1

        ws.merge_range(r0+1, 2, r0+1, 3, 'Kelompok Meranti', hdr)         # C2:D2
        ws.merge_range(r0+1, 4, r0+1, 5, 'Kelompok Rimba Campuran', hdr)  # E2:F2
        ws.merge_range(r0+1, 6, r0+1, 7, 'Kelompok Bangkirai', hdr)       # G2:H2

        ws.write(r0+2, 2, 'Batang', hdr)
        ws.write(r0+2, 3, 'Volume (M3)', hdr)
        ws.write(r0+2, 4, 'Batang', hdr)
        ws.write(r0+2, 5, 'Volume (M3)', hdr)
        ws.write(r0+2, 6, 'Batang', hdr)
        ws.write(r0+2, 7, 'Volume (M3)', hdr)
        ws.write(r0+2, 8, 'Batang', hdr)
        ws.write(r0+2, 9, 'Volume (M3)', hdr)

        # data rows
        r = r0 + 3
        ws.merge_range(r, 0, r+1, 0, comp, mid)  # Perusahaan (2 rows)

        # Saldo Awal
        ws.write(r, 1, 'Saldo Awal', mid)
        ws.write_number(r, 2, awal['meranti']['batang'], mid)
        ws.write_number(r, 3, awal['meranti']['vol'], num)
        ws.write_number(r, 4, awal['rimba']['batang'], mid)
        ws.write_number(r, 5, awal['rimba']['vol'], num)
        ws.write_number(r, 6, awal['bangkirai']['batang'], mid)
        ws.write_number(r, 7, awal['bangkirai']['vol'], num)
        ws.write_number(r, 8, total_awal_batang, mid)
        ws.write_number(r, 9, total_awal_vol, num)

        # Saldo Akhir
        r += 1
        ws.write(r, 1, 'Saldo Akhir', mid)
        ws.write_number(r, 2, akhir['meranti']['batang'], mid)
        ws.write_number(r, 3, akhir['meranti']['vol'], num)
        ws.write_number(r, 4, akhir['rimba']['batang'], mid)
        ws.write_number(r, 5, akhir['rimba']['vol'], num)
        ws.write_number(r, 6, akhir['bangkirai']['batang'], mid)
        ws.write_number(r, 7, akhir['bangkirai']['vol'], num)
        ws.write_number(r, 8, total_akhir_batang, mid)
        ws.write_number(r, 9, total_akhir_vol, num)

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


    def _collect_buckets(self):
        """
        Return (company, awal, akhir) per the rules:
        - Saldo Awal: count ALL rows with date < date_from (ignore kode_skshhk).
        - Saldo Akhir: count ONLY rows with empty kode_skshhk and date <= date_to.
        Grouped by kelompok_jenis into: meranti / rimba / bangkirai.
        """
        self.ensure_one()

        comp = (self.perusahaan_id or '').strip()
        # Work in user's TZ, then take the date component
        dfrom = fields.Datetime.context_timestamp(self, self.date_from).date()
        dto   = fields.Datetime.context_timestamp(self, self.date_to).date()

        Rec = self.env['sipuuh.data'].sudo()
        # IMPORTANT: DO NOT filter kode_skshhk here; we need all rows for Saldo Awal.
        rows = Rec.search([('perusahaan', '=', comp)])

        def empty_bucket():
            return {
                'meranti':   {'batang': 0, 'vol': 0.0},
                'rimba':     {'batang': 0, 'vol': 0.0},
                'bangkirai': {'batang': 0, 'vol': 0.0},
            }

        awal  = empty_bucket()
        akhir = empty_bucket()

        def key_kelompok(name):
            s = (name or '').strip().lower()
            if 'meranti' in s:
                return 'meranti'
            if 'rimba' in s:
                return 'rimba'
            if 'bangkirai' in s or 'bankirai' in s:
                return 'bangkirai'
            return None

        def is_empty_skshhk(val):
            # consider None, "", "   " as empty
            return not val or not str(val).strip()

        for r in rows:
            # Prefer tanggal_loading, else tanggal_lhp (both Char in your model)
            dt = self._date_of_rec(r)
            if not dt:
                continue

            k = key_kelompok(getattr(r, 'kelompok_jenis', None))
            if not k:
                continue

            vol = float(getattr(r, 'diameter_volume', 0.0) or 0.0)

            # ---- Saldo Awal: ALL rows before start date (no skshhk filter)
            if dt < dfrom:
                awal[k]['batang'] += 1
                awal[k]['vol']    += vol

            # ---- Saldo Akhir: ONLY rows without SKSHHK up to end date
            if dt <= dto and is_empty_skshhk(getattr(r, 'kode_skshhk', None)):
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