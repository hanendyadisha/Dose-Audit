from __future__ import annotations

import json

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request,
                   send_file, url_for)
from sqlalchemy import func

from . import kalkulasi as k
from .auth import cek_akses_rs
from .excel_form import baca_form, buat_template
from .layanan import impor_hasil, pesawat_ke_dict
from .models import (JENIS_PESAWAT, Pesawat, RiwayatUpload, RumahSakit, TitikUkur, UjiAkurasiTegangan,
                     db)

bp = Blueprint("main", __name__)


def _batas():
    return current_app.config["BATAS_AKURASI_KV"]


def _daftar_rs():
    return [(r.kode, r.nama, r.kota or "") for r in RumahSakit.query.order_by(RumahSakit.kode)]


# ---------------------------------------------------------------- beranda
@bp.route("/sehat")
def sehat():
    """Health check untuk layanan hosting."""
    return {"status": "ok"}


@bp.route("/")
def index():
    if not g.user.is_admin:
        return redirect(url_for("main.rs_detail", rs_id=g.user.rs_id))
    q = RumahSakit.query.order_by(RumahSakit.kode).all()
    jml_pesawat = dict(db.session.query(Pesawat.rs_id, func.count(Pesawat.id)).group_by(Pesawat.rs_id).all())
    statistik = dict(
        rs=len(q),
        pesawat=Pesawat.query.count(),
        uji=UjiAkurasiTegangan.query.count(),
        rs_terisi=len(jml_pesawat),
    )
    return render_template("index.html", daftar=q, jml_pesawat=jml_pesawat, statistik=statistik)


# ---------------------------------------------------------------- rumah sakit
@bp.route("/rs/<int:rs_id>")
def rs_detail(rs_id):
    cek_akses_rs(rs_id)
    rs = db.get_or_404(RumahSakit, rs_id)
    riwayat = RiwayatUpload.query.filter_by(rs_id=rs.id).order_by(RiwayatUpload.waktu.desc()).limit(10).all()
    return render_template("rs_detail.html", rs=rs, riwayat=riwayat, batas=_batas())


