from __future__ import annotations

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

from . import kalkulasi as k

db = SQLAlchemy()


def _sekarang():
    return datetime.now(timezone.utc).replace(tzinfo=None)  # disimpan sebagai UTC naif

JENIS_PESAWAT = [
    "Radiografi Umum Terpasang Tetap",
    "Radiografi Umum Mobile",
    "Radiografi Umum Portabel",
    "Fluoroskopi",
    "Mamografi",
    "Gigi Intraoral",
    "Gigi Panoramik",
    "Gigi Cephalometrik",
    "CT-Scan",
]
STATUS_PESAWAT = ["Aktif", "Tidak Aktif"]


class RumahSakit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(20), unique=True, nullable=False)
    nama = db.Column(db.String(200), nullable=False)
    kota = db.Column(db.String(100))
    tipe = db.Column(db.String(20))
    pesawat = db.relationship("Pesawat", back_populates="rs", order_by="Pesawat.kode",
                              cascade="all, delete-orphan")


class Pesawat(db.Model):
    __table_args__ = (db.UniqueConstraint("rs_id", "kode", name="uq_pesawat_rs_kode"),)

    id = db.Column(db.Integer, primary_key=True)
    rs_id = db.Column(db.Integer, db.ForeignKey("rumah_sakit.id"), nullable=False)
    kode = db.Column(db.String(50), nullable=False)
    jenis = db.Column(db.String(60), nullable=False)
    merek = db.Column(db.String(100), nullable=False)
    model = db.Column(db.String(100))
    no_seri_tabung = db.Column(db.String(100))
    tahun_pembuatan = db.Column(db.Integer)
    ruangan = db.Column(db.String(100))
    no_izin = db.Column(db.String(100))
    tgl_uji_kesesuaian = db.Column(db.Date)
    filtrasi_total_mmal = db.Column(db.Float)
    status = db.Column(db.String(20), default="Aktif")
    diperbarui = db.Column(db.DateTime, default=_sekarang, onupdate=_sekarang)

    rs = db.relationship("RumahSakit", back_populates="pesawat")
    uji = db.relationship("UjiAkurasiTegangan", back_populates="pesawat",
                          order_by="desc(UjiAkurasiTegangan.tanggal)", cascade="all, delete-orphan")

    @property
    def uji_terakhir(self):
        return self.uji[0] if self.uji else None


class UjiAkurasiTegangan(db.Model):
    __table_args__ = (db.UniqueConstraint("pesawat_id", "tanggal", name="uq_uji_pesawat_tanggal"),)

    id = db.Column(db.Integer, primary_key=True)
    pesawat_id = db.Column(db.Integer, db.ForeignKey("pesawat.id"), nullable=False)
    tanggal = db.Column(db.Date, nullable=False)
    alat_ukur = db.Column(db.String(150))
    dibuat = db.Column(db.DateTime, default=_sekarang)
    upload_id = db.Column(db.Integer, db.ForeignKey("riwayat_upload.id"))

    pesawat = db.relationship("Pesawat", back_populates="uji")
    titik = db.relationship("TitikUkur", back_populates="uji", order_by="TitikUkur.kv_set",
                            cascade="all, delete-orphan")

    def titik_dict(self):
        return [dict(kv_set=t.kv_set, kv_ukur=t.kv_ukur, mas=t.mas, dosis_ugy=t.dosis_ugy,
                     fdd_cm=t.fdd_cm) for t in self.titik]

    @property
    def deviasi_maks(self):
        return max((t.deviasi for t in self.titik), default=None)

    def lolos(self, batas=k.BATAS_AKURASI_KV_PERSEN):
        d = self.deviasi_maks
        return d is not None and d <= batas

    def model(self, mode=k.MODE_TERKOREKSI):
        return k.bangun_model(self.titik_dict(), mode)


class TitikUkur(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    uji_id = db.Column(db.Integer, db.ForeignKey("uji_akurasi_tegangan.id"), nullable=False)
    kv_set = db.Column(db.Float, nullable=False)
    mas = db.Column(db.Float, nullable=False)
    kv_ukur = db.Column(db.Float, nullable=False)
    dosis_ugy = db.Column(db.Float, nullable=False)
    fdd_cm = db.Column(db.Float, nullable=False, default=100.0)
    waktu_ms = db.Column(db.Float)
    hvl_mmal = db.Column(db.Float)

    uji = db.relationship("UjiAkurasiTegangan", back_populates="titik")

    @property
    def deviasi(self):
        return k.deviasi_kv_persen(self.kv_set, self.kv_ukur)

    @property
    def output_100(self):
        return k.output_per_mas_100cm(self.dosis_ugy, self.mas, self.fdd_cm)


class RiwayatUpload(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rs_id = db.Column(db.Integer, db.ForeignKey("rumah_sakit.id"))
    nama_file = db.Column(db.String(255))
    pengisi = db.Column(db.String(150))
    waktu = db.Column(db.DateTime, default=_sekarang)
    status = db.Column(db.String(20))  # BERHASIL / DITOLAK
    ringkasan = db.Column(db.Text)

    rs = db.relationship("RumahSakit")


class Pengguna(db.Model):
    """Akun login. peran 'admin' melihat semua RS; peran 'rs' hanya RS miliknya."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    peran = db.Column(db.String(10), nullable=False, default="rs")
    rs_id = db.Column(db.Integer, db.ForeignKey("rumah_sakit.id"))
    aktif = db.Column(db.Boolean, default=True, nullable=False)
    login_terakhir = db.Column(db.DateTime)

    rs = db.relationship("RumahSakit")

    @property
    def is_admin(self):
        return self.peran == "admin"

    def boleh_akses_rs(self, rs_id):
        return self.is_admin or (self.rs_id is not None and self.rs_id == rs_id)
