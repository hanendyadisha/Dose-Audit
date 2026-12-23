// Membaca form Excel DRL di browser dengan SheetJS (window.XLSX). Padanan app/excel_form.py:baca_form.
import { BATAS_KV, deviasiKv } from "./kalkulasi.js";

const BARIS_DATA = 6;
const KOL_PESAWAT = ["kode", "jenis", "merek", "model", "noSeriTabung", "tahunPembuatan", "ruangan", "noIzin",
  "tglUjiKesesuaian", "filtrasiTotal", "status"];
const KOL_AKURASI = ["kodePesawat", "tanggal", "fddCm", "kvSet", "mas", "kvUkur", "dosisUgy", "waktuMs", "hvlMmal", "alatUkur"];
const HURUF = "ABCDEFGHIJKLMNOP";

const teks = v => (v === undefined || v === null || String(v).trim() === "") ? null : String(v).trim();

function angka(v) {
  if (v === undefined || v === null || (typeof v === "string" && !v.trim())) return null;
  if (typeof v === "number") return v;
  let s = String(v).trim().replace(/\s/g, "");
  if (s.includes(",") && !s.includes(".")) s = s.replace(",", ".");
  const n = Number(s);
  if (Number.isNaN(n)) throw new Error("bukan angka");
  return n;
}

const pad = n => String(n).padStart(2, "0");
const isoLokal = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

function tanggal(v) {
  if (v === undefined || v === null || v === "") return null;
  if (v instanceof Date) return isoLokal(v);
  if (typeof v === "number") { // serial Excel
    const d = window.XLSX.SSF.parse_date_code(v);
    return `${d.y}-${pad(d.m)}-${pad(d.d)}`;
  }
  const s = String(v).trim();
  let m = s.match(/^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/);
  if (m) return `${m[3]}-${pad(+m[2])}-${pad(+m[1])}`;
  m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (m) return `${m[1]}-${pad(+m[2])}-${pad(+m[3])}`;
  throw new Error("bukan tanggal");
}

function nilai(ws, alamat) {
  const c = ws[alamat];
  return c ? c.v : null;
}

function baris(ws, jumlahKolom) {
  const ref = ws["!ref"];
  if (!ref) return [];
  const akhir = window.XLSX.utils.decode_range(ref).e.r + 1;
  const hasil = [];
  for (let r = BARIS_DATA; r <= akhir; r++) {
    const vals = [];
    for (let c = 0; c < jumlahKolom; c++) vals.push(nilai(ws, HURUF[c] + r));
    if (vals.every(v => teks(v) === null)) continue;
    hasil.push({ r, vals });
  }
  return hasil;
}

