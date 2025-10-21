from odoo import api, fields, models, _
import io, base64
import xlsxwriter

class Sipuuh(models.Model):
    _name = "sipuuh.data"

    no_urut = fields.Char(
        string='No',
        required=True,
        readonly=True,
        copy=False,
        default='New'
    )
    perusahaan = fields.Char(string='PT')
    id_barcode_lhp = fields.Char(string='ID Barcode LHP')
    nomor_lhp = fields.Char(string='Nomor LHP')
    tanggal_lhp = fields.Char(string='Tanggal LHP')
    petak = fields.Char(string='Petak')
    tahun_rkt = fields.Integer(string='Tahun RKT')
    perusahaan = fields.Char(string='PT')
    kode_kayu = fields.Char(string='Kode Kayu')
    kelas_diameter = fields.Char(string='Kelas Diamter')
    jenis = fields.Char(string='Jenis')
    kelompok_jenis = fields.Char(string='Kelompok Jenis')
    panjang = fields.Float(string='Panjang (m)')
    diameter_pangkal = fields.Float(string='Diameter Pangkal (cm)')
    diameter_ujung = fields.Float(string='Diameter Ujung (cm)')
    diameter_rata_rata = fields.Float(string='Diameter Rata Rata (cm)')
    diameter_volume = fields.Float(string='Volume (m3)')
    gerowong_cm = fields.Float(string='Gerowong (cm)')
    gerowong_persen = fields.Float(string='Gerowong (%)')
    standing_stock = fields.Char(string='Standing Stock')
    kode_skshhk = fields.Char(string='Kode SKSHHK')
    tanggal_loading = fields.Char(string='Tanggal Loading')
    jenis_kayu_fs = fields.Char(string='F/S')

    def action_export_pdf(self):
        """Print PDF for current record(s) or selected rows from list view."""
        recs = self
        if not recs:
            recs = self.browse(self.env.context.get('active_ids', []))
        return self.env.ref('gemaalam_sipuh_modifier.action_sipuuh_pdf').report_action(recs)


    def action_export_xlsx(self):
        # support bulk export when called from list "Action"
        records = self
        if not records:
            ids = self.env.context.get('active_ids', [])
            records = self.browse(ids)

        output = io.BytesIO()
        wb = xlsxwriter.Workbook(output, {'in_memory': True})
        ws = wb.add_worksheet('SIPUUH')

        head = [
            'No', 'PT', 'ID Barcode LHP', 'Nomor LHP', 'Tanggal LHP', 'Petak',
            'Tahun RKT', 'Kode Kayu', 'Kelas Diameter', 'Jenis', 'Kelompok Jenis',
            'Panjang (m)', 'Diameter Pangkal (cm)', 'Diameter Ujung (cm)',
            'Diameter Rata-Rata (cm)', 'Volume (m3)', 'Gerowong (cm)', 'Gerowong (%)',
            'Standing Stock', 'Kode SKSHHK', 'Tanggal Loading', 'F/S'
        ]
        hdr = wb.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        cel = wb.add_format({'border': 1})

        for c, h in enumerate(head):
            ws.write(0, c, h, hdr)

        r = 1
        for rec in records:
            ws.write(r, 0,  rec.no_urut or '', cel)
            ws.write(r, 1,  rec.perusahaan or '', cel)
            ws.write(r, 2,  rec.id_barcode_lhp or '', cel)
            ws.write(r, 3,  rec.nomor_lhp or '', cel)
            ws.write(r, 4,  rec.tanggal_lhp or '', cel)
            ws.write(r, 5,  rec.petak or '', cel)
            ws.write(r, 6,  rec.tahun_rkt or 0, cel)
            ws.write(r, 7,  rec.kode_kayu or '', cel)
            ws.write(r, 8,  rec.kelas_diameter or '', cel)
            ws.write(r, 9,  rec.jenis or '', cel)
            ws.write(r,10,  rec.kelompok_jenis or '', cel)
            ws.write(r,11,  rec.panjang or 0.0, cel)
            ws.write(r,12,  rec.diameter_pangkal or 0.0, cel)
            ws.write(r,13,  rec.diameter_ujung or 0.0, cel)
            ws.write(r,14,  rec.diameter_rata_rata or 0.0, cel)
            ws.write(r,15,  rec.diameter_volume or 0.0, cel)
            ws.write(r,16,  rec.gerowong_cm or 0.0, cel)
            ws.write(r,17,  rec.gerowong_persen or 0.0, cel)
            ws.write(r,18,  rec.standing_stock or '', cel)
            ws.write(r,19,  rec.kode_skshhk or '', cel)
            ws.write(r,20,  rec.tanggal_loading or '', cel)
            ws.write(r,21,  rec.jenis_kayu_fs or '', cel)
            r += 1

        wb.close()
        output.seek(0)
        data = base64.b64encode(output.read())

        filename = 'SIPUUH.xlsx'
        att = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'datas': data,
            'res_model': self._name,
            'res_id': records[:1].id if records else False,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{att.id}?download=1',
            'target': 'self',
            'name': filename,
        }
    @api.model
    def create(self, vals):
        if vals.get('no_urut', 'New') == 'New':
            vals['no_urut'] = self.env['ir.sequence'].next_by_code('simple.digit.sequence') or '/'
        return super(Sipuuh, self).create(vals)