# Salin seluruh isi file ini ke file WSGI PythonAnywhere
# (tab Web -> bagian Code -> klik tautan "WSGI configuration file"), ganti NAMAAKUN dan nilai rahasia.
import os
import sys

PROYEK = "/home/NAMAAKUN/Dose-Audit"
if PROYEK not in sys.path:
    sys.path.insert(0, PROYEK)

os.environ["SECRET_KEY"] = "ganti-dengan-teks-acak-panjang"
os.environ["ADMIN_PASSWORD"] = "ganti-password-admin"
os.environ["PRODUKSI"] = "1"
os.environ["NAMA_GRUP"] = "Grup Rumah Sakit"
# os.environ["DATA_DEMO"] = "1"   # aktifkan sementara bila ingin data contoh

from wsgi import app as application  # noqa: E402
