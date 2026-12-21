import os

import click
from flask import Flask

from .models import db


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "ganti-kunci-ini-di-produksi"),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL", "sqlite:///" + os.path.join(app.instance_path, "drl.sqlite3")),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB per file
        BATAS_AKURASI_KV=float(os.environ.get("BATAS_AKURASI_KV", 10)),
        BSF_DEFAULT=float(os.environ.get("BSF_DEFAULT", 1.35)),
        NAMA_GRUP=os.environ.get("NAMA_GRUP", "Grup Rumah Sakit"),
    )
    if config:
        app.config.update(config)

    db.init_app(app)

    from .routes import bp
    app.register_blueprint(bp)

    from .layanan import buat_data_demo, seed_rumah_sakit

    with app.app_context():
        db.create_all()
        seed_rumah_sakit()

    @app.cli.command("demo")
    @click.option("--rs", default="RS-001", help="Kode RS tujuan data demo")
    def demo(rs):
        """Buat data demo pesawat + uji akurasi tegangan."""
        click.echo(buat_data_demo(rs))

    @app.cli.command("seed-rs")
    def seed_rs():
        """Sinkronkan daftar rumah sakit dari data/rumah_sakit.csv."""
        click.echo(f"{seed_rumah_sakit()} RS baru ditambahkan.")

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
