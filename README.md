# Audit Dosis Radiologi (DRL) — Grup 41 Rumah Sakit

Platform web untuk mengumpulkan data pesawat sinar-X dan hasil uji akurasi tegangan dari 41 rumah sakit dalam satu grup, lalu menghitung INAK dan ESAK sebagai dasar penetapan *Diagnostic Reference Level* (DRL) internal grup. Alurnya dibuat mirip Si-INTAN BAPETEN, tetapi input dari rumah sakit menggunakan form Excel khusus agar petugas di lapangan tidak perlu mengetik ulang ke formulir web.

![Detail pesawat](docs/detail-pesawat.png)

## Deploy ke internet

Ada dua versi di repo ini:

| | Versi statis (`frontend/`) | Versi server (`app/`) |
|---|---|---|
| Teknologi | HTML, CSS, JavaScript murni | Python Flask + database |
| Hosting | **GitHub Pages** (gratis) | Render, PythonAnywhere, server sendiri |
| Penyimpanan data | browser masing-masing perangkat (localStorage) | database terpusat |
| Login per RS | tidak ada | ada |
| Cocok untuk | kalkulator, validasi form, uji coba, dipakai per RS | pengumpulan data 41 RS di satu tempat |

### Versi statis di GitHub Pages

1. Buka **Settings → Pages** di repo ini.
2. Pada *Build and deployment → Source*, pilih **GitHub Actions**.
3. Buka tab **Actions → Deploy frontend ke GitHub Pages → Run workflow** (atau push perubahan apa saja).
4. Setelah centang hijau, situs dapat dibuka di **https://hanendyadisha.github.io/Dose-Audit/**

Workflow `.github/workflows/pages.yml` membangun ulang daftar RS (`frontend/data/rumah_sakit.json`) dan form Excel
(`frontend/assets/Form_DRL_Kosong.xlsx`) dari `data/rumah_sakit.csv`, lalu menerbitkan folder `frontend/`.
Seluruh pembacaan Excel dan perhitungan berjalan di browser; perhitungannya diuji identik dengan versi Python.

### Versi server

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/hanendyadisha/Dose-Audit)

Klik tombol di atas, masuk dengan akun GitHub, lalu **Apply**. Render membuat web service dan database PostgreSQL dari `render.yaml`. Password admin awal ada di tab **Environment** (`ADMIN_PASSWORD`). Panduan lengkap, termasuk PythonAnywhere dan server sendiri, ada di [docs/DEPLOY.md](docs/DEPLOY.md).

## Akun dan hak akses

- `admin` melihat semua RS, membuat akun RS, dan bisa mengunggah atas nama RS mana pun.
- Akun RS memakai kode RS sebagai username (mis. `RS-001`) dan hanya bisa melihat serta mengunggah data RS-nya sendiri.
- Admin membuat akun lewat menu **Kelola akun** → **Buat akun untuk semua RS**. Password hanya ditampilkan sekali dan bisa diunduh sebagai CSV untuk dibagikan.
- Saat dijalankan lokal tanpa `ADMIN_PASSWORD`, password admin bawaan adalah `admin` dan platform menampilkan peringatan sampai password diganti.

## Alur kerja

1. **Masuk** dengan akun admin atau akun RS, lalu **pilih rumah sakit** di halaman utama (41 RS dimuat dari `data/rumah_sakit.csv`).
2. **Unduh form Excel** dari halaman RS. Form otomatis terisi kode RS dan daftar pesawat yang sudah terdaftar.
3. **Isi form**:
   - sheet `Pesawat` — identitas pesawat sinar-X (kode, jenis, merek, no. seri tabung, izin, tanggal uji kesesuaian, filtrasi);
   - sheet `Akurasi_Tegangan` — satu baris per titik ukur: kV set, mAs, kV ukur, dosis terukur (µGy), jarak fokus-detektor, HVL (opsional).
4. **Unggah form**. Platform memvalidasi seluruh isi. Jika ada satu kesalahan saja, tidak ada data yang tersimpan dan daftar kesalahan beserta nomor barisnya ditampilkan.
5. **Lihat hasil** per pesawat: deviasi kV tiap titik, status lolos/tidak lolos, grafik kV ukur vs kV set, dan kurva output tabung.
6. **Kalkulator INAK/ESAK**: pilih RS → pesawat → tanggal uji, masukkan kV, mAs, FFD, dan tebal pasien.

## Dasar perhitungan

Metode mengikuti materi BAPETEN *Perkiraan Dosis Pasien pada Pemeriksaan dengan Sinar-X Radiografi* (idrl.bapeten.go.id).

| Besaran | Rumus |
|---|---|
| Deviasi akurasi tegangan | \|kV set − kV ukur\| / kV set × 100%, lolos bila ≤ 10% |
| Output tabung @100 cm | Y = Dosis / mAs × (FDD / 100)² (µGy/mAs) |
| Model output | Y = a · kV^b, fit pangkat pada ruang ln-ln (sama dengan *trendline power* Excel) |
| INAK | Y(kV) × mAs × (100 / FSD)², FSD = FFD − tebal pasien |
| ESAK | INAK × BSF, BSF bawaan 1,35 (IAEA TRS 457) |

Ada dua basis kV di kalkulator:

