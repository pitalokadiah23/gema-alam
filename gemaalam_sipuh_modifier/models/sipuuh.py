from odoo import api, fields, models, _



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
    kelas_diameter = fields.Selection([('40-49','40-49'),('50-59','50-59'),('60up','60 Up')],string='Kelas Diamter')
    jenis = fields.Char(string='Jenis')
    kelompok_jenis = fields.Char(string='Kelompok Jenis')
    panjang = fields.Float(string='Panjang (m)')
    diameter_pangkal = fields.Float(string='Diamter Pangkal (cm)')
    diameter_ujung = fields.Float(string='Diamter Ujung (cm)')
    diameter_rata_rata = fields.Float(string='Diamter Rata Rata (cm)')
    diameter_volume = fields.Float(string='Volume (m3)')
    gerowong_cm = fields.Float(string='Gerowong (cm)')
    gerowong_persen = fields.Float(string='Gerowong (%)')
    standing_stock = fields.Selection([('iya','Iya'),('bukan','Bukan')],string='Standing Stock')
    kode_skshhk = fields.Char(string='Kode SKSHHK')
    tanggal_loading = fields.Char(string='Tanggal Loading')
    jenis_kayu_fs = fields.Selection([('floater','Floater'),('sinker','Sinker')],string='F/S')


    @api.model
    def create(self, vals):
        if vals.get('no_urut', 'New') == 'New':
            vals['no_urut'] = self.env['ir.sequence'].next_by_code('simple.digit.sequence') or '/'
        return super(Sipuuh, self).create(vals)