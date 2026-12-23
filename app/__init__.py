import os
from datetime import timedelta

import click
from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from .models import db


def _database_url(instance_path: str) -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        return "sqlite:///" + os.path.join(instance_path, "drl.sqlite3")
    # Render/Heroku memberi "postgres://"; SQLAlchemy 2 butuh driver eksplisit
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    produksi = bool(os.environ.get("RENDER") or os.environ.get("PRODUKSI"))
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "ganti-kunci-ini-di-produksi"),
        SQLALCHEMY_DATABASE_URI=_database_url(app.instance_path),
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB per file
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=produksi,
        BATAS_AKURASI_KV=float(os.environ.get("BATAS_AKURASI_KV", 10)),
        BSF_DEFAULT=float(os.environ.get("BSF_DEFAULT", 1.35)),
        NAMA_GRUP=os.environ.get("NAMA_GRUP", "Grup Rumah Sakit"),
    )
    if config:
        app.config.update(config)

    # di belakang proxy hosting (Render, PythonAnywhere, Cloudflare Tunnel)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)

    from .auth import init_auth, pastikan_admin
    init_auth(app)

    from .routes import bp
    app.register_blueprint(bp)

    from .layanan import buat_data_demo, seed_rumah_sakit

    with app.app_context():
        db.create_all()
        seed_rumah_sakit()
        pastikan_admin(app)
        if os.environ.get("DATA_DEMO") == "1":
            buat_data_demo("RS-001")

    @app.cli.command("demo")
    @click.option("--rs", default="RS-001", help="Kode RS tujuan data demo")
    def demo(rs):
        """Buat data demo pesawat + uji akurasi tegangan."""
        click.echo(buat_data_demo(rs))

    @app.cli.command("seed-rs")
    def seed_rs():
        """Sinkronkan daftar rumah sakit dari data/rumah_sakit.csv."""
        click.echo(f"{seed_rumah_sakit()} RS baru ditambahkan.")

    @app.cli.command("set-password")
    @click.argument("username")
    @click.password_option()
    def set_password(username, password):
        """Ganti password akun (mis. admin) dari terminal."""
        from werkzeug.security import generate_password_hash
        from .models import Pengguna
        u = Pengguna.query.filter_by(username=username).first()
        if u is None:
            raise click.ClickException(f"Akun {username} tidak ada.")
        u.password_hash = generate_password_hash(password)
        db.session.commit()
        click.echo(f"Password {username} diganti.")

    @app.template_filter("angka")
    def angka(v, desimal=2):
        if v is None:
            return "-"
        s = f"{v:,.{desimal}f}"
        return s.replace(",", "_").replace(".", ",").replace("_", ".")

    @app.template_filter("tgl")
    def tgl(v):
        return v.strftime("%d/%m/%Y") if v else "-"

    return app
