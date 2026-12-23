// Penyimpanan data di browser (localStorage). Data tidak dikirim ke server mana pun.
const KUNCI = "dose-audit-v1";

function kosong() {
  return { versi: 1, pesawat: {}, uji: [], riwayat: [] }; // pesawat: { "RS-001": { "RAD-01": {...} } }
}

export function muat() {
  try {
    const d = JSON.parse(localStorage.getItem(KUNCI));
    if (d && d.versi === 1) return d;
  } catch { /* abaikan, mulai kosong */ }
  return kosong();
}

export function simpan(d) {
  localStorage.setItem(KUNCI, JSON.stringify(d));
}

export function hapusSemua() {
  localStorage.removeItem(KUNCI);
}

const idBaru = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);

export function pesawatRs(d, rs) {
  return Object.values(d.pesawat[rs] || {}).sort((a, b) => a.kode.localeCompare(b.kode));
}

export function ujiPesawat(d, rs, kode) {
  return d.uji.filter(u => u.rs === rs && u.pesawat === kode).sort((a, b) => b.tanggal.localeCompare(a.tanggal));
}

/** Simpan hasil baca form. Atomik: bila ada error, tidak ada yang disimpan. */
export function impor(d, hasil, namaFile, rsHalaman) {
  const errors = [...hasil.errors];
  if (rsHalaman && hasil.rsKode && hasil.rsKode !== rsHalaman) {
    errors.push(`Form berisi Kode RS ${hasil.rsKode}, sedangkan Anda mengunggah di halaman ${rsHalaman}.`);
  }
  const r = { pesawatBaru: 0, pesawatDiperbarui: 0, ujiBaru: 0, ujiDiganti: 0, titik: 0,
    warnings: [...hasil.warnings], errors };
  const salinan = JSON.parse(JSON.stringify(d));
  if (!errors.length) {
    const rs = hasil.rsKode;
    salinan.pesawat[rs] = salinan.pesawat[rs] || {};
    const peta = salinan.pesawat[rs];
    for (const p of hasil.pesawat) {
      if (peta[p.kode]) r.pesawatDiperbarui++; else r.pesawatBaru++;
      peta[p.kode] = { ...(peta[p.kode] || {}), ...p };
    }
    const grup = new Map();
    for (const t of hasil.titik) {
      const k = `${t.kodePesawat}|${t.tanggal}`;
      if (!grup.has(k)) grup.set(k, []);
      grup.get(k).push(t);
    }
    for (const [k, daftar] of grup) {
      const [kode, tgl] = k.split("|");
      if (!peta[kode]) {
        errors.push(`Akurasi_Tegangan: Kode Pesawat '${kode}' belum terdaftar di sheet Pesawat maupun data ${rs}.`);
        continue;
      }
      const lama = salinan.uji.findIndex(u => u.rs === rs && u.pesawat === kode && u.tanggal === tgl);
      if (lama >= 0) {
        salinan.uji.splice(lama, 1);
        r.ujiDiganti++;
        r.warnings.push(`Uji ${kode} tanggal ${tgl} sudah ada dan diganti data baru.`);
      } else r.ujiBaru++;
      salinan.uji.push({
        id: idBaru(), rs, pesawat: kode, tanggal: tgl,
        alatUkur: (daftar.find(t => t.alatUkur) || {}).alatUkur || null,
        titik: daftar.map(t => ({ kvSet: t.kvSet, mas: t.mas, kvUkur: t.kvUkur, dosisUgy: t.dosisUgy,
          fddCm: t.fddCm, waktuMs: t.waktuMs, hvlMmal: t.hvlMmal })).sort((a, b) => a.kvSet - b.kvSet),
      });
      r.titik += daftar.length;
    }
  }
  const log = { waktu: new Date().toISOString(), rs: hasil.rsKode || rsHalaman, file: namaFile,
    pengisi: hasil.pengisi, status: errors.length ? "DITOLAK" : "BERHASIL" };
  if (errors.length) {
    for (const k of ["pesawatBaru", "pesawatDiperbarui", "ujiBaru", "ujiDiganti", "titik"]) r[k] = 0;
    d.riwayat.unshift({ ...log, detail: errors.slice(0, 50) });
    simpan(d);
    return { r, data: d };
  }
  salinan.riwayat.unshift({ ...log, detail: [`pesawat baru ${r.pesawatBaru}, diperbarui ${r.pesawatDiperbarui}, uji baru ${r.ujiBaru}, diganti ${r.ujiDiganti}, titik ${r.titik}`] });
  simpan(salinan);
  return { r, data: salinan };
}

export function hapusUji(d, id) {
  d.uji = d.uji.filter(u => u.id !== id);
  simpan(d);
}

export function dataDemo(d) {
  const rs = "RS-001";
  d.pesawat[rs] = d.pesawat[rs] || {};
  d.pesawat[rs]["DEMO-RAD-01"] = { kode: "DEMO-RAD-01", jenis: "Radiografi Umum Terpasang Tetap", merek: "Merek Demo",
    model: "Model X", ruangan: "Radiologi 1", tahunPembuatan: 2018, filtrasiTotal: 2.8, status: "Aktif",
    tglUjiKesesuaian: "2025-03-14" };
  if (!d.uji.some(u => u.rs === rs && u.pesawat === "DEMO-RAD-01" && u.tanggal === "2025-03-14")) {
    const data = [[50, 51.3, 220], [60, 61.0, 318], [70, 71.2, 455], [80, 81.5, 600], [90, 91.1, 770], [100, 101.8, 955], [110, 111.2, 1160]];
    d.uji.push({ id: idBaru(), rs, pesawat: "DEMO-RAD-01", tanggal: "2025-03-14", alatUkur: "Multimeter demo",
      titik: data.map(([s, u, dz]) => ({ kvSet: s, mas: 10, kvUkur: u, dosisUgy: dz, fddCm: 100 })) });
  }
  simpan(d);
}

export function eksporJson(d) {
  return new Blob([JSON.stringify(d, null, 1)], { type: "application/json" });
}

export function imporJson(teks) {
  const d = JSON.parse(teks);
  if (!d || d.versi !== 1 || typeof d.pesawat !== "object" || !Array.isArray(d.uji)) {
    throw new Error("File cadangan tidak dikenali.");
  }
  d.riwayat = d.riwayat || [];
  simpan(d);
  return d;
}
