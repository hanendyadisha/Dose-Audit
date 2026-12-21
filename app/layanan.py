"""Logika impor form Excel ke database dan data awal."""
from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from .models import (JENIS_PESAWAT, Pesawat, RiwayatUpload, RumahSakit, TitikUkur,
                     UjiAkurasiTegangan, db)

CSV_RS = Path(__file__).resolve().parent.parent / "data" / "rumah_sakit.csv"


def seed_rumah_sakit(path: Path = CSV_RS) -> int:
    """Isi tabel RS dari CSV bila kode belum ada. CSV: kode,nama,kota,tipe."""
    if not path.exists():
        return 0
    ada = {r.kode for r in RumahSakit.query.all()}
    baru = 0
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            kode = (row.get("kode") or "").strip()
            if not kode or kode in ada:
                continue
            db.session.add(RumahSakit(kode=kode, nama=row.get("nama", "").strip() or kode,
                                      kota=(row.get("kota") or "").strip() or None,
                                      tipe=(row.get("tipe") or "").strip() or None))
            baru += 1
    db.session.commit()
    return baru


def pesawat_ke_dict(p: Pesawat) -> dict:
    return dict(kode=p.kode, jenis=p.jenis, merek=p.merek, model=p.model, no_seri_tabung=p.no_seri_tabung,
                tahun_pembuatan=p.tahun_pembuatan, ruangan=p.ruangan, no_izin=p.no_izin,
                tgl_uji_kesesuaian=p.tgl_uji_kesesuaian, filtrasi_total_mmal=p.filtrasi_total_mmal,
                status=p.status)


def impor_hasil(hasil, nama_file: str, rs_wajib: RumahSakit | None = None) -> dict:
    """Simpan HasilBaca ke database secara atomik. Mengembalikan ringkasan.

    Bila ada error, tidak ada data yang disimpan (hanya riwayat penolakan).
    """
    errors = list(hasil.errors)
    rs = RumahSakit.query.filter_by(kode=hasil.rs_kode).first() if hasil.rs_kode else None
    if rs_wajib is not None and rs is not None and rs.id != rs_wajib.id:
        errors.append(f"Form berisi Kode RS {rs.kode}, sedangkan Anda mengunggah di halaman {rs_wajib.kode}.")

    ringkasan = dict(pesawat_baru=0, pesawat_diperbarui=0, uji_baru=0, uji_diganti=0, titik=0,
                     warnings=list(hasil.warnings), errors=errors)

    if not errors and rs is not None:
        try:
            pesawat_map = {p.kode: p for p in Pesawat.query.filter_by(rs_id=rs.id)}
            for data in hasil.pesawat:
                p = pesawat_map.get(data["kode"])
                if p is None:
                    p = Pesawat(rs_id=rs.id, kode=data["kode"])
                    db.session.add(p)
                    pesawat_map[p.kode] = p
                    ringkasan["pesawat_baru"] += 1
                else:
                    ringkasan["pesawat_diperbarui"] += 1
                for kunci, v in data.items():
                    if kunci != "kode":
                        setattr(p, kunci, v)
            db.session.flush()

            log = RiwayatUpload(rs_id=rs.id, nama_file=nama_file, pengisi=hasil.pengisi, status="BERHASIL")
            db.session.add(log)
            db.session.flush()

            grup = {}
            for t in hasil.titik:
                grup.setdefault((t["kode_pesawat"], t["tanggal"]), []).append(t)
            for (kode, tgl), daftar in grup.items():
                p = pesawat_map.get(kode)
                if p is None:
                    errors.append(f"Akurasi_Tegangan: Kode Pesawat '{kode}' belum terdaftar di sheet Pesawat "
                                  f"maupun di platform untuk {rs.kode}.")
                    continue
                lama = UjiAkurasiTegangan.query.filter_by(pesawat_id=p.id, tanggal=tgl).first()
                if lama is not None:
                    db.session.delete(lama)
                    db.session.flush()
                    ringkasan["uji_diganti"] += 1
                    ringkasan["warnings"].append(f"Uji {kode} tanggal {tgl:%d/%m/%Y} sudah ada dan diganti data baru.")
                else:
                    ringkasan["uji_baru"] += 1
                alat = next((t["alat_ukur"] for t in daftar if t.get("alat_ukur")), None)
                uji = UjiAkurasiTegangan(pesawat_id=p.id, tanggal=tgl, alat_ukur=alat, upload_id=log.id)
                for t in daftar:
                    uji.titik.append(TitikUkur(kv_set=t["kv_set"], mas=t["mas"], kv_ukur=t["kv_ukur"],
                                               dosis_ugy=t["dosis_ugy"], fdd_cm=t["fdd_cm"],
                                               waktu_ms=t.get("waktu_ms"), hvl_mmal=t.get("hvl_mmal")))
                    ringkasan["titik"] += 1
                db.session.add(uji)

            if errors:
                db.session.rollback()
            else:
                log.ringkasan = json.dumps({k: v for k, v in ringkasan.items() if k not in ("errors",)},
                                           ensure_ascii=False)
                db.session.commit()
        except Exception as exc:  # pragma: no cover - jaga-jaga
            db.session.rollback()
            errors.append(f"Gagal menyimpan data: {exc}")

    if errors:
        for k_ in ("pesawat_baru", "pesawat_diperbarui", "uji_baru", "uji_diganti", "titik"):
            ringkasan[k_] = 0
        db.session.add(RiwayatUpload(rs_id=rs.id if rs else (rs_wajib.id if rs_wajib else None),
                                     nama_file=nama_file, pengisi=hasil.pengisi, status="DITOLAK",
                                     ringkasan=json.dumps({"errors": errors[:50]}, ensure_ascii=False)))
        db.session.commit()
    ringkasan["rs"] = rs
    return ringkasan


def buat_data_demo(kode_rs: str = "RS-001") -> str:
    """Data contoh satu pesawat dengan dua sesi uji, untuk mencoba platform."""
    rs = RumahSakit.query.filter_by(kode=kode_rs).first()
    if rs is None:
        return f"RS {kode_rs} tidak ditemukan."
    p = Pesawat.query.filter_by(rs_id=rs.id, kode="DEMO-RAD-01").first()
    if p is None:
        p = Pesawat(rs_id=rs.id, kode="DEMO-RAD-01", jenis=JENIS_PESAWAT[0], merek="Merek Demo",
                    model="Model X", ruangan="Radiologi 1", tahun_pembuatan=2018,
                    filtrasi_total_mmal=2.8, status="Aktif", tgl_uji_kesesuaian=date(2025, 3, 14))
        db.session.add(p)
        db.session.flush()
    data = [  # kV set, kV ukur, dosis µGy pada 10 mAs @100 cm
        (50, 51.3, 220.0), (60, 61.0, 318.0), (70, 71.2, 455.0),
        (80, 81.5, 600.0), (90, 91.1, 770.0), (100, 101.8, 955.0), (110, 111.2, 1160.0),
    ]
    if not any(u.tanggal == date(2025, 3, 14) for u in p.uji):
        uji = UjiAkurasiTegangan(pesawat_id=p.id, tanggal=date(2025, 3, 14), alat_ukur="Multimeter demo")
        for kv, kvu, d in data:
            uji.titik.append(TitikUkur(kv_set=kv, mas=10, kv_ukur=kvu, dosis_ugy=d, fdd_cm=100))
        db.session.add(uji)
    db.session.commit()
    return f"Data demo dibuat untuk {rs.kode} (pesawat DEMO-RAD-01)."
