// Perhitungan dosis di browser. Padanan app/kalkulasi.py (hasil diuji sama).
// Output tabung = Dosis/mAs x (FDD/100)^2 ; fit Y = a.kV^b ; INAK = Y.mAs.(100/FSD)^2 ; ESAK = INAK.BSF

export const BATAS_KV = 10;      // % nilai lolos uji akurasi tegangan
export const BSF_DEFAULT = 1.35; // IAEA TRS 457
export const JARAK_ACUAN = 100;  // cm
export const MODE_TERKOREKSI = "terkoreksi";
export const MODE_NOMINAL = "nominal";

export class KalkulasiError extends Error {}

export function deviasiKv(kvSet, kvUkur) {
  if (!(kvSet > 0)) throw new KalkulasiError("kV set harus lebih dari 0.");
  return Math.abs(kvSet - kvUkur) / kvSet * 100;
}

export function output100(dosisUgy, mas, fddCm = JARAK_ACUAN) {
  if (!(mas > 0)) throw new KalkulasiError("mAs harus lebih dari 0.");
  if (!(fddCm > 0)) throw new KalkulasiError("Jarak fokus-detektor harus lebih dari 0.");
  return dosisUgy / mas * (fddCm / JARAK_ACUAN) ** 2;
}

function regresi(xs, ys) {
  const n = xs.length;
  const mx = xs.reduce((s, v) => s + v, 0) / n;
  const my = ys.reduce((s, v) => s + v, 0) / n;
  let sxx = 0, sxy = 0, sst = 0;
  for (let i = 0; i < n; i++) {
    sxx += (xs[i] - mx) ** 2;
    sxy += (xs[i] - mx) * (ys[i] - my);
    sst += (ys[i] - my) ** 2;
  }
  if (sxx === 0) throw new KalkulasiError("Nilai kV harus bervariasi (minimal 2 nilai kV berbeda).");
  const slope = sxy / sxx;
  const intercept = my - slope * mx;
  let ssr = 0;
  for (let i = 0; i < n; i++) ssr += (ys[i] - (intercept + slope * xs[i])) ** 2;
  return { slope, intercept, r2: sst > 0 ? 1 - ssr / sst : 1 };
}

export function fitPangkat(xs, ys) {
  const p = xs.map((x, i) => [x, ys[i]]).filter(([x, y]) => x > 0 && y > 0);
  if (p.length < 2) throw new KalkulasiError("Fit output membutuhkan minimal 2 titik ukur dengan kV dan output > 0.");
  const r = regresi(p.map(v => Math.log(v[0])), p.map(v => Math.log(v[1])));
  const a = Math.exp(r.intercept), b = r.slope;
  const kv = p.map(v => v[0]);
  return { a, b, r2: r.r2, n: p.length, xMin: Math.min(...kv), xMax: Math.max(...kv), f: x => a * x ** b };
}

export function fitLinear(xs, ys) {
  if (xs.length < 2) throw new KalkulasiError("Regresi kV membutuhkan minimal 2 titik ukur.");
  const r = regresi(xs, ys);
  return { ...r, n: xs.length, f: x => r.slope * x + r.intercept };
}

/** titik: [{kvSet, kvUkur, mas, dosisUgy, fddCm}] */
export function bangunModel(titik, mode = MODE_TERKOREKSI) {
  const kvSet = titik.map(t => t.kvSet);
  const kvUkur = titik.map(t => t.kvUkur);
  const out = titik.map(t => output100(t.dosisUgy, t.mas, t.fddCm || JARAK_ACUAN));
  if (mode === MODE_TERKOREKSI) {
    const fitOutput = fitPangkat(kvUkur, out);
    const fitKv = fitLinear(kvSet, kvUkur);
    return { mode, fitOutput, fitKv, kvEfektif: k => fitKv.f(k), output: k => fitOutput.f(fitKv.f(k)) };
  }
  if (mode === MODE_NOMINAL) {
    const fitOutput = fitPangkat(kvSet, out);
    return { mode, fitOutput, fitKv: null, kvEfektif: k => k, output: k => fitOutput.f(k) };
  }
  throw new KalkulasiError(`Mode tidak dikenal: ${mode}`);
}

export function hitungDosis(model, kvSet, mas, ffdCm, tebalCm, bsf = BSF_DEFAULT) {
  if (!(kvSet > 0)) throw new KalkulasiError("kV harus lebih dari 0.");
  if (!(mas > 0)) throw new KalkulasiError("mAs harus lebih dari 0.");
  if (!(tebalCm >= 0)) throw new KalkulasiError("Tebal pasien tidak boleh negatif.");
  if (!(bsf >= 1)) throw new KalkulasiError("BSF minimal 1,0.");
  const fsd = ffdCm - tebalCm;
  if (!(fsd > 0)) throw new KalkulasiError("FFD harus lebih besar dari tebal pasien (FSD > 0).");

  const peringatan = [];
  const kvEff = model.kvEfektif(kvSet);
  const f = model.fitOutput;
  if (kvEff < f.xMin || kvEff > f.xMax) {
    peringatan.push(`kV ${kvEff.toFixed(1)} berada di luar rentang data uji (${f.xMin.toFixed(0)}-${f.xMax.toFixed(0)} kV); hasil merupakan ekstrapolasi.`);
  }
  if (f.r2 < 0.98) peringatan.push(`R² fit output ${f.r2.toFixed(3)} < 0,98; periksa kembali data akurasi tegangan.`);

  const out = model.output(kvSet);
  const inakUgy = out * mas * (JARAK_ACUAN / fsd) ** 2;
  return {
    kvSet, kvEfektif: kvEff, mas, ffdCm, tebalCm, fsdCm: fsd, outputUgyPerMas: out,
    inakUgy, inakMgy: inakUgy / 1000, bsf, esakMgy: inakUgy * bsf / 1000, peringatan,
  };
}