- **Terkoreksi** (bawaan). Data akurasi tegangan dipakai dua kali: regresi linear kV ukur terhadap kV set untuk mengubah kV panel menjadi kV aktual, lalu fit output terhadap kV aktual. Cara ini memanfaatkan hasil uji akurasi tegangan secara langsung, sehingga pesawat dengan kV yang menyimpang tetap dihitung dosisnya berdasarkan tegangan yang benar-benar keluar dari tabung.
- **Nominal**. Output difit langsung terhadap kV set, sama dengan contoh di materi BAPETEN.

Kalkulator memberi peringatan bila kV berada di luar rentang data uji (ekstrapolasi) atau R² fit output di bawah 0,98.

Nilai yang dapat diubah lewat variabel lingkungan:

| Variabel | Bawaan | Keterangan |
|---|---|---|
| `BATAS_AKURASI_KV` | `10` | batas lolos uji akurasi tegangan (%) |
| `BSF_DEFAULT` | `1.35` | faktor hambur balik bawaan |
| `DATABASE_URL` | SQLite di `instance/` | contoh PostgreSQL: `postgresql+psycopg://user:pass@host/drl` |
| `SECRET_KEY` | — | wajib diganti di server produksi |
| `ADMIN_PASSWORD` | `admin` | password awal akun admin |
| `NAMA_GRUP` | `Grup Rumah Sakit` | nama yang tampil di judul halaman |

## Menjalankan secara lokal

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

flask --app wsgi demo              # opsional: data contoh di RS-001
flask --app wsgi run --debug       # buka http://127.0.0.1:5000, masuk: admin / admin
```

Tes otomatis:

```bash
pytest -q
```

Membuat form Excel kosong tanpa menjalankan server:

```bash
python scripts/buat_template.py Form_DRL_Kosong.xlsx
```

Docker:

```bash
docker build -t audit-drl .
docker run -p 8000:8000 -e SECRET_KEY=... -v $(pwd)/instance:/app/instance audit-drl
```

## Mengganti daftar rumah sakit

Ubah `data/rumah_sakit.csv` (kolom `kode,nama,kota,tipe`), lalu jalankan:

```bash
flask --app wsgi seed-rs
```

Perintah ini hanya menambah RS yang kodenya belum ada. Kode RS dipakai sebagai kunci di form Excel, jadi sebaiknya tidak diubah setelah form dibagikan.

## Struktur form Excel

| Sheet | Isi |
|---|---|
| `Petunjuk` | cara pengisian dan dasar perhitungan |
| `Identitas` | kode RS (dropdown), nama pengisi, jabatan, tanggal |
| `Pesawat` | header baris 4, contoh baris 5, data mulai baris 6 (maks. 100 pesawat) |
| `Akurasi_Tegangan` | header baris 4, contoh baris 5, data mulai baris 6 (maks. 300 titik); kolom deviasi, output, dan status terhitung otomatis |
| `Referensi` | daftar RS, jenis pesawat, batas lolos uji |

Sel kuning adalah input. Baris berawalan `CONTOH` tidak diimpor. Satu sesi uji dikenali dari pasangan kode pesawat + tanggal uji; bila diunggah ulang dengan tanggal yang sama, data lama diganti.

## Struktur kode

```
frontend/          versi statis untuk GitHub Pages
  index.html
  css/style.css
  js/kalkulasi.js  perhitungan (padanan app/kalkulasi.py)
  js/excel.js      pembaca form Excel (SheetJS)
  js/store.js      penyimpanan localStorage, cadangan JSON
  js/app.js        halaman dan navigasi
app/
  kalkulasi.py     perhitungan murni (deviasi, fit, INAK, ESAK), tanpa Flask
  excel_form.py    pembuatan template dan pembacaan form Excel
  layanan.py       impor ke database, seed RS, data demo
  models.py        RumahSakit, Pesawat, UjiAkurasiTegangan, TitikUkur, RiwayatUpload
  routes.py        halaman web dan API
  auth.py          login, CSRF, akun RS
  templates/       tampilan (Bootstrap 5, Chart.js)
data/rumah_sakit.csv
tests/
```

API sederhana untuk integrasi:

```
POST /api/hitung  {"uji_id": 1, "kv": 75, "mas": 16, "ffd": 100, "tebal": 20, "bsf": 1.35, "mode": "terkoreksi"}
GET  /api/rs/<id>/pesawat
```

## Rencana pengembangan

- [x] Login per rumah sakit (admin grup dan akun RS).
- [ ] Peran tambahan (pengamat/read-only) dan beberapa akun per RS.
- [ ] Sheet `Data_Pasien` untuk survei dosis per jenis pemeriksaan (umur, jenis kelamin, berat, tebal, kV, mAs, FFD), dihitung otomatis memakai model output pesawat.
- [ ] Perhitungan DRL grup: median per RS, persentil ke-75 antar-RS per pemeriksaan, perbandingan dengan DRL nasional.
- [ ] BSF berdasarkan HVL dan ukuran lapangan (tabel IAEA TRS 457) sebagai pengganti nilai tetap 1,35.
- [ ] Ekspor laporan audit per RS (PDF/Excel).
- [ ] Modul CT (CTDIvol, DLP) dan fluoroskopi.

## Catatan

Nilai lolos uji dan konstanta perhitungan perlu dicek ulang oleh fisikawan medik terhadap Perba BAPETEN No. 2 Tahun 2018 jo. No. 2 Tahun 2022 dan pedoman DRL yang berlaku sebelum platform dipakai untuk pelaporan resmi.
