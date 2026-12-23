# Panduan deploy

## 0. GitHub Pages (versi statis, tanpa server)

Folder `frontend/` berisi versi HTML/CSS/JS yang bisa diterbitkan langsung oleh GitHub.

1. Repo → **Settings → Pages** → *Source*: **GitHub Actions**.
2. Repo → **Actions** → **Deploy frontend ke GitHub Pages** → **Run workflow**.
3. Buka `https://hanendyadisha.github.io/Dose-Audit/`.

Data yang diunggah tersimpan di browser perangkat masing-masing, tidak terkumpul di satu tempat. Menu
**Data & cadangan** menyediakan ekspor/impor JSON untuk memindahkan data. Bila data 41 RS harus terpusat,
pakai versi server di bawah.

---

Versi server butuh Python dan database. Ada tiga pilihan yang sudah disiapkan di repo.

| Pilihan | Alamat yang didapat | Data tersimpan permanen? | Catatan |
|---|---|---|---|
| Render (gratis) | `dose-audit.onrender.com` | Ya selama database aktif; database gratis kedaluwarsa 30 hari | Deploy otomatis tiap push ke GitHub. Tidur setelah 15 menit tanpa pengunjung, bangun sekitar 1 menit |
| PythonAnywhere (gratis) | `NAMAAKUN.pythonanywhere.com` | Ya, SQLite di disk permanen (512 MB) | Web app gratis harus diperpanjang tiap bulan lewat tombol di tab Web |
| Server sendiri + Cloudflare Tunnel | domain sendiri | Ya | Butuh komputer yang selalu menyala |

Untuk pemakaian resmi 41 RS, pakai database berbayar di Render atau server milik grup, supaya data audit tidak
hilang ketika masa gratis habis.

---

## A. Render (dari GitHub, paling sedikit langkah)

1. Buka https://render.com/deploy?repo=https://github.com/hanendyadisha/Dose-Audit
2. Daftar/masuk dengan **akun GitHub** dan izinkan Render membaca repo Dose-Audit.
3. Render membaca `render.yaml` dan menampilkan dua sumber daya: web service `dose-audit` dan database
   `dose-audit-db`. Klik **Deploy Blueprint** / **Apply**.
4. Tunggu 3–5 menit sampai status web service **Live**. Alamatnya tertulis di bagian atas halaman service,
   misalnya `https://dose-audit.onrender.com` (bisa berbeda bila nama sudah dipakai orang lain).
5. Buka tab **Environment** pada service `dose-audit`, klik ikon mata di `ADMIN_PASSWORD` untuk melihat password admin.
6. Buka alamat aplikasi, masuk dengan username `admin` dan password tadi, lalu **ganti password** lewat menu akun.
7. Menu **Kelola akun** → **Buat akun untuk semua RS** → unduh `akun_rs.csv` dan bagikan ke tiap RS.

Setiap kali repo di GitHub di-push, Render membangun ulang aplikasi secara otomatis.

Setelah uji coba selesai, hapus variabel `DATA_DEMO` di tab Environment agar pesawat demo tidak dibuat lagi
(pesawat demo yang sudah ada bisa dibiarkan atau dihapus sesi ujinya).

## B. PythonAnywhere (data SQLite permanen, gratis)

1. Daftar akun Beginner di https://www.pythonanywhere.com/ . Nama akun menjadi alamat: `NAMAAKUN.pythonanywhere.com`.
2. Buka tab **Consoles** → **Bash**, lalu jalankan:
   ```bash
   git clone https://github.com/hanendyadisha/Dose-Audit.git
   cd Dose-Audit
   python3.12 -m venv ~/.venvs/dose
   source ~/.venvs/dose/bin/activate
   pip install -r requirements.txt
   ```
3. Tab **Web** → **Add a new web app** → **Next** → **Manual configuration** → **Python 3.12** → **Next**.
4. Masih di tab Web:
   - *Source code*: `/home/NAMAAKUN/Dose-Audit`
   - *Virtualenv*: `/home/NAMAAKUN/.venvs/dose`
   - *Static files*: URL `/static/` → Directory `/home/NAMAAKUN/Dose-Audit/app/static`
   - *Force HTTPS*: aktifkan.
5. Klik tautan **WSGI configuration file**, hapus semua isinya, tempel isi `deploy/pythonanywhere_wsgi.py`,
   ganti `NAMAAKUN`, `SECRET_KEY`, dan `ADMIN_PASSWORD`, lalu **Save**.
6. Kembali ke tab Web, klik **Reload**. Buka `https://NAMAAKUN.pythonanywhere.com`.

Memperbarui setelah ada perubahan di GitHub:
```bash
cd ~/Dose-Audit && git pull && source ~/.venvs/dose/bin/activate && pip install -r requirements.txt
```
lalu klik **Reload** di tab Web.

## C. Docker / server sendiri

```bash
docker build -t dose-audit .
docker run -d -p 8000:8000 \
  -e SECRET_KEY=teks-acak -e ADMIN_PASSWORD=password-awal -e PRODUKSI=1 \
  -v dose_data:/app/instance dose-audit
```
Untuk PostgreSQL tambahkan `-e DATABASE_URL=postgresql://user:pass@host:5432/drl`.
Agar bisa diakses dari internet tanpa membuka port, jalankan Cloudflare Tunnel di server yang sama.

## Variabel lingkungan

| Variabel | Wajib di server | Keterangan |
|---|---|---|
| `SECRET_KEY` | ya | teks acak panjang untuk mengamankan sesi login |
| `ADMIN_PASSWORD` | ya | password awal akun `admin` (dipakai saat akun admin pertama kali dibuat) |
| `DATABASE_URL` | tidak | PostgreSQL; tanpa ini memakai SQLite di folder `instance/` |
| `PRODUKSI` | disarankan | `1` agar cookie login hanya dikirim lewat HTTPS (otomatis di Render) |
| `DATA_DEMO` | tidak | `1` untuk membuat pesawat demo di RS-001 |
| `NAMA_GRUP` | tidak | nama grup di judul halaman |
| `BATAS_AKURASI_KV`, `BSF_DEFAULT` | tidak | 10 dan 1,35 |
