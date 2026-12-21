import math

import pytest

from app import kalkulasi as k


def test_deviasi_dan_lolos():
    assert k.deviasi_kv_persen(80, 84) == pytest.approx(5.0)
    assert k.lolos_akurasi_kv(10.0)
    assert not k.lolos_akurasi_kv(10.01)


def test_output_dinormalisasi_ke_100cm():
    # 100 µGy di 150 cm dengan 10 mAs -> 10 µGy/mAs x (1,5)^2 = 22,5
    assert k.output_per_mas_100cm(100, 10, 150) == pytest.approx(22.5)


def test_fit_pangkat_memulihkan_parameter():
    a, b = 0.0058, 2.1083  # contoh BAPETEN (µGy/mAs @1 m)
    kv = [50, 60, 70, 80, 90, 100]
    fit = k.fit_pangkat(kv, [a * x ** b for x in kv])
    assert fit.a == pytest.approx(a, rel=1e-9)
    assert fit.b == pytest.approx(b, rel=1e-9)
    assert fit.r2 == pytest.approx(1.0)


def test_hitung_inak_esak_mode_nominal():
    a, b = 0.0058, 2.1083
    titik = [dict(kv_set=x, kv_ukur=x, mas=10, dosis_ugy=10 * a * x ** b, fdd_cm=100) for x in (50, 70, 90, 110)]
    model = k.bangun_model(titik, k.MODE_NOMINAL)
    h = k.hitung_dosis(model, kv_set=70, mas=20, ffd_cm=100, tebal_pasien_cm=20, bsf=1.35)
    harapan_inak = a * 70 ** b * 20 * (100 / 80) ** 2
    assert h.inak_ugy == pytest.approx(harapan_inak)
    assert h.esak_mgy == pytest.approx(harapan_inak * 1.35 / 1000)
    assert h.peringatan == []


def test_mode_terkoreksi_memakai_kv_aktual():
    # tabung selalu 5% lebih tinggi dari kV set
    titik = [dict(kv_set=x, kv_ukur=1.05 * x, mas=10, dosis_ugy=10 * 0.01 * (1.05 * x) ** 2, fdd_cm=100)
             for x in (50, 70, 90)]
    model = k.bangun_model(titik, k.MODE_TERKOREKSI)
    assert model.kv_efektif(80) == pytest.approx(84)
    assert model.output(80) == pytest.approx(0.01 * 84 ** 2)


def test_peringatan_ekstrapolasi_dan_validasi():
    titik = [dict(kv_set=x, kv_ukur=x, mas=10, dosis_ugy=x * x / 10, fdd_cm=100) for x in (60, 80)]
    model = k.bangun_model(titik, k.MODE_NOMINAL)
    h = k.hitung_dosis(model, 120, 5, 100, 20)
    assert any("ekstrapolasi" in w for w in h.peringatan)
    with pytest.raises(k.KalkulasiError):
        k.hitung_dosis(model, 70, 5, 20, 25)  # FSD negatif
    with pytest.raises(k.KalkulasiError):
        k.fit_pangkat([70, 70], [1, 2])  # kV tidak bervariasi
