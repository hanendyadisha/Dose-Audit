"""Login sederhana berbasis sesi, CSRF, dan pengelolaan akun RS oleh admin."""
from __future__ import annotations

import csv
import io
import os
import secrets
from functools import wraps

from flask import (Blueprint, Response, abort, current_app, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from .models import Pengguna, RumahSakit, _sekarang, db

bp_auth = Blueprint("auth", __name__)

ENDPOINT_PUBLIK = {"auth.login", "static", "main.sehat"}
ADMIN_DEFAULT = "admin"


def buat_password(panjang: int = 10) -> str:
    huruf = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(huruf) for _ in range(panjang))


def pastikan_admin(app):
    """Buat akun admin bila belum ada. Password dari ADMIN_PASSWORD, bawaan 'admin'."""
    pw_env = os.environ.get("ADMIN_PASSWORD")
    admin = Pengguna.query.filter_by(username="admin").first()
    if admin is None:
        db.session.add(Pengguna(username="admin", peran="admin",
                                password_hash=generate_password_hash(pw_env or ADMIN_DEFAULT)))
        db.session.commit()
    elif pw_env and app.config.get("ADMIN_PASSWORD_SYNC", True) and not check_password_hash(admin.password_hash, pw_env) \
            and check_password_hash(admin.password_hash, ADMIN_DEFAULT):
        # admin masih memakai password bawaan, sementara ADMIN_PASSWORD sudah diset: pakai yang baru
        admin.password_hash = generate_password_hash(pw_env)
        db.session.commit()


def init_auth(app):
    app.register_blueprint(bp_auth)

    @app.before_request
    def _cek_login_dan_csrf():
        g.user = None
        uid = session.get("uid")
        if uid:
            u = db.session.get(Pengguna, uid)
            if u and u.aktif:
                g.user = u
            else:
                session.clear()
        if request.endpoint in ENDPOINT_PUBLIK or request.endpoint is None:
            return None
        if g.user is None:
            if request.path.startswith("/api/"):
                return {"error": "perlu login"}, 401
            return redirect(url_for("auth.login", next=request.full_path))
        if request.method == "POST" and not request.path.startswith("/api/"):
            token = request.form.get("csrf_token")
            if not token or token != session.get("csrf"):
                abort(400, "Token formulir tidak valid. Muat ulang halaman lalu coba lagi.")
        return None

    @app.context_processor
    def _inject():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        admin_default = False
        if g.get("user") is not None and g.user.is_admin:
            admin_default = check_password_hash(g.user.password_hash, ADMIN_DEFAULT)
        return dict(user=g.get("user"), csrf_token=session["csrf"], admin_default=admin_default)


def wajib_admin(fn):
    @wraps(fn)
    def bungkus(*a, **kw):
        if g.user is None or not g.user.is_admin:
            abort(403)
        return fn(*a, **kw)
    return bungkus


def cek_akses_rs(rs_id):
    if g.user is None or not g.user.boleh_akses_rs(rs_id):
        abort(403)


# ------------------------------------------------------------------ halaman
@bp_auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("csrf_token") != session.get("csrf"):
            flash("Sesi kedaluwarsa, silakan coba lagi.", "warning")
            return redirect(url_for("auth.login"))
        u = Pengguna.query.filter_by(username=(request.form.get("username") or "").strip()).first()
        if u and u.aktif and check_password_hash(u.password_hash, request.form.get("password") or ""):
            csrf = session.get("csrf")
            session.clear()
            session["uid"] = u.id
            session["csrf"] = csrf or secrets.token_urlsafe(32)
            session.permanent = True
            u.login_terakhir = _sekarang()
            db.session.commit()
            tujuan = request.args.get("next") or ""
            if not tujuan.startswith("/") or tujuan.startswith("//"):
                tujuan = url_for("main.index")
            return redirect(tujuan)
        flash("Username atau password salah.", "danger")
    return render_template("login.html")


@bp_auth.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp_auth.route("/akun/password", methods=["GET", "POST"])
def ganti_password():
    if request.method == "POST":
        lama, baru, ulang = (request.form.get(k) or "" for k in ("lama", "baru", "ulang"))
        if not check_password_hash(g.user.password_hash, lama):
            flash("Password lama salah.", "danger")
        elif len(baru) < 8:
            flash("Password baru minimal 8 karakter.", "danger")
        elif baru != ulang:
            flash("Ulangan password baru tidak sama.", "danger")
        else:
            g.user.password_hash = generate_password_hash(baru)
            db.session.commit()
            flash("Password berhasil diganti.", "success")
            return redirect(url_for("main.index"))
    return render_template("ganti_password.html")


@bp_auth.route("/admin/akun")
@wajib_admin
def kelola_akun():
    daftar_rs = RumahSakit.query.order_by(RumahSakit.kode).all()
    akun = {p.rs_id: p for p in Pengguna.query.filter_by(peran="rs")}
    return render_template("kelola_akun.html", daftar_rs=daftar_rs, akun=akun, kredensial=None)


@bp_auth.route("/admin/akun/buat", methods=["POST"])
@wajib_admin
def buat_akun():
    """Buat/reset akun. rs_id='semua' membuat akun untuk RS yang belum punya akun."""
    target = request.form.get("rs_id")
    reset = request.form.get("reset") == "1"
    if target == "semua":
        daftar = [r for r in RumahSakit.query.order_by(RumahSakit.kode)
                  if not Pengguna.query.filter_by(rs_id=r.id, peran="rs").first()]
    else:
        r = db.get_or_404(RumahSakit, int(target))
        daftar = [r]
    kredensial = []
    for r in daftar:
        u = Pengguna.query.filter_by(rs_id=r.id, peran="rs").first()
        if u and not reset:
            continue
        pw = buat_password()
        if u is None:
            u = Pengguna(username=r.kode, peran="rs", rs_id=r.id, password_hash="")
            db.session.add(u)
        u.password_hash = generate_password_hash(pw)
        u.aktif = True
        kredensial.append((r.kode, r.nama, pw))
    db.session.commit()
    session["kredensial_terakhir"] = [(kode, pw) for kode, _, pw in kredensial]  # kecil agar muat di cookie
    daftar_rs = RumahSakit.query.order_by(RumahSakit.kode).all()
    akun = {p.rs_id: p for p in Pengguna.query.filter_by(peran="rs")}
    if not kredensial:
        flash("Semua RS sudah memiliki akun. Gunakan tombol Reset untuk membuat password baru.", "info")
    return render_template("kelola_akun.html", daftar_rs=daftar_rs, akun=akun, kredensial=kredensial)


@bp_auth.route("/admin/akun/kredensial.csv")
@wajib_admin
def unduh_kredensial():
    data = session.pop("kredensial_terakhir", None)
    if not data:
        flash("Daftar password hanya bisa diunduh sekali, tepat setelah dibuat.", "warning")
        return redirect(url_for("auth.kelola_akun"))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["kode_rs", "nama_rs", "username", "password"])
    nama = {r.kode: r.nama for r in RumahSakit.query}
    for kode, pw in data:
        w.writerow([kode, nama.get(kode, ""), kode, pw])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=akun_rs.csv"})


@bp_auth.route("/admin/akun/<int:uid>/status", methods=["POST"])
@wajib_admin
def ubah_status(uid):
    u = db.get_or_404(Pengguna, uid)
    if u.is_admin:
        abort(400)
    u.aktif = not u.aktif
    db.session.commit()
    flash(f"Akun {u.username} {'diaktifkan' if u.aktif else 'dinonaktifkan'}.", "info")
    return redirect(url_for("auth.kelola_akun"))
