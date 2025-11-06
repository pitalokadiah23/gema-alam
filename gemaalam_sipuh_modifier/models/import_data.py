# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError
import base64, io

try:
    # openpyxl is used to READ .xlsx files
    from openpyxl import load_workbook
except ImportError:
    load_workbook = None


class SipuuhImportWizard(models.TransientModel):
    _name = 'sipuuh.import.wizard'
    _description = 'Import Sipuuh Data from XLSX'

    data_file = fields.Binary(string='XLSX File', required=True)
    filename = fields.Char(string='Filename')

    def _to_float(self, v):
        if v is None or v == '':
            return 0.0
        try:
            return float(v)
        except Exception:
            # openpyxl may return cells with string like "12,34"
            s = str(v).replace(',', '.').strip()
            return float(s) if s else 0.0

    def _to_int(self, v):
        if v is None or v == '':
            return 0
        try:
            return int(float(v))
        except Exception:
            s = str(v).strip()
            return int(float(s)) if s else 0

    def action_import(self):
        self.ensure_one()

        if not load_workbook:
            raise UserError(_("Missing python dependency: openpyxl. Please install it on the server (e.g. `pip install openpyxl`)."))

        if not self.data_file:
            raise UserError(_("Please upload a .xlsx file."))

        content = base64.b64decode(self.data_file)
        try:
            wb = load_workbook(io.BytesIO(content), data_only=True)
        except Exception as e:
            raise UserError(_("Failed to read the XLSX file: %s") % (e,))

        ws = wb.active  # use first sheet

        # ---- Map column headers to sipuuh.data fields
        # Adjust header names below to match EXACT header text in your XLSX.
        header_to_field = {
            'No': 'no_urut',
            'PT': 'perusahaan',
            'ID Barcode LHP': 'id_barcode_lhp',
            'Nomor LHP': 'nomor_lhp',
            'Tanggal LHP': 'tanggal_lhp',
            'Petak': 'petak',
            'Tahun RKT': 'tahun_rkt',
            'Kode Kayu': 'kode_kayu',
            'Kelas Diamter': 'kelas_diameter',
            'Jenis': 'jenis',
            'Kelompok Jenis': 'kelompok_jenis',
            'Panjang (m)': 'panjang',
            'Diameter Pangkal (cm)': 'diameter_pangkal',
            'Diameter Ujung (cm)': 'diameter_ujung',
            'Diameter Rata Rata (cm)': 'diameter_rata_rata',
            'Volume (m3)': 'diameter_volume',
            'Gerowong (cm)': 'gerowong_cm',
            'Gerowong (%)': 'gerowong_persen',
            'Standing Stock': 'standing_stock',
            'Kode SKSHHK': 'kode_skshhk',
            'Tanggal Loading': 'tanggal_loading',
            'F/S': 'jenis_kayu_fs',
        }

        # ---- Read header row
        headers = {}
        first_row = None
        for i, row in enumerate(ws.iter_rows(min_row=1, max_row=1, values_only=True), start=1):
            first_row = row
            break

        if not first_row:
            raise UserError(_("The sheet is empty."))

        for idx, h in enumerate(first_row, start=1):
            if h is None:
                continue
            h_clean = str(h).strip()
            if h_clean in header_to_field:
                headers[idx] = header_to_field[h_clean]

        if not headers:
            raise UserError(_("No recognized headers were found in the first row. Please ensure your header names match the expected ones."))

        created = 0
        skipped = 0
        Model = self.env['sipuuh.data']

        # ---- Iterate data rows
        for r_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            # skip completely empty rows
            if not any(row):
                continue

            vals = {}
            for c_idx, cell_val in enumerate(row, start=1):
                field_name = headers.get(c_idx)
                if not field_name:
                    continue

                # Cast types for numeric fields
                if field_name in [
                    'panjang', 'diameter_pangkal', 'diameter_ujung', 'diameter_rata_rata',
                    'diameter_volume', 'gerowong_cm', 'gerowong_persen'
                ]:
                    vals[field_name] = self._to_float(cell_val)
                elif field_name in ['tahun_rkt']:
                    vals[field_name] = self._to_int(cell_val)
                else:
                    # keep as text; convert dates to string if needed
                    if cell_val is None:
                        vals[field_name] = False
                    else:
                        vals[field_name] = str(cell_val).strip()

            # Basic required handling for 'no_urut' (your model sets default='New' so it's optional)
            try:
                Model.create(vals)
                created += 1
            except Exception as e:
                skipped += 1
                # You can collect per-row errors if desired; for now we just continue.

        msg = _("Import complete. Created: %d, Skipped: %d") % (created, skipped)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Sipuuh Import'),
                'message': msg,
                'sticky': False,
                # Close the wizard after the notification
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
