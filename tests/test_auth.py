import re

from app.models import Pengguna, RumahSakit

from .conftest import csrf, login


def test_halaman_wajib_login(anon):
    r = anon.get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert anon.post("/api/hitung", json={}).status_code == 401
    assert anon.get("/sehat").status_code == 200


def test_login_salah_dan_benar(anon):
    assert "salah" in login(anon, "admin", "keliru").get_data(as_text=True)
    assert login(anon, "admin", "admin").status_code == 302
    assert anon.get("/").status_code == 200


def test_post_tanpa_csrf_ditolak(client, app):
    with app.app_context():
        rs_id = RumahSakit.query.filter_by(kode="RS-001").first().id
    assert client.post(f"/rs/{rs_id}/upload", data={}).status_code == 400


def test_akun_rs_hanya_lihat_rs_sendiri(client, app):
    teks = client.post("/admin/akun/buat", data={"csrf_token": csrf(client), "rs_id": "semua"}).get_data(as_text=True)
    with app.app_context():
        assert Pengguna.query.filter_by(peran="rs").count() == 41
        rs1 = RumahSakit.query.filter_by(kode="RS-001").first().id
        rs2 = RumahSakit.query.filter_by(kode="RS-002").first().id
    pw = re.search(r'RS-001</td><td>[^<]*</td><td class="font-monospace">([^<]+)<', teks).group(1)

    rs_client = app.test_client()
    assert login(rs_client, "RS-001", pw).status_code == 302
    r = rs_client.get("/")
    assert r.status_code == 302 and f"/rs/{rs1}" in r.headers["Location"]
    assert rs_client.get(f"/rs/{rs1}").status_code == 200
    assert rs_client.get(f"/rs/{rs2}").status_code == 403
    assert rs_client.get("/admin/akun").status_code == 403
    assert rs_client.get(f"/kalkulator?rs_id={rs2}").status_code == 200  # diabaikan, tetap RS sendiri
    assert "RS-002" not in rs_client.get(f"/kalkulator?rs_id={rs2}").get_data(as_text=True)


def test_peringatan_password_bawaan(client):
    assert "password bawaan" in client.get("/").get_data(as_text=True)
