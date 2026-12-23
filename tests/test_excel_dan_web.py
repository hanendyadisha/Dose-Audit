import io
from datetime import date

from openpyxl import load_workbook

from app.excel_form import BARIS_DATA
from app.models import Pesawat, RumahSakit, UjiAkurasiTegangan

from .conftest import csrf


def _isi_form(client, rs_id, titik=None, kode_rs=None, jenis="Radiografi Umum Terpasang Tetap"):
    wb = load_workbook(io.BytesIO(client.get(f"/rs/{rs_id}/form.xlsx").data))
    if kode_rs:
        wb["Identitas"]["B3"] = kode_rs
    wb["Identitas"]["B4"] = "Fisikawan Medik"
    wb["Identitas"]["B6"] = date(2025, 11, 10)
    wp = wb["Pesawat"]
    for col, v in enumerate(["RAD-01", jenis, "Siemens", "Multix", "SN1", 2019, "R1", "IZ-1",
                             date(2025, 3, 1), 2.8, "Aktif"], start=1):
        wp.cell(row=BARIS_DATA, column=col, value=v)
    wa = wb["Akurasi_Tegangan"]
    titik = titik or [(50, 51.0, 220), (70, 71.0, 455), (90, 91.5, 770), (110, 111.0, 1160)]
    for i, (kv, kvu, d) in enumerate(titik):
        r = BARIS_DATA + i
        for col, v in enumerate(["RAD-01", date(2025, 11, 10), 100, kv, 10, kvu, d, 50, 2.8, "RaySafe"], start=1):
            wa.cell(row=r, column=col, value=v)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _rs(app, kode="RS-001"):
    with app.app_context():
        return RumahSakit.query.filter_by(kode=kode).first().id


def test_41_rs_terisi(app):
    with app.app_context():
        assert RumahSakit.query.count() == 41


def test_template_berisi_sheet_dan_kode_rs(client, app):
    wb = load_workbook(io.BytesIO(client.get(f"/rs/{_rs(app)}/form.xlsx").data))
    assert wb.sheetnames == ["Petunjuk", "Identitas", "Pesawat", "Akurasi_Tegangan", "Referensi"]
    assert wb["Identitas"]["B3"].value == "RS-001"


def test_alur_upload_dan_kalkulator(client, app):
    rs_id = _rs(app)
    resp = client.post(f"/rs/{rs_id}/upload", data={"csrf_token": csrf(client), "file": (_isi_form(client, rs_id), "form.xlsx")},
                       content_type="multipart/form-data")
    assert resp.status_code == 200 and "berhasil disimpan" in resp.get_data(as_text=True)
    with app.app_context():
        p = Pesawat.query.filter_by(kode="RAD-01").one()
        assert len(p.uji_terakhir.titik) == 4
        pid, uid = p.id, p.uji_terakhir.id
    assert client.get(f"/pesawat/{pid}").status_code == 200
    r = client.get(f"/kalkulator?rs_id={rs_id}&pesawat_id={pid}&kv=70&mas=20&ffd=100&tebal=20&bsf=1.35")
    assert "mGy" in r.get_data(as_text=True)
    j = client.post("/api/hitung", json=dict(uji_id=uid, kv=70, mas=20, ffd=100, tebal=20)).get_json()
    assert j["esak_mgy"] > j["inak_mgy"] > 0

    # unggah ulang tanggal sama -> data uji diganti, bukan dobel
    client.post(f"/rs/{rs_id}/upload", data={"csrf_token": csrf(client), "file": (_isi_form(client, rs_id), "form.xlsx")},
                content_type="multipart/form-data")
    with app.app_context():
        assert UjiAkurasiTegangan.query.count() == 1


def test_form_salah_ditolak_tanpa_menyimpan(client, app):
    rs_id = _rs(app)
    buruk = _isi_form(client, rs_id, titik=[(70, 71, 455), (70, 71, -5)], jenis="Sinar Ajaib")
    teks = client.post(f"/rs/{rs_id}/upload", data={"csrf_token": csrf(client), "file": (buruk, "f.xlsx")},
                       content_type="multipart/form-data").get_data(as_text=True)
    assert "ditolak" in teks and "Jenis Pesawat" in teks and "harus lebih dari 0" in teks
    with app.app_context():
        assert Pesawat.query.count() == 0


def test_kode_rs_berbeda_ditolak(client, app):
    rs_id = _rs(app)
    f = _isi_form(client, rs_id, kode_rs="RS-002")
    teks = client.post(f"/rs/{rs_id}/upload", data={"csrf_token": csrf(client), "file": (f, "f.xlsx")},
                       content_type="multipart/form-data").get_data(as_text=True)
    assert "RS-002" in teks and "ditolak" in teks
