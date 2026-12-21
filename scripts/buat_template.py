"""Buat form Excel kosong tanpa menjalankan server.

    python scripts/buat_template.py Form_DRL_Kosong.xlsx
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.excel_form import buat_template  # noqa: E402
from app.models import JENIS_PESAWAT, RumahSakit  # noqa: E402

keluar = sys.argv[1] if len(sys.argv) > 1 else "Form_DRL_Kosong.xlsx"
app = create_app()
with app.app_context():
    rs = [(r.kode, r.nama, r.kota or "") for r in RumahSakit.query.order_by(RumahSakit.kode)]
    Path(keluar).write_bytes(buat_template(rs, JENIS_PESAWAT).getvalue())
print(f"Template tersimpan: {keluar}")