@bp.route("/rs/<int:rs_id>/form.xlsx")
def unduh_form_rs(rs_id):
    cek_akses_rs(rs_id)
    rs = db.get_or_404(RumahSakit, rs_id)
    buf = buat_template(_daftar_rs(), JENIS_PESAWAT, rs_terpilih=rs.kode,
                        pesawat_ada=[pesawat_ke_dict(p) for p in rs.pesawat], batas_kv_persen=_batas())
    return send_file(buf, as_attachment=True, download_name=f"Form_DRL_{rs.kode}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@bp.route("/form/template.xlsx")
def unduh_template():
    buf = buat_template(_daftar_rs(), JENIS_PESAWAT, batas_kv_persen=_batas())
    return send_file(buf, as_attachment=True, download_name="Form_DRL_Kosong.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@bp.route("/rs/<int:rs_id>/upload", methods=["POST"])
def upload_rs(rs_id):
    cek_akses_rs(rs_id)
    rs = db.get_or_404(RumahSakit, rs_id)
    f = request.files.get("file")
    if not f or not f.filename:
        flash("Pilih file Excel terlebih dahulu.", "warning")
        return redirect(url_for("main.rs_detail", rs_id=rs.id))
    if not f.filename.lower().endswith(".xlsx"):
        flash("Format file harus .xlsx.", "danger")
        return redirect(url_for("main.rs_detail", rs_id=rs.id))
    kode_valid = {r.kode for r in RumahSakit.query}
    hasil = baca_form(f.stream, kode_valid, JENIS_PESAWAT, _batas())
    ringkasan = impor_hasil(hasil, f.filename, rs_wajib=rs)
    return render_template("upload_hasil.html", rs=rs, r=ringkasan, hasil=hasil)


@bp.route("/rs/<int:rs_id>/riwayat")
def riwayat(rs_id):
    cek_akses_rs(rs_id)
    rs = db.get_or_404(RumahSakit, rs_id)
    data = RiwayatUpload.query.filter_by(rs_id=rs.id).order_by(RiwayatUpload.waktu.desc()).all()
    for d in data:
        d.detail = json.loads(d.ringkasan) if d.ringkasan else {}
    return render_template("riwayat.html", rs=rs, data=data)


# ---------------------------------------------------------------- pesawat
@bp.route("/pesawat/<int:pesawat_id>")
def pesawat_detail(pesawat_id):
    p = db.get_or_404(Pesawat, pesawat_id)
    cek_akses_rs(p.rs_id)
    uji_id = request.args.get("uji", type=int)
    uji = next((u for u in p.uji if u.id == uji_id), p.uji_terakhir)
    grafik, model, galat = None, None, None
    if uji:
        try:
            model = uji.model(k.MODE_TERKOREKSI)
            model_nom = uji.model(k.MODE_NOMINAL)
            kv_min, kv_max = model.fit_output.x_min, model.fit_output.x_max
            langkah = [kv_min + (kv_max - kv_min) * i / 40 for i in range(41)]
            grafik = dict(
                kv=[dict(x=t.kv_set, y=t.kv_ukur) for t in uji.titik],
                garis_ideal=[dict(x=x, y=x) for x in (min(t.kv_set for t in uji.titik), max(t.kv_set for t in uji.titik))],
                output=[dict(x=t.kv_ukur, y=round(t.output_100, 3)) for t in uji.titik],
                kurva=[dict(x=round(x, 2), y=round(model.fit_output(x), 3)) for x in langkah],
            )
            model = dict(terkoreksi=model, nominal=model_nom)
        except k.KalkulasiError as e:
            galat = str(e)
    return render_template("pesawat_detail.html", p=p, uji=uji, model=model, grafik=grafik, galat=galat,
                           batas=_batas())


@bp.route("/uji/<int:uji_id>/hapus", methods=["POST"])
def hapus_uji(uji_id):
    uji = db.get_or_404(UjiAkurasiTegangan, uji_id)
    cek_akses_rs(uji.pesawat.rs_id)
    pid = uji.pesawat_id
    db.session.delete(uji)
    db.session.commit()
    flash("Data uji dihapus.", "info")
    return redirect(url_for("main.pesawat_detail", pesawat_id=pid))


# ---------------------------------------------------------------- kalkulator
def _float(nama, default=None):
    v = request.values.get(nama, "")
    if v in ("", None):
        return default
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return default


@bp.route("/kalkulator")
def kalkulator():
    if g.user.is_admin:
        daftar_rs = RumahSakit.query.order_by(RumahSakit.kode).all()
        rs_id = request.args.get("rs_id", type=int)
    else:
        daftar_rs = [g.user.rs]
        rs_id = g.user.rs_id
    pesawat_id = request.args.get("pesawat_id", type=int)
    if pesawat_id and not rs_id:
        p = db.session.get(Pesawat, pesawat_id)
        rs_id = p.rs_id if p else None
    rs = db.session.get(RumahSakit, rs_id) if rs_id else None
    pesawat = db.session.get(Pesawat, pesawat_id) if pesawat_id else None
    if pesawat and (not rs or pesawat.rs_id != rs.id):
        pesawat = None
    uji_id = request.args.get("uji_id", type=int)
    uji = None
    if pesawat:
        uji = next((u for u in pesawat.uji if u.id == uji_id), pesawat.uji_terakhir)

    inp = dict(kv=_float("kv"), mas=_float("mas"), ffd=_float("ffd", 100.0), tebal=_float("tebal", 20.0),
               bsf=_float("bsf", current_app.config["BSF_DEFAULT"]),
               mode=request.args.get("mode", k.MODE_TERKOREKSI))
    hasil, galat = None, None
    if uji and inp["kv"] and inp["mas"]:
        try:
            model = uji.model(inp["mode"])
            hasil = k.hitung_dosis(model, inp["kv"], inp["mas"], inp["ffd"], inp["tebal"], inp["bsf"])
        except k.KalkulasiError as e:
            galat = str(e)
    return render_template("kalkulator.html", daftar_rs=daftar_rs, rs=rs, pesawat=pesawat, uji=uji,
                           inp=inp, hasil=hasil, galat=galat, batas=_batas())


@bp.route("/api/hitung", methods=["POST"])
def api_hitung():
    """JSON: {uji_id, kv, mas, ffd, tebal, bsf?, mode?} -> hasil INAK/ESAK."""
    d = request.get_json(silent=True) or {}
    uji = db.session.get(UjiAkurasiTegangan, d.get("uji_id") or 0)
    if uji is None or not g.user.boleh_akses_rs(uji.pesawat.rs_id):
        return jsonify(error="uji_id tidak ditemukan"), 404
    try:
        model = uji.model(d.get("mode", k.MODE_TERKOREKSI))
        h = k.hitung_dosis(model, float(d["kv"]), float(d["mas"]), float(d.get("ffd", 100)),
                           float(d.get("tebal", 20)), float(d.get("bsf", current_app.config["BSF_DEFAULT"])))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify(error=str(e)), 400
    return jsonify(h.dict() | {"fit_output": model.fit_output.dict(),
                               "fit_kv": model.fit_kv.dict() if model.fit_kv else None})


@bp.route("/api/rs/<int:rs_id>/pesawat")
def api_pesawat(rs_id):
    cek_akses_rs(rs_id)
    rs = db.get_or_404(RumahSakit, rs_id)
    return jsonify([dict(id=p.id, kode=p.kode, jenis=p.jenis, merek=p.merek,
                         uji=[dict(id=u.id, tanggal=u.tanggal.isoformat()) for u in p.uji]) for p in rs.pesawat])
