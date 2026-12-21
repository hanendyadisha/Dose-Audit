"""Modul perhitungan dosis: akurasi tegangan, output tabung, INAK dan ESAK.

Metode mengikuti materi BAPETEN "Perkiraan Dosis Pasien pada Pemeriksaan dengan
Sinar-X Radiografi" (idrl.bapeten.go.id):

1. Output tabung diukur pada beberapa kV dengan mAs tetap, lalu dinormalisasi
   ke jarak 100 cm (µGy/mAs @ 1 m).
2. Data output vs kV difit dengan fungsi pangkat  Y = a · kV^b  (b ≈ 2).
3. INAK (µGy) = Y(kV) · mAs · (100 / FSD)^2,  FSD = FFD - tebal pasien.
4. ESAK = INAK · BSF, dengan BSF ≈ 1,35 (IAEA TRS 457, 2007) bila tidak ada
   data HVL dan ukuran lapangan.

Modul ini tidak bergantung pada Flask/database agar mudah diuji.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Iterable, Sequence

BATAS_AKURASI_KV_PERSEN = 10.0  # nilai lolos uji akurasi tegangan (Perba BAPETEN 2/2018 jo. 2/2022)
BSF_DEFAULT = 1.35
JARAK_ACUAN_CM = 100.0


class KalkulasiError(ValueError):
    """Kesalahan input atau data yang tidak cukup untuk perhitungan."""


# --------------------------------------------------------------------------
# Akurasi tegangan
# --------------------------------------------------------------------------
def deviasi_kv_persen(kv_set: float, kv_ukur: float) -> float:
    """Error akurasi tegangan = |kV set - kV ukur| / kV set x 100%."""
    if kv_set is None or kv_set <= 0:
        raise KalkulasiError("kV set harus lebih dari 0.")
    return abs(kv_set - kv_ukur) / kv_set * 100.0


def lolos_akurasi_kv(deviasi_persen: float, batas: float = BATAS_AKURASI_KV_PERSEN) -> bool:
    return deviasi_persen <= batas


def output_per_mas_100cm(dosis_ugy: float, mas: float, fdd_cm: float = JARAK_ACUAN_CM) -> float:
    """Output tabung (µGy/mAs) dinormalisasi ke 100 cm dengan hukum kuadrat terbalik."""
    if mas is None or mas <= 0:
        raise KalkulasiError("mAs harus lebih dari 0.")
    if fdd_cm is None or fdd_cm <= 0:
        raise KalkulasiError("Jarak fokus-detektor harus lebih dari 0.")
    return dosis_ugy / mas * (fdd_cm / JARAK_ACUAN_CM) ** 2


# --------------------------------------------------------------------------
# Regresi
# --------------------------------------------------------------------------
@dataclass
class FitPangkat:
    """Y = a · x^b. R² dihitung pada ruang ln-ln, sama seperti trendline 'power' Excel."""
    a: float
    b: float
    r2: float
    n: int
    x_min: float
    x_max: float

    def __call__(self, x: float) -> float:
        return self.a * x ** self.b

    def dict(self):
        return asdict(self)


@dataclass
class FitLinear:
    """y = slope · x + intercept."""
    slope: float
    intercept: float
    r2: float
    n: int

    def __call__(self, x: float) -> float:
        return self.slope * x + self.intercept

    def dict(self):
        return asdict(self)


def _regresi(xs: Sequence[float], ys: Sequence[float]):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise KalkulasiError("Nilai kV harus bervariasi (minimal 2 nilai kV berbeda).")
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    return slope, intercept, r2


def fit_pangkat(xs: Iterable[float], ys: Iterable[float]) -> FitPangkat:
    pasangan = [(float(x), float(y)) for x, y in zip(xs, ys) if x and y and x > 0 and y > 0]
    if len(pasangan) < 2:
        raise KalkulasiError("Fit output membutuhkan minimal 2 titik ukur dengan kV dan output > 0.")
    lx = [math.log(x) for x, _ in pasangan]
    ly = [math.log(y) for _, y in pasangan]
    b, ln_a, r2 = _regresi(lx, ly)
    kv = [x for x, _ in pasangan]
    return FitPangkat(a=math.exp(ln_a), b=b, r2=r2, n=len(pasangan), x_min=min(kv), x_max=max(kv))


def fit_linear(xs: Iterable[float], ys: Iterable[float]) -> FitLinear:
    pasangan = [(float(x), float(y)) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pasangan) < 2:
        raise KalkulasiError("Regresi kV membutuhkan minimal 2 titik ukur.")
    slope, intercept, r2 = _regresi([p[0] for p in pasangan], [p[1] for p in pasangan])
    return FitLinear(slope=slope, intercept=intercept, r2=r2, n=len(pasangan))


# --------------------------------------------------------------------------
# Model kalkulator per uji
# --------------------------------------------------------------------------
MODE_TERKOREKSI = "terkoreksi"  # kV set klinis -> kV aktual (regresi akurasi) -> output
MODE_NOMINAL = "nominal"        # output difit langsung terhadap kV set (seperti contoh BAPETEN)


@dataclass
class ModelOutput:
    mode: str
    fit_output: FitPangkat
    fit_kv: FitLinear | None  # kV ukur = f(kV set), hanya untuk mode terkoreksi

    def kv_efektif(self, kv_set: float) -> float:
        return self.fit_kv(kv_set) if self.fit_kv else kv_set

    def output(self, kv_set: float) -> float:
        return self.fit_output(self.kv_efektif(kv_set))


def bangun_model(titik: Sequence[dict], mode: str = MODE_TERKOREKSI) -> ModelOutput:
    """titik: list dict berisi kv_set, kv_ukur, mas, dosis_ugy, fdd_cm."""
    kv_set = [t["kv_set"] for t in titik]
    kv_ukur = [t["kv_ukur"] for t in titik]
    out = [output_per_mas_100cm(t["dosis_ugy"], t["mas"], t.get("fdd_cm") or JARAK_ACUAN_CM) for t in titik]
    if mode == MODE_TERKOREKSI:
        return ModelOutput(mode, fit_pangkat(kv_ukur, out), fit_linear(kv_set, kv_ukur))
    if mode == MODE_NOMINAL:
        return ModelOutput(mode, fit_pangkat(kv_set, out), None)
    raise KalkulasiError(f"Mode tidak dikenal: {mode}")


@dataclass
class HasilDosis:
    kv_set: float
    kv_efektif: float
    mas: float
    ffd_cm: float
    tebal_pasien_cm: float
    fsd_cm: float
    output_ugy_per_mas: float
    inak_ugy: float
    inak_mgy: float
    bsf: float
    esak_mgy: float
    peringatan: list

    def dict(self):
        return asdict(self)


def hitung_dosis(model: ModelOutput, kv_set: float, mas: float, ffd_cm: float,
                 tebal_pasien_cm: float, bsf: float = BSF_DEFAULT) -> HasilDosis:
    if kv_set is None or kv_set <= 0:
        raise KalkulasiError("kV harus lebih dari 0.")
    if mas is None or mas <= 0:
        raise KalkulasiError("mAs harus lebih dari 0.")
    if tebal_pasien_cm is None or tebal_pasien_cm < 0:
        raise KalkulasiError("Tebal pasien tidak boleh negatif.")
    if bsf is None or bsf < 1:
        raise KalkulasiError("BSF minimal 1,0.")
    fsd = ffd_cm - tebal_pasien_cm
    if fsd <= 0:
        raise KalkulasiError("FFD harus lebih besar dari tebal pasien (FSD > 0).")

    peringatan = []
    kv_eff = model.kv_efektif(kv_set)
    f = model.fit_output
    if kv_eff < f.x_min or kv_eff > f.x_max:
        peringatan.append(
            f"kV {kv_eff:.1f} berada di luar rentang data uji ({f.x_min:.0f}-{f.x_max:.0f} kV); hasil merupakan ekstrapolasi."
        )
    if f.r2 < 0.98:
        peringatan.append(f"R² fit output {f.r2:.3f} < 0,98; periksa kembali data akurasi tegangan.")

    out = model.output(kv_set)
    inak = out * mas * (JARAK_ACUAN_CM / fsd) ** 2
    esak_ugy = inak * bsf
    return HasilDosis(
        kv_set=kv_set, kv_efektif=kv_eff, mas=mas, ffd_cm=ffd_cm, tebal_pasien_cm=tebal_pasien_cm,
        fsd_cm=fsd, output_ugy_per_mas=out, inak_ugy=inak, inak_mgy=inak / 1000.0,
        bsf=bsf, esak_mgy=esak_ugy / 1000.0, peringatan=peringatan,
    )
