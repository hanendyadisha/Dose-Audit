"""Form Excel khusus: pembuatan template dan pembacaan hasil isian.

Struktur sheet (jangan diubah posisinya, parser membaca berdasarkan kolom):
  Petunjuk          : cara pengisian
  Identitas         : kode RS (B3), pengisi (B4), jabatan (B5), tanggal (B6), kontak (B7)
  Pesawat           : header baris 4, contoh baris 5, data mulai baris 6
  Akurasi_Tegangan  : header baris 4, contoh baris 5, data mulai baris 6
  Referensi         : daftar RS, jenis pesawat, batas lolos uji
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import kalkulasi as k

VERSI_FORM = "DRL-FORM v1.0"

BARIS_HEADER = 4
BARIS_CONTOH = 5
BARIS_DATA = 6
MAKS_PESAWAT = 100
MAKS_TITIK = 300

KOLOM_PESAWAT = [
    # (kunci, judul, lebar, wajib)
    ("kode", "Kode Pesawat*", 16, True),
    ("jenis", "Jenis Pesawat*", 30, True),
    ("merek", "Merek*", 16, True),
    ("model", "Model/Tipe", 16, False),
    ("no_seri_tabung", "No. Seri Tabung", 18, False),
    ("tahun_pembuatan", "Tahun Pembuatan", 11, False),
    ("ruangan", "Ruangan", 16, False),
    ("no_izin", "No. Izin BAPETEN", 20, False),
    ("tgl_uji_kesesuaian", "Tgl Uji Kesesuaian Terakhir", 16, False),
    ("filtrasi_total_mmal", "Filtrasi Total (mmAl)", 12, False),
    ("status", "Status", 12, False),
]

KOLOM_AKURASI = [
    ("kode_pesawat", "Kode Pesawat*", 16, True),
    ("tanggal", "Tanggal Uji*", 13, True),
    ("fdd_cm", "Jarak Fokus-Detektor (cm)*", 13, True),
    ("kv_set", "kV Set*", 9, True),
    ("mas", "mAs*", 9, True),
    ("kv_ukur", "kV Ukur*", 9, True),
    ("dosis_ugy", "Dosis Terukur (µGy)*", 12, True),
    ("waktu_ms", "Waktu Ukur (ms)", 10, False),
    ("hvl_mmal", "HVL (mmAl)", 9, False),
    ("alat_ukur", "Alat Ukur (merek/seri)", 22, False),
]
# kolom hasil (rumus) setelah kolom input
KOLOM_RUMUS_AKURASI = [
    ("Deviasi kV (%)", 11),
    ("Output (µGy/mAs @100 cm)", 14),
    ("Status Akurasi", 12),
]

FONT = "Arial"
F_JUDUL = Font(name=FONT, bold=True, size=13)
F_HEADER = Font(name=FONT, bold=True, color="FFFFFF", size=10)
F_BIASA = Font(name=FONT, size=10)
F_INPUT = Font(name=FONT, size=10, color="0000FF")
F_CONTOH = Font(name=FONT, size=10, italic=True, color="808080")
FILL_HEADER = PatternFill("solid", fgColor="1F4E78")
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
FILL_RUMUS = PatternFill("solid", fgColor="E7E6E6")
FILL_CONTOH = PatternFill("solid", fgColor="F2F2F2")
TIPIS = Side(style="thin", color="BFBFBF")
BORDER = Border(left=TIPIS, right=TIPIS, top=TIPIS, bottom=TIPIS)


# --------------------------------------------------------------------------
# Template
# --------------------------------------------------------------------------
def _header(ws, kolom, baris=BARIS_HEADER, mulai=1):
    for i, (judul, lebar) in enumerate(kolom, start=mulai):
        c = ws.cell(row=baris, column=i, value=judul)
        c.font, c.fill, c.border = F_HEADER, FILL_HEADER, BORDER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = lebar
    ws.row_dimensions[baris].height = 42


def _legenda(ws, teks):
    ws["A2"] = teks
    ws["A2"].font = Font(name=FONT, size=9, italic=True)


def buat_template(daftar_rs, jenis_pesawat, rs_terpilih=None, pesawat_ada=None,
                  batas_kv_persen=k.BATAS_AKURASI_KV_PERSEN) -> io.BytesIO:
    """daftar_rs: list (kode, nama, kota). pesawat_ada: list dict pesawat yang sudah terdaftar."""
    wb = Workbook()

    # ---------------- Petunjuk ----------------
    ws = wb.active
    ws.title = "Petunjuk"
    ws.column_dimensions["A"].width = 110
    baris = [
        ("FORM INPUT AUDIT DOSIS RADIOLOGI (DRL) — " + VERSI_FORM, F_JUDUL),
        ("", F_BIASA),
        ("Langkah pengisian", Font(name=FONT, bold=True)),
        ("1. Sheet 'Identitas': pilih Kode Rumah Sakit dari daftar, isi nama pengisi dan tanggal.", F_BIASA),
        ("2. Sheet 'Pesawat': satu baris untuk satu pesawat sinar-X. Kode Pesawat harus unik di RS Anda (mis. RAD-01, MOB-01).", F_BIASA),
        ("   Pesawat yang sudah terdaftar di platform ikut tercetak; ubah bila ada data yang berubah.", F_BIASA),
        ("3. Sheet 'Akurasi_Tegangan': satu baris untuk satu titik ukur (satu kV). Isi minimal 3 kV berbeda per pesawat,", F_BIASA),
        ("   mis. 50-110 kV dengan mAs tetap, pada rentang kV yang dipakai klinis. Dosis diisi dalam µGy sesuai bacaan alat ukur.", F_BIASA),
        ("4. Kolom abu-abu (Deviasi, Output, Status) terhitung otomatis; jangan diisi manual.", F_BIASA),
        ("5. Simpan sebagai .xlsx lalu unggah melalui halaman rumah sakit pada platform.", F_BIASA),
        ("", F_BIASA),
        ("Keterangan warna", Font(name=FONT, bold=True)),
        ("Sel kuning, teks biru  : sel input yang diisi pengguna.", F_BIASA),
        ("Sel abu-abu            : rumus otomatis.", F_BIASA),
        ("Baris miring abu-abu (CONTOH-...) : contoh format, tidak ikut diimpor.", F_BIASA),
        ("Kolom bertanda *       : wajib diisi.", F_BIASA),
        ("", F_BIASA),
        ("Dasar perhitungan", Font(name=FONT, bold=True)),
        ("Deviasi kV = |kV set - kV ukur| / kV set. Batas lolos uji akurasi tegangan ≤ 10% (Perba BAPETEN No. 2/2018 jo. No. 2/2022).", F_BIASA),
        ("Output (µGy/mAs @100 cm) = Dosis / mAs x (Jarak fokus-detektor / 100)^2.", F_BIASA),
        ("Platform memfit Output = a x kV^b, lalu INAK = Output x mAs x (100 / FSD)^2 dan ESAK = INAK x BSF (BSF default 1,35; IAEA TRS 457).", F_BIASA),
    ]
    for i, (teks, font) in enumerate(baris, start=1):
        ws.cell(row=i, column=1, value=teks).font = font

    # ---------------- Referensi ----------------
    ref = wb.create_sheet("Referensi")
    for col, (judul, lebar) in enumerate([("Kode RS", 12), ("Nama Rumah Sakit", 40), ("Kota", 18),
                                          ("Jenis Pesawat", 32), ("Status", 12),
                                          ("Batas akurasi kV", 16)], start=1):
        c = ref.cell(row=1, column=col, value=judul)
        c.font, c.fill = F_HEADER, FILL_HEADER
        ref.column_dimensions[get_column_letter(col)].width = lebar
    for i, (kode, nama, kota) in enumerate(daftar_rs, start=2):
        ref.cell(row=i, column=1, value=kode).font = F_BIASA
        ref.cell(row=i, column=2, value=nama).font = F_BIASA
        ref.cell(row=i, column=3, value=kota).font = F_BIASA
    for i, j in enumerate(jenis_pesawat, start=2):
        ref.cell(row=i, column=4, value=j).font = F_BIASA
    for i, s in enumerate(["Aktif", "Tidak Aktif"], start=2):
        ref.cell(row=i, column=5, value=s).font = F_BIASA
    c = ref.cell(row=2, column=6, value=batas_kv_persen / 100)
    c.number_format = "0%"
    c.font = F_BIASA
    c.comment = Comment("Nilai lolos uji akurasi tegangan, Perba BAPETEN No. 2/2018 jo. No. 2/2022.", "Platform DRL")
    n_rs = len(daftar_rs) + 1
    n_jenis = len(jenis_pesawat) + 1

    # ---------------- Identitas ----------------
    idn = wb.create_sheet("Identitas", 1)
    idn["A1"] = "IDENTITAS RUMAH SAKIT DAN PENGISI"
    idn["A1"].font = F_JUDUL
    idn.column_dimensions["A"].width = 26
    idn.column_dimensions["B"].width = 26
    idn.column_dimensions["C"].width = 45
    label = ["Kode Rumah Sakit*", "Nama Pengisi*", "Jabatan", "Tanggal Pengisian*", "No. HP / Email"]
    for i, lab in enumerate(label, start=3):
        idn.cell(row=i, column=1, value=lab).font = Font(name=FONT, bold=True, size=10)
        c = idn.cell(row=i, column=2)
        c.fill, c.font, c.border = FILL_INPUT, F_INPUT, BORDER
    idn["B6"].number_format = "DD/MM/YYYY"
    if rs_terpilih:
        idn["B3"] = rs_terpilih
    idn["C3"] = f'=IFERROR(INDEX(Referensi!$B$2:$B${n_rs},MATCH(B3,Referensi!$A$2:$A${n_rs},0)),"")'
    idn["C3"].font = F_BIASA
    idn["C3"].fill = FILL_RUMUS
    dv_rs = DataValidation(type="list", formula1=f"=Referensi!$A$2:$A${n_rs}", allow_blank=False,
                           showErrorMessage=True, errorTitle="Kode RS", error="Pilih kode RS dari daftar.")
    idn.add_data_validation(dv_rs)
    dv_rs.add("B3")
    dv_tgl = DataValidation(type="date", operator="greaterThan", formula1="DATE(2000,1,1)", allow_blank=True,
                            showErrorMessage=True, error="Isi tanggal yang valid.")
    idn.add_data_validation(dv_tgl)
    dv_tgl.add("B6")
    idn["A9"] = "Nama RS di kolom C muncul otomatis setelah Kode RS dipilih."
    idn["A9"].font = Font(name=FONT, size=9, italic=True)

    # ---------------- Pesawat ----------------
    wp = wb.create_sheet("Pesawat", 2)
    wp["A1"] = "DATA PESAWAT SINAR-X"
    wp["A1"].font = F_JUDUL
    _legenda(wp, "Sel kuning = input. Baris 5 adalah contoh dan tidak diimpor. Isi data mulai baris 6.")
    _header(wp, [(j, w) for _, j, w, _ in KOLOM_PESAWAT])
    contoh_p = ["CONTOH-01", "Radiografi Umum Terpasang Tetap", "Siemens", "Multix Fusion", "TB-123456",
                2019, "Radiologi 1", "1234/xx/2023", date(2025, 3, 14), 2.8, "Aktif"]
    for col, v in enumerate(contoh_p, start=1):
        c = wp.cell(row=BARIS_CONTOH, column=col, value=v)
        c.font, c.fill, c.border = F_CONTOH, FILL_CONTOH, BORDER
    wp.cell(row=BARIS_CONTOH, column=9).number_format = "DD/MM/YYYY"
    akhir_p = BARIS_DATA + MAKS_PESAWAT - 1
    for r in range(BARIS_DATA, akhir_p + 1):
        for col in range(1, len(KOLOM_PESAWAT) + 1):
            c = wp.cell(row=r, column=col)
            c.fill, c.font, c.border = FILL_INPUT, F_INPUT, BORDER
        wp.cell(row=r, column=9).number_format = "DD/MM/YYYY"
    for i, p in enumerate(pesawat_ada or [], start=BARIS_DATA):
        for col, (kunci, *_x) in enumerate(KOLOM_PESAWAT, start=1):
            wp.cell(row=i, column=col, value=p.get(kunci))
    dv_jenis = DataValidation(type="list", formula1=f"=Referensi!$D$2:$D${n_jenis}", showErrorMessage=True,
                              error="Pilih jenis pesawat dari daftar.")
    dv_status = DataValidation(type="list", formula1="=Referensi!$E$2:$E$3", allow_blank=True)
    dv_tahun = DataValidation(type="whole", operator="between", formula1="1970", formula2="2100", allow_blank=True,
                              showErrorMessage=True, error="Tahun 1970-2100.")
    dv_filtr = DataValidation(type="decimal", operator="between", formula1="0", formula2="20", allow_blank=True,
                              showErrorMessage=True, error="Filtrasi 0-20 mmAl.")
    for dv, kol in [(dv_jenis, "B"), (dv_status, "K"), (dv_tahun, "F"), (dv_filtr, "J")]:
        wp.add_data_validation(dv)
        dv.add(f"{kol}{BARIS_DATA}:{kol}{akhir_p}")
    wp.freeze_panes = f"B{BARIS_DATA}"

    # ---------------- Akurasi_Tegangan ----------------
    wa = wb.create_sheet("Akurasi_Tegangan", 3)
    wa["A1"] = "UJI AKURASI TEGANGAN DAN OUTPUT RADIASI"
    wa["A1"].font = F_JUDUL
    _legenda(wa, "Satu baris = satu titik ukur. mAs tetap, kV bervariasi (min. 3 titik per pesawat). "
                 "Kolom abu-abu dihitung otomatis.")
    _header(wa, [(j, w) for _, j, w, _ in KOLOM_AKURASI] + KOLOM_RUMUS_AKURASI)
    n_in = len(KOLOM_AKURASI)
    kol_dev = get_column_letter(n_in + 1)   # K
    kol_out = get_column_letter(n_in + 2)   # L
    kol_sta = get_column_letter(n_in + 3)   # M

    def isi_rumus(r):
        wa[f"{kol_dev}{r}"] = f'=IF(OR(D{r}="",F{r}=""),"",ABS(D{r}-F{r})/D{r})'
        wa[f"{kol_out}{r}"] = f'=IF(OR(C{r}="",E{r}="",G{r}=""),"",G{r}/E{r}*(C{r}/100)^2)'
        wa[f"{kol_sta}{r}"] = (f'=IF({kol_dev}{r}="","",IF({kol_dev}{r}<=Referensi!$F$2,"Lolos","Tidak lolos"))')
        wa[f"{kol_dev}{r}"].number_format = "0.0%"
        wa[f"{kol_out}{r}"].number_format = "0.00"

    contoh_a = ["CONTOH-01", date(2025, 3, 14), 100, 70, 10, 71.2, 455.0, 50, 2.7, "RaySafe X2 / SN 12345"]
    for col, v in enumerate(contoh_a, start=1):
        c = wa.cell(row=BARIS_CONTOH, column=col, value=v)
        c.font, c.fill, c.border = F_CONTOH, FILL_CONTOH, BORDER
    wa.cell(row=BARIS_CONTOH, column=2).number_format = "DD/MM/YYYY"
    isi_rumus(BARIS_CONTOH)
    for col in range(n_in + 1, n_in + 4):
        c = wa.cell(row=BARIS_CONTOH, column=col)
        c.font, c.fill, c.border = F_CONTOH, FILL_CONTOH, BORDER

    akhir_a = BARIS_DATA + MAKS_TITIK - 1
    for r in range(BARIS_DATA, akhir_a + 1):
        for col in range(1, n_in + 1):
            c = wa.cell(row=r, column=col)
            c.fill, c.font, c.border = FILL_INPUT, F_INPUT, BORDER
        wa.cell(row=r, column=2).number_format = "DD/MM/YYYY"
        isi_rumus(r)
        for col in range(n_in + 1, n_in + 4):
            c = wa.cell(row=r, column=col)
            c.fill, c.font, c.border = FILL_RUMUS, F_BIASA, BORDER

    dv_kode = DataValidation(type="list", formula1=f"=Pesawat!$A${BARIS_DATA}:$A${akhir_p}", showErrorMessage=True,
                             error="Kode pesawat harus terdaftar di sheet Pesawat.")
    dv_tgl2 = DataValidation(type="date", operator="greaterThan", formula1="DATE(2000,1,1)",
                             showErrorMessage=True, error="Isi tanggal yang valid.")
    dv_pos = DataValidation(type="decimal", operator="greaterThan", formula1="0", showErrorMessage=True,
                            error="Nilai harus lebih dari 0.")
    dv_kv = DataValidation(type="decimal", operator="between", formula1="20", formula2="150", showErrorMessage=True,
                           error="kV di luar rentang wajar (20-150 kV).")
    for dv in (dv_kode, dv_tgl2, dv_pos, dv_kv):
        wa.add_data_validation(dv)
    dv_kode.add(f"A{BARIS_DATA}:A{akhir_a}")
    dv_tgl2.add(f"B{BARIS_DATA}:B{akhir_a}")
    dv_kv.add(f"D{BARIS_DATA}:D{akhir_a}")
    dv_kv.add(f"F{BARIS_DATA}:F{akhir_a}")
    for kol in ("C", "E", "G"):
        dv_pos.add(f"{kol}{BARIS_DATA}:{kol}{akhir_a}")
    wa.freeze_panes = f"B{BARIS_DATA}"
    wa[f"{kol_out}4"].comment = Comment("Dinormalisasi ke 100 cm dengan hukum kuadrat terbalik.", "Platform DRL")

    # metadata versi (dibaca parser)
    ref["H1"] = "versi_form"
    ref["H2"] = VERSI_FORM

    wb.active = 1  # buka di sheet Identitas
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------
@dataclass
class HasilBaca:
    rs_kode: str | None = None
    pengisi: str | None = None
    jabatan: str | None = None
    tanggal_isi: date | None = None
    pesawat: list = field(default_factory=list)
    titik: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def valid(self):
        return not self.errors


def _teks(v):
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _angka(v):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    return float(s)  # ValueError ditangani pemanggil


def _tanggal(v):
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(s)


def _baris_kosong(vals):
    return all(v is None or (isinstance(v, str) and not v.strip()) for v in vals)


def baca_form(fileobj, kode_rs_valid, jenis_valid, batas_kv_persen=k.BATAS_AKURASI_KV_PERSEN) -> HasilBaca:
    h = HasilBaca()
    try:
        wb = load_workbook(fileobj, data_only=False)
    except Exception:
        h.errors.append("File tidak dapat dibaca. Pastikan formatnya .xlsx dari template platform.")
        return h
    for nama in ("Identitas", "Pesawat", "Akurasi_Tegangan"):
        if nama not in wb.sheetnames:
            h.errors.append(f"Sheet '{nama}' tidak ditemukan. Gunakan template terbaru dari platform.")
    if h.errors:
        return h

    # Identitas
    idn = wb["Identitas"]
    h.rs_kode = _teks(idn["B3"].value)
    h.pengisi = _teks(idn["B4"].value)
    h.jabatan = _teks(idn["B5"].value)
    try:
        h.tanggal_isi = _tanggal(idn["B6"].value)
    except ValueError:
        h.errors.append("Identitas!B6: format tanggal pengisian tidak dikenali.")
    if not h.rs_kode:
        h.errors.append("Identitas!B3: Kode Rumah Sakit belum diisi.")
    elif h.rs_kode not in kode_rs_valid:
        h.errors.append(f"Identitas!B3: Kode RS '{h.rs_kode}' tidak terdaftar.")
    if not h.pengisi:
        h.errors.append("Identitas!B4: Nama pengisi belum diisi.")

    # Pesawat
    wp = wb["Pesawat"]
    kode_terlihat = set()
    for r in range(BARIS_DATA, wp.max_row + 1):
        vals = [wp.cell(row=r, column=c).value for c in range(1, len(KOLOM_PESAWAT) + 1)]
        if _baris_kosong(vals):
            continue
        rec = dict(zip([kc[0] for kc in KOLOM_PESAWAT], vals))
        lok = f"Pesawat baris {r}"
        kode = _teks(rec["kode"])
        if kode and kode.upper().startswith("CONTOH"):
            continue
        if not kode:
            h.errors.append(f"{lok}: Kode Pesawat wajib diisi.")
            continue
        if kode in kode_terlihat:
            h.errors.append(f"{lok}: Kode Pesawat '{kode}' ganda.")
            continue
        kode_terlihat.add(kode)
        p = {"kode": kode}
        jenis = _teks(rec["jenis"])
        if jenis not in jenis_valid:
            h.errors.append(f"{lok}: Jenis Pesawat '{jenis or ''}' tidak sesuai daftar.")
        p["jenis"] = jenis
        p["merek"] = _teks(rec["merek"])
        if not p["merek"]:
            h.errors.append(f"{lok}: Merek wajib diisi.")
        for kunci in ("model", "no_seri_tabung", "ruangan", "no_izin"):
            p[kunci] = _teks(rec[kunci])
        status = _teks(rec["status"]) or "Aktif"
        if status not in ("Aktif", "Tidak Aktif"):
            h.errors.append(f"{lok}: Status harus 'Aktif' atau 'Tidak Aktif'.")
        p["status"] = status
        try:
            t = _angka(rec["tahun_pembuatan"])
            p["tahun_pembuatan"] = int(t) if t is not None else None
        except ValueError:
            h.errors.append(f"{lok}: Tahun pembuatan harus angka.")
        try:
            p["filtrasi_total_mmal"] = _angka(rec["filtrasi_total_mmal"])
        except ValueError:
            h.errors.append(f"{lok}: Filtrasi total harus angka.")
        try:
            p["tgl_uji_kesesuaian"] = _tanggal(rec["tgl_uji_kesesuaian"])
        except ValueError:
            h.errors.append(f"{lok}: Tanggal uji kesesuaian tidak dikenali.")
        h.pesawat.append(p)

    # Akurasi tegangan
    wa = wb["Akurasi_Tegangan"]
    kunci_a = [kc[0] for kc in KOLOM_AKURASI]
    for r in range(BARIS_DATA, wa.max_row + 1):
        vals = [wa.cell(row=r, column=c).value for c in range(1, len(KOLOM_AKURASI) + 1)]
        if _baris_kosong(vals):
            continue
        rec = dict(zip(kunci_a, vals))
        lok = f"Akurasi_Tegangan baris {r}"
        kode = _teks(rec["kode_pesawat"])
        if kode and kode.upper().startswith("CONTOH"):
            continue
        if not kode:
            h.errors.append(f"{lok}: Kode Pesawat wajib diisi.")
            continue
        t = {"kode_pesawat": kode, "baris": r, "alat_ukur": _teks(rec["alat_ukur"])}
        try:
            t["tanggal"] = _tanggal(rec["tanggal"])
            if t["tanggal"] is None:
                h.errors.append(f"{lok}: Tanggal uji wajib diisi.")
        except ValueError:
            h.errors.append(f"{lok}: Tanggal uji tidak dikenali.")
        ok = True
        for kunci, label, wajib in [("fdd_cm", "Jarak fokus-detektor", True), ("kv_set", "kV set", True),
                                    ("mas", "mAs", True), ("kv_ukur", "kV ukur", True),
                                    ("dosis_ugy", "Dosis", True), ("waktu_ms", "Waktu", False),
                                    ("hvl_mmal", "HVL", False)]:
            try:
                v = _angka(rec[kunci])
            except ValueError:
                h.errors.append(f"{lok}: {label} harus angka.")
                ok = False
                continue
            if v is None and wajib:
                h.errors.append(f"{lok}: {label} wajib diisi.")
                ok = False
            elif v is not None and v <= 0:
                h.errors.append(f"{lok}: {label} harus lebih dari 0.")
                ok = False
            t[kunci] = v
        if ok:
            if not (20 <= t["kv_set"] <= 150):
                h.warnings.append(f"{lok}: kV set {t['kv_set']} di luar rentang umum 20-150 kV.")
            if not (30 <= t["fdd_cm"] <= 250):
                h.warnings.append(f"{lok}: jarak fokus-detektor {t['fdd_cm']} cm tidak lazim, periksa satuan (cm).")
            dev = k.deviasi_kv_persen(t["kv_set"], t["kv_ukur"])
            if dev > batas_kv_persen:
                h.warnings.append(f"{lok}: deviasi kV {dev:.1f}% melebihi batas {batas_kv_persen:.0f}% (tidak lolos).")
            h.titik.append(t)

    # konsistensi per uji
    grup = {}
    for t in h.titik:
        grup.setdefault((t["kode_pesawat"], t.get("tanggal")), []).append(t)
    for (kode, tgl), daftar in grup.items():
        kv_unik = {round(t["kv_set"], 1) for t in daftar}
        if len(kv_unik) < 2:
            h.errors.append(f"Uji {kode} tanggal {tgl}: minimal 2 kV berbeda untuk fit output (disarankan ≥ 3).")
        elif len(kv_unik) < 3:
            h.warnings.append(f"Uji {kode} tanggal {tgl}: hanya {len(kv_unik)} kV berbeda; disarankan ≥ 3.")

    if not h.pesawat and not h.titik:
        h.errors.append("Form tidak berisi data pesawat maupun data akurasi tegangan.")
    return h
