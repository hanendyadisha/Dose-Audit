"""Buat aset statis untuk frontend GitHub Pages dari sumber yang sama dengan versi server.

    python scripts/buat_aset_frontend.py

Menghasilkan:
  frontend/data/rumah_sakit.json      daftar RS (dari data/rumah_sakit.csv) + jenis pesawat
  frontend/assets/Form_DRL_Kosong.xlsx form Excel khusus
"""
import csv
import json
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from app.excel_form import buat_template  # noqa: E402
from app.models import JENIS_PESAWAT  # noqa: E402

with open(AKAR / "data" / "rumah_sakit.csv", newline="", encoding="utf-8") as f:
    rs = [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f) if row.get("kode")]

(AKAR / "frontend" / "data").mkdir(parents=True, exist_ok=True)
(AKAR / "frontend" / "assets").mkdir(parents=True, exist_ok=True)
(AKAR / "frontend" / "data" / "rumah_sakit.json").write_text(
    json.dumps({"rumah_sakit": rs, "jenis_pesawat": JENIS_PESAWAT}, ensure_ascii=False, indent=1), encoding="utf-8")
buf = buat_template([(r["kode"], r["nama"], r.get("kota", "")) for r in rs], JENIS_PESAWAT)
(AKAR / "frontend" / "assets" / "Form_DRL_Kosong.xlsx").write_bytes(buf.getvalue())
print(f"{len(rs)} RS; aset frontend diperbarui.")
