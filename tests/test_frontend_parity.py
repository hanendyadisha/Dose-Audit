"""Pastikan kalkulasi frontend (JS) sama dengan backend (Python). Dilewati bila Node tidak ada."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app import kalkulasi as k

JS = Path(__file__).resolve().parent.parent / "frontend" / "js" / "kalkulasi.js"
DATA = [(50, 51.3, 220), (60, 61.0, 318), (70, 71.2, 455), (80, 81.5, 600), (90, 91.1, 770), (100, 101.8, 955),
        (110, 111.2, 1160)]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js tidak tersedia")
@pytest.mark.parametrize("mode", ["terkoreksi", "nominal"])
def test_js_sama_dengan_python(mode, tmp_path):
    skrip = tmp_path / "cek.mjs"
    skrip.write_text(f"""
import * as k from {json.dumps(JS.as_uri())};
const titik = {json.dumps([dict(kvSet=s, kvUkur=u, mas=10, dosisUgy=d, fddCm=100) for s, u, d in DATA])};
const m = k.bangunModel(titik, {json.dumps(mode)});
const h = k.hitungDosis(m, 75, 16, 100, 20, 1.35);
console.log(JSON.stringify({{a: m.fitOutput.a, b: m.fitOutput.b, inak: h.inakUgy, esak: h.esakMgy}}));
""")
    js = json.loads(subprocess.run(["node", str(skrip)], capture_output=True, text=True, check=True).stdout)
    t = [dict(kv_set=s, kv_ukur=u, mas=10, dosis_ugy=d, fdd_cm=100) for s, u, d in DATA]
    m = k.bangun_model(t, mode)
    h = k.hitung_dosis(m, 75, 16, 100, 20, 1.35)
    assert js["a"] == pytest.approx(m.fit_output.a, rel=1e-12)
    assert js["b"] == pytest.approx(m.fit_output.b, rel=1e-12)
    assert js["inak"] == pytest.approx(h.inak_ugy, rel=1e-12)
    assert js["esak"] == pytest.approx(h.esak_mgy, rel=1e-12)