export function bacaForm(arrayBuffer, kodeRsValid, jenisValid, batas = BATAS_KV) {
  const h = { rsKode: null, pengisi: null, tanggalIsi: null, pesawat: [], titik: [], errors: [], warnings: [] };
  let wb;
  try {
    wb = window.XLSX.read(arrayBuffer, { type: "array", cellDates: true });
  } catch (e) {
    h.errors.push("File tidak dapat dibaca. Pastikan formatnya .xlsx dari template platform.");
    return h;
  }
  for (const nama of ["Identitas", "Pesawat", "Akurasi_Tegangan"]) {
    if (!wb.Sheets[nama]) h.errors.push(`Sheet '${nama}' tidak ditemukan. Gunakan template terbaru.`);
  }
  if (h.errors.length) return h;

  const idn = wb.Sheets.Identitas;
  h.rsKode = teks(nilai(idn, "B3"));
  h.pengisi = teks(nilai(idn, "B4"));
  try { h.tanggalIsi = tanggal(nilai(idn, "B6")); } catch { h.errors.push("Identitas!B6: format tanggal pengisian tidak dikenali."); }
  if (!h.rsKode) h.errors.push("Identitas!B3: Kode Rumah Sakit belum diisi.");
  else if (!kodeRsValid.has(h.rsKode)) h.errors.push(`Identitas!B3: Kode RS '${h.rsKode}' tidak terdaftar.`);
  if (!h.pengisi) h.errors.push("Identitas!B4: Nama pengisi belum diisi.");

  // Pesawat
  const terlihat = new Set();
  for (const { r, vals } of baris(wb.Sheets.Pesawat, KOL_PESAWAT.length)) {
    const rec = Object.fromEntries(KOL_PESAWAT.map((k, i) => [k, vals[i]]));
    const lok = `Pesawat baris ${r}`;
    const kode = teks(rec.kode);
    if (kode && kode.toUpperCase().startsWith("CONTOH")) continue;
    if (!kode) { h.errors.push(`${lok}: Kode Pesawat wajib diisi.`); continue; }
    if (terlihat.has(kode)) { h.errors.push(`${lok}: Kode Pesawat '${kode}' ganda.`); continue; }
    terlihat.add(kode);
    const p = { kode, jenis: teks(rec.jenis), merek: teks(rec.merek), model: teks(rec.model),
      noSeriTabung: teks(rec.noSeriTabung), ruangan: teks(rec.ruangan), noIzin: teks(rec.noIzin),
      status: teks(rec.status) || "Aktif" };
    if (!jenisValid.includes(p.jenis)) h.errors.push(`${lok}: Jenis Pesawat '${p.jenis || ""}' tidak sesuai daftar.`);
    if (!p.merek) h.errors.push(`${lok}: Merek wajib diisi.`);
    if (!["Aktif", "Tidak Aktif"].includes(p.status)) h.errors.push(`${lok}: Status harus 'Aktif' atau 'Tidak Aktif'.`);
    try { const t = angka(rec.tahunPembuatan); p.tahunPembuatan = t === null ? null : Math.trunc(t); }
    catch { h.errors.push(`${lok}: Tahun pembuatan harus angka.`); }
    try { p.filtrasiTotal = angka(rec.filtrasiTotal); } catch { h.errors.push(`${lok}: Filtrasi total harus angka.`); }
    try { p.tglUjiKesesuaian = tanggal(rec.tglUjiKesesuaian); } catch { h.errors.push(`${lok}: Tanggal uji kesesuaian tidak dikenali.`); }
    h.pesawat.push(p);
  }

  // Akurasi tegangan
  const wajib = [["fddCm", "Jarak fokus-detektor", true], ["kvSet", "kV set", true], ["mas", "mAs", true],
    ["kvUkur", "kV ukur", true], ["dosisUgy", "Dosis", true], ["waktuMs", "Waktu", false], ["hvlMmal", "HVL", false]];
  for (const { r, vals } of baris(wb.Sheets.Akurasi_Tegangan, KOL_AKURASI.length)) {
    const rec = Object.fromEntries(KOL_AKURASI.map((k, i) => [k, vals[i]]));
    const lok = `Akurasi_Tegangan baris ${r}`;
    const kode = teks(rec.kodePesawat);
    if (kode && kode.toUpperCase().startsWith("CONTOH")) continue;
    if (!kode) { h.errors.push(`${lok}: Kode Pesawat wajib diisi.`); continue; }
    const t = { kodePesawat: kode, baris: r, alatUkur: teks(rec.alatUkur) };
    try {
      t.tanggal = tanggal(rec.tanggal);
      if (!t.tanggal) h.errors.push(`${lok}: Tanggal uji wajib diisi.`);
    } catch { h.errors.push(`${lok}: Tanggal uji tidak dikenali.`); }
    let ok = true;
    for (const [kunci, label, harus] of wajib) {
      let v;
      try { v = angka(rec[kunci]); } catch { h.errors.push(`${lok}: ${label} harus angka.`); ok = false; continue; }
      if (v === null && harus) { h.errors.push(`${lok}: ${label} wajib diisi.`); ok = false; }
      else if (v !== null && v <= 0) { h.errors.push(`${lok}: ${label} harus lebih dari 0.`); ok = false; }
      t[kunci] = v;
    }
    if (ok) {
      if (t.kvSet < 20 || t.kvSet > 150) h.warnings.push(`${lok}: kV set ${t.kvSet} di luar rentang umum 20-150 kV.`);
      if (t.fddCm < 30 || t.fddCm > 250) h.warnings.push(`${lok}: jarak fokus-detektor ${t.fddCm} cm tidak lazim, periksa satuan (cm).`);
      const dev = deviasiKv(t.kvSet, t.kvUkur);
      if (dev > batas) h.warnings.push(`${lok}: deviasi kV ${dev.toFixed(1)}% melebihi batas ${batas}% (tidak lolos).`);
      h.titik.push(t);
    }
  }

  const grup = new Map();
  for (const t of h.titik) {
    const k = `${t.kodePesawat}|${t.tanggal}`;
    if (!grup.has(k)) grup.set(k, []);
    grup.get(k).push(t);
  }
  for (const [k, daftar] of grup) {
    const [kode, tgl] = k.split("|");
    const unik = new Set(daftar.map(t => Math.round(t.kvSet * 10)));
    if (unik.size < 2) h.errors.push(`Uji ${kode} tanggal ${tgl}: minimal 2 kV berbeda untuk fit output (disarankan ≥ 3).`);
    else if (unik.size < 3) h.warnings.push(`Uji ${kode} tanggal ${tgl}: hanya ${unik.size} kV berbeda; disarankan ≥ 3.`);
  }
  if (!h.pesawat.length && !h.titik.length) h.errors.push("Form tidak berisi data pesawat maupun data akurasi tegangan.");
  return h;
}
