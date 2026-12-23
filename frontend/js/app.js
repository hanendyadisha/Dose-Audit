// Aplikasi satu halaman (hash routing) untuk GitHub Pages.
import * as K from "./kalkulasi.js";
import { bacaForm } from "./excel.js";
import * as S from "./store.js";

const el = document.getElementById("app");
let REF = { rumah_sakit: [], jenis_pesawat: [] };
let data = S.muat();
let grafik = [];

// ------------------------------------------------------------------ util
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const angka = (v, d = 2) => (v === null || v === undefined || Number.isNaN(v)) ? "-"
  : Number(v).toLocaleString("id-ID", { minimumFractionDigits: d, maximumFractionDigits: d });
const tgl = iso => { if (!iso) return "-"; const [y, m, d] = iso.split("-"); return `${d}/${m}/${y}`; };
const rsByKode = kode => REF.rumah_sakit.find(r => r.kode === kode);
const enc = encodeURIComponent;

function deviasiMaks(u) { return Math.max(...u.titik.map(t => K.deviasiKv(t.kvSet, t.kvUkur))); }
function lencana(u) {
  const d = deviasiMaks(u);
  return `${angka(d, 1)}% ${d <= K.BATAS_KV ? '<span class="pill pill-lolos">Lolos</span>' : '<span class="pill pill-gagal">Tidak lolos</span>'}`;
}
// status RS dari uji terakhir tiap pesawat
function statusRs(kode) {
  const daftar = S.pesawatRs(data, kode);
  const terakhir = daftar.map(p => S.ujiPesawat(data, kode, p.kode)[0]).filter(Boolean);
  const gagal = terakhir.filter(u => deviasiMaks(u) > K.BATAS_KV).length;
  const tglTerakhir = terakhir.map(u => u.tanggal).sort().pop() || null;
  let status = "belum";
  if (terakhir.length) status = gagal ? "gagal" : "lolos";
  return { pesawat: daftar.length, gagal, tglTerakhir, status };
}
const PILL = { lolos: '<span class="pill pill-lolos">Lolos</span>', gagal: '<span class="pill pill-gagal">Tidak lolos</span>',
  belum: '<span class="pill pill-netral">Belum ada uji</span>' };
function hapusGrafik() { grafik.forEach(c => c.destroy()); grafik = []; }
function unduh(blob, nama) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = nama; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

// ------------------------------------------------------------------ halaman: pilih RS
let filterRs = "semua";
function halamanIndex() {
  const st = Object.fromEntries(REF.rumah_sakit.map(r => [r.kode, statusRs(r.kode)]));
  const nilai = Object.values(st);
  const rsTerisi = nilai.filter(x => x.pesawat > 0).length;
  const totPesawat = nilai.reduce((a, x) => a + x.pesawat, 0);
  const perluTl = nilai.reduce((a, x) => a + x.gagal, 0);
  const persen = REF.rumah_sakit.length ? Math.round(rsTerisi / REF.rumah_sakit.length * 100) : 0;
  const kartu = [
    ["Rumah sakit", REF.rumah_sakit.length, "Seluruh RS dalam grup"],
    ["RS sudah input", rsTerisi, `${persen}% dari total RS`],
    ["Pesawat terdaftar", totPesawat, `${data.uji.length} sesi uji akurasi tegangan`],
    ["Perlu tindak lanjut", perluTl, "Pesawat dengan deviasi kV > 10%"],
  ];
  const filter = [["semua", "Semua"], ["lolos", "Lolos"], ["perhatian", "Perlu perhatian"]];
  el.innerHTML = `
    <div class="d-flex flex-wrap align-items-end gap-3 mb-4">
      <div style="flex: 1 1 320px">
        <p class="alis">Langkah 1</p>
        <h1 class="judul">Pilih rumah sakit</h1>
        <p class="sub">Pantau data pesawat sinar-X dan hasil uji akurasi tegangan di ${REF.rumah_sakit.length} rumah sakit grup.</p>
      </div>
      <label class="cari">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#5B6E74" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
        <span class="sr">Cari rumah sakit</span>
        <input id="cari" placeholder="Cari kode, nama, atau kota…">
      </label>
    </div>
    <div class="statistik mb-4">${kartu.map(([l, n, c]) => `
      <div class="card stat"><span class="stat-label">${l}</span><span class="stat-nilai">${n}</span><span class="stat-catatan">${c}</span></div>`).join("")}
    </div>
    <section class="panel">
      <div class="panel-kepala">
        <h2>Daftar rumah sakit</h2>
        ${filter.map(([id, l]) => `<button type="button" class="chip" data-filter="${id}" aria-pressed="${filterRs === id}">${l}</button>`).join("")}
      </div>
      <div class="table-responsive">
        <table class="tabel" id="tabel-rs">
          <thead><tr><th>Kode</th><th>Rumah sakit</th><th>Pesawat</th><th>Uji terakhir</th><th>Status akurasi kV</th><th><span class="sr">Aksi</span></th></tr></thead>
          <tbody>${REF.rumah_sakit.map(r => { const x = st[r.kode]; return `
            <tr data-status="${x.status}">
              <td class="kode">${esc(r.kode)}</td>
              <td><div class="fw-semibold">${esc(r.nama)}</div>${r.kota ? `<div class="kecil">${esc(r.kota)}</div>` : ""}</td>
              <td class="fw-semibold">${x.pesawat}</td>
              <td>${tgl(x.tglTerakhir)}</td>
              <td>${PILL[x.status]}</td>
              <td class="text-end"><a class="btn-pilih" href="#/rs/${enc(r.kode)}">Pilih</a></td>
            </tr>`; }).join("")}
          </tbody>
        </table>
        <p class="kosong d-none" id="tanpa-hasil">Tidak ada rumah sakit yang cocok.</p>
      </div>
    </section>`;
  const terapkan = () => {
    const q = document.getElementById("cari").value.toLowerCase();
    let tampil = 0;
    el.querySelectorAll("#tabel-rs tbody tr").forEach(tr => {
      const s = tr.dataset.status;
      const cocokFilter = filterRs === "semua" || (filterRs === "lolos" ? s === "lolos" : s !== "lolos");
      const ok = cocokFilter && tr.textContent.toLowerCase().includes(q);
      tr.style.display = ok ? "" : "none";
      if (ok) tampil++;
    });
    document.getElementById("tanpa-hasil").classList.toggle("d-none", tampil > 0);
  };
  document.getElementById("cari").addEventListener("input", terapkan);
  el.querySelectorAll(".chip").forEach(b => b.addEventListener("click", () => {
    filterRs = b.dataset.filter;
    el.querySelectorAll(".chip").forEach(c => c.setAttribute("aria-pressed", String(c === b)));
    terapkan();
  }));
  terapkan();
}

// ------------------------------------------------------------------ halaman: RS
function halamanRs(kode, hasilUnggah) {
  const rs = rsByKode(kode);
  if (!rs) return halamanTidakAda();
  const daftar = S.pesawatRs(data, kode);
  const riwayat = data.riwayat.filter(x => x.rs === kode).slice(0, 10);
  el.innerHTML = `
    <nav class="small mb-2"><a href="#/">Rumah sakit</a> / ${esc(kode)}</nav>
    <p class="alis">${esc(kode)}</p>
    <h1 class="judul">${esc(rs.nama)}</h1>
    <p class="sub mb-4">${esc(rs.kota || "")}${rs.tipe ? " · Tipe " + esc(rs.tipe) : ""}${(rs.kota || rs.tipe) ? " · " : ""}${PILL[statusRs(kode).status]}</p>
    ${hasilUnggah || ""}
    <div class="row g-3 mb-4">
      <div class="col-md-6"><div class="card h-100"><div class="card-body">
        <h2 class="h6">Langkah 2 · Unduh form Excel</h2>
        <p class="small text-muted mb-3">Buka sheet <b>Identitas</b>, pilih kode <b>${esc(kode)}</b> pada sel B3, lalu isi sheet
          <b>Pesawat</b> dan <b>Akurasi_Tegangan</b>.</p>
        <a class="btn btn-outline-primary" href="assets/Form_DRL_Kosong.xlsx" download>Unduh Form_DRL.xlsx</a>
      </div></div></div>
      <div class="col-md-6"><div class="card h-100"><div class="card-body">
        <h2 class="h6">Langkah 3 · Unggah form yang sudah diisi</h2>
        <div class="d-flex gap-2"><input type="file" id="berkas" accept=".xlsx" class="form-control">
          <button id="unggah" class="btn btn-primary">Proses</button></div>
        <p class="small text-muted mt-2 mb-0">File dibaca langsung di browser ini. Bila ada kesalahan, tidak ada data yang disimpan.</p>
      </div></div></div>
    </div>
    <h2 class="h5 mb-3">Pesawat sinar-X</h2>
    ${daftar.length ? `<section class="panel"><div class="table-responsive"><table class="tabel">
      <thead><tr><th>Kode</th><th>Jenis</th><th>Merek / Model</th><th>Ruangan</th><th>Status</th>
        <th>Uji kV terakhir</th><th>Deviasi maks</th><th><span class="sr">Aksi</span></th></tr></thead><tbody>
      ${daftar.map(p => { const u = S.ujiPesawat(data, kode, p.kode)[0]; return `
        <tr><td class="kode text-nowrap">${esc(p.kode)}</td><td>${esc(p.jenis)}</td><td>${esc(p.merek)} ${esc(p.model || "")}</td>
        <td>${esc(p.ruangan || "-")}</td><td>${esc(p.status)}</td><td>${u ? tgl(u.tanggal) : "belum ada"}</td>
        <td class="text-nowrap">${u ? lencana(u) : PILL.belum}</td>
        <td class="text-end text-nowrap"><a class="btn btn-sm btn-outline-secondary" href="#/pesawat/${enc(kode)}/${enc(p.kode)}">Detail</a>
          ${u ? `<a class="btn btn-sm btn-primary" href="#/kalkulator?rs=${enc(kode)}&p=${enc(p.kode)}">Kalkulator</a>` : ""}</td></tr>`; }).join("")}
      </tbody></table></div></section>`
    : `<div class="alert alert-light border">Belum ada pesawat. Unduh form, isi sheet Pesawat, lalu unggah kembali.</div>`}
    <h2 class="h6 mt-4">Riwayat unggahan di browser ini</h2>
    <ul class="small list-unstyled">${riwayat.length ? riwayat.map(x => `
      <li>${new Date(x.waktu).toLocaleString("id-ID")} · ${esc(x.file)} · ${esc(x.pengisi || "-")} ·
      <span class="pill ${x.status === "BERHASIL" ? "pill-lolos" : "pill-gagal"}">${x.status === "BERHASIL" ? "Berhasil" : "Ditolak"}</span></li>`).join("")
      : '<li class="text-muted">Belum ada.</li>'}</ul>`;

  document.getElementById("unggah").addEventListener("click", async () => {
    const f = document.getElementById("berkas").files[0];
    if (!f) return alert("Pilih file Excel terlebih dahulu.");
    if (!f.name.toLowerCase().endsWith(".xlsx")) return alert("Format file harus .xlsx.");
    const hasil = bacaForm(await f.arrayBuffer(), new Set(REF.rumah_sakit.map(r => r.kode)), REF.jenis_pesawat);
    const { r, data: baru } = S.impor(data, hasil, f.name, kode);
    data = baru;
    const html = (r.errors.length
      ? `<div class="alert alert-danger"><h2 class="h6">Form ditolak, tidak ada data yang disimpan</h2>
          <ul class="mb-0">${r.errors.map(e => `<li>${esc(e)}</li>`).join("")}</ul></div>`
      : `<div class="alert alert-success">Data tersimpan. Pesawat baru <b>${r.pesawatBaru}</b> · diperbarui <b>${r.pesawatDiperbarui}</b> ·
          uji baru <b>${r.ujiBaru}</b> · diganti <b>${r.ujiDiganti}</b> · titik ukur <b>${r.titik}</b></div>`)
      + (r.warnings.length ? `<div class="alert alert-warning"><b>Catatan</b><ul class="mb-0">${r.warnings.map(w => `<li>${esc(w)}</li>`).join("")}</ul></div>` : "");
    halamanRs(kode, html);
    window.scrollTo(0, 0);
  });
}

// ------------------------------------------------------------------ halaman: pesawat
function halamanPesawat(rsKode, kode, ujiId) {
  const p = (data.pesawat[rsKode] || {})[kode];
  if (!p) return halamanTidakAda();
  const semua = S.ujiPesawat(data, rsKode, kode);
  const uji = semua.find(u => u.id === ujiId) || semua[0];
  let model = null, nominal = null, galat = null;
  if (uji) {
    try { model = K.bangunModel(uji.titik, K.MODE_TERKOREKSI); nominal = K.bangunModel(uji.titik, K.MODE_NOMINAL); }
    catch (e) { galat = e.message; }
  }
  const baris = (l, v) => `<dt class="col-6">${l}</dt><dd class="col-6">${v}</dd>`;
  el.innerHTML = `
    <nav class="small mb-2"><a href="#/">Rumah sakit</a> / <a href="#/rs/${enc(rsKode)}">${esc(rsKode)}</a> / ${esc(kode)}</nav>
    <p class="alis">${esc(p.jenis)}</p>
    <h1 class="judul mb-4">${esc(kode)}</h1>
    <div class="row g-3 mb-3">
      <div class="col-lg-4"><div class="card h-100"><div class="card-body small"><h2 class="h6">Identitas pesawat</h2>
        <dl class="row mb-0">${baris("Merek / model", esc(p.merek) + " " + esc(p.model || ""))}${baris("No. seri tabung", esc(p.noSeriTabung || "-"))}
        ${baris("Tahun pembuatan", esc(p.tahunPembuatan || "-"))}${baris("Ruangan", esc(p.ruangan || "-"))}${baris("No. izin", esc(p.noIzin || "-"))}
        ${baris("Uji kesesuaian", tgl(p.tglUjiKesesuaian))}${baris("Filtrasi total", angka(p.filtrasiTotal, 1) + " mmAl")}${baris("Status", esc(p.status))}</dl>
      </div></div></div>
      <div class="col-lg-8"><div class="card h-100"><div class="card-body">
        <div class="d-flex flex-wrap gap-2 align-items-center mb-2"><h2 class="h6 mb-0 me-auto">Uji akurasi tegangan</h2>
        ${uji ? `<select id="pilihUji" class="form-select form-select-sm" style="width:auto">${semua.map(u => `<option value="${u.id}" ${u.id === uji.id ? "selected" : ""}>${tgl(u.tanggal)}</option>`).join("")}</select>
          <a class="btn btn-sm btn-primary" href="#/kalkulator?rs=${enc(rsKode)}&p=${enc(kode)}&u=${uji.id}">Buka kalkulator</a>` : ""}</div>
        ${uji ? `<p class="small text-muted mb-2">Alat ukur: ${esc(uji.alatUkur || "-")} · ${uji.titik.length} titik ukur · Deviasi maks ${lencana(uji)}</p>
          <div class="table-responsive"><table class="table table-sm small mb-0"><thead class="table-light"><tr><th>kV set</th><th>kV ukur</th>
          <th>Deviasi</th><th>mAs</th><th>FDD (cm)</th><th>Dosis (µGy)</th><th>Output (µGy/mAs @100 cm)</th><th>HVL</th></tr></thead><tbody>
          ${uji.titik.map(t => { const d = K.deviasiKv(t.kvSet, t.kvUkur); return `<tr class="${d > K.BATAS_KV ? "table-danger" : ""}">
            <td>${angka(t.kvSet, 1)}</td><td>${angka(t.kvUkur, 1)}</td><td>${angka(d, 1)}%</td><td>${angka(t.mas, 1)}</td><td>${angka(t.fddCm, 0)}</td>
            <td>${angka(t.dosisUgy, 1)}</td><td>${angka(K.output100(t.dosisUgy, t.mas, t.fddCm), 2)}</td><td>${angka(t.hvlMmal, 2)}</td></tr>`; }).join("")}
          </tbody></table></div>` : '<p class="text-muted mb-0">Belum ada data uji. Isi sheet Akurasi_Tegangan pada form Excel.</p>'}
      </div></div></div>
    </div>
    ${galat ? `<div class="alert alert-warning">${esc(galat)}</div>` : ""}
    ${model ? `<div class="row g-3">
      <div class="col-lg-6"><div class="card"><div class="card-body"><h2 class="h6">kV ukur terhadap kV set</h2>
        <div class="chart-box"><canvas id="gKv"></canvas></div>
        <p class="small text-muted mt-2 mb-0">Regresi: kV aktual = ${angka(model.fitKv.slope, 4)} × kV set ${model.fitKv.intercept >= 0 ? "+" : "−"} ${angka(Math.abs(model.fitKv.intercept), 3)} (R² = ${angka(model.fitKv.r2, 4)})</p></div></div></div>
      <div class="col-lg-6"><div class="card"><div class="card-body"><h2 class="h6">Output tabung terhadap kV aktual</h2>
        <div class="chart-box"><canvas id="gOut"></canvas></div>
        <p class="small text-muted mt-2 mb-0">Fit: output = ${angka(model.fitOutput.a, 5)} × kV<sup>${angka(model.fitOutput.b, 4)}</sup> (R² = ${angka(model.fitOutput.r2, 4)}).
          Fit terhadap kV set: ${angka(nominal.fitOutput.a, 5)} × kV<sup>${angka(nominal.fitOutput.b, 4)}</sup>.</p></div></div></div>
    </div>` : ""}
    ${uji ? `<button id="hapusUji" class="btn btn-sm btn-outline-danger mt-3">Hapus sesi uji ini</button>` : ""}`;

  if (uji) {
    document.getElementById("pilihUji").addEventListener("change", e => { location.hash = `#/pesawat/${enc(rsKode)}/${enc(kode)}?u=${e.target.value}`; });
    document.getElementById("hapusUji").addEventListener("click", () => {
      if (!confirm(`Hapus data uji tanggal ${tgl(uji.tanggal)}? Tindakan ini tidak bisa dibatalkan.`)) return;
      S.hapusUji(data, uji.id); halamanPesawat(rsKode, kode);
    });
  }
  if (model && window.Chart) {
    Chart.defaults.animation.duration = 300;
    const sumbu = (x, y) => ({ x: { type: "linear", title: { display: true, text: x } }, y: { title: { display: true, text: y } } });
    const kvs = uji.titik.map(t => t.kvSet);
    const f = model.fitOutput;
    const kurva = Array.from({ length: 41 }, (_, i) => { const x = f.xMin + (f.xMax - f.xMin) * i / 40; return { x, y: f.f(x) }; });
    grafik.push(new Chart(document.getElementById("gKv"), { type: "scatter", data: { datasets: [
      { label: "Titik ukur", data: uji.titik.map(t => ({ x: t.kvSet, y: t.kvUkur })), backgroundColor: "#0E7C7B", pointRadius: 5 },
      { label: "Ideal (kV ukur = kV set)", type: "line", data: [{ x: Math.min(...kvs), y: Math.min(...kvs) }, { x: Math.max(...kvs), y: Math.max(...kvs) }],
        borderColor: "#9aa5b1", borderDash: [5, 4], pointRadius: 0 }] }, options: { maintainAspectRatio: false, scales: sumbu("kV set", "kV ukur") } }));
    grafik.push(new Chart(document.getElementById("gOut"), { type: "scatter", data: { datasets: [
      { label: "Output terukur", data: uji.titik.map(t => ({ x: t.kvUkur, y: K.output100(t.dosisUgy, t.mas, t.fddCm) })), backgroundColor: "#0E7C7B", pointRadius: 5 },
      { label: "Fit a·kV^b", type: "line", data: kurva, borderColor: "#C2410C", pointRadius: 0, borderWidth: 2 }] },
      options: { maintainAspectRatio: false, scales: sumbu("kV aktual", "µGy/mAs @100 cm") } }));
  }
}

// ------------------------------------------------------------------ halaman: kalkulator
function halamanKalkulator(q) {
  const rs = q.get("rs") || "";
  const daftarP = rs ? S.pesawatRs(data, rs) : [];
  const pk = daftarP.some(p => p.kode === q.get("p")) ? q.get("p") : "";
  const daftarU = pk ? S.ujiPesawat(data, rs, pk) : [];
  const uji = daftarU.find(u => u.id === q.get("u")) || daftarU[0];
  const num = (n, d) => { const v = q.get(n); if (v === null || v === "") return d; const x = Number(v.replace(",", ".")); return Number.isNaN(x) ? d : x; };
  const inp = { kv: num("kv", null), mas: num("mas", null), ffd: num("ffd", 100), tebal: num("tebal", 20), bsf: num("bsf", K.BSF_DEFAULT),
    mode: q.get("mode") === K.MODE_NOMINAL ? K.MODE_NOMINAL : K.MODE_TERKOREKSI };
  let hasil = null, galat = null;
  if (uji && inp.kv && inp.mas) {
    try { hasil = K.hitungDosis(K.bangunModel(uji.titik, inp.mode), inp.kv, inp.mas, inp.ffd, inp.tebal, inp.bsf); }
    catch (e) { galat = e.message; }
  }
  const v = x => x === null ? "" : x;
  el.innerHTML = `
    <p class="alis">Langkah 4</p>
    <h1 class="judul">Kalkulator INAK dan ESAK</h1>
    <p class="sub mb-4">Pilih pesawat dan data uji akurasi tegangannya, lalu masukkan faktor eksposi pemeriksaan.</p>
    <form id="fk" class="card mb-3"><div class="card-body"><div class="row g-3">
      <div class="col-md-4"><label class="form-label small">Rumah sakit</label><select name="rs" class="form-select">
        <option value="">Pilih rumah sakit…</option>${REF.rumah_sakit.map(r => `<option value="${esc(r.kode)}" ${r.kode === rs ? "selected" : ""}>${esc(r.kode)} · ${esc(r.nama)}</option>`).join("")}</select></div>
      <div class="col-md-4"><label class="form-label small">Pesawat</label><select name="p" class="form-select" ${rs ? "" : "disabled"}>
        <option value="">Pilih pesawat…</option>${daftarP.map(p => { const ada = S.ujiPesawat(data, rs, p.kode).length; return `<option value="${esc(p.kode)}" ${p.kode === pk ? "selected" : ""} ${ada ? "" : "disabled"}>${esc(p.kode)} · ${esc(p.jenis)}${ada ? "" : " (belum ada uji)"}</option>`; }).join("")}</select></div>
      <div class="col-md-4"><label class="form-label small">Data akurasi tegangan (tanggal uji)</label><select name="u" class="form-select" ${pk ? "" : "disabled"}>
        ${daftarU.map(u => `<option value="${u.id}" ${uji && u.id === uji.id ? "selected" : ""}>${tgl(u.tanggal)} · deviasi maks ${angka(deviasiMaks(u), 1)}%</option>`).join("")}</select></div>
    </div>
    ${uji ? `<hr><div class="row g-3">
      <div class="col-6 col-md-2"><label class="form-label small">kV (set di panel)</label><input name="kv" class="form-control" inputmode="decimal" value="${v(inp.kv)}" required></div>
      <div class="col-6 col-md-2"><label class="form-label small">mAs</label><input name="mas" class="form-control" inputmode="decimal" value="${v(inp.mas)}" required></div>
      <div class="col-6 col-md-2"><label class="form-label small">FFD (cm)</label><input name="ffd" class="form-control" inputmode="decimal" value="${inp.ffd}"></div>
      <div class="col-6 col-md-2"><label class="form-label small">Tebal pasien (cm)</label><input name="tebal" class="form-control" inputmode="decimal" value="${inp.tebal}"></div>
      <div class="col-6 col-md-2"><label class="form-label small">BSF</label><input name="bsf" class="form-control" inputmode="decimal" value="${inp.bsf}"></div>
      <div class="col-6 col-md-2"><label class="form-label small">Basis kV</label><select name="mode" class="form-select">
        <option value="terkoreksi" ${inp.mode === "terkoreksi" ? "selected" : ""}>Terkoreksi</option>
        <option value="nominal" ${inp.mode === "nominal" ? "selected" : ""}>Nominal</option></select></div>
    </div><button class="btn btn-primary mt-3">Hitung</button>
    ${deviasiMaks(uji) > K.BATAS_KV ? `<div class="alert alert-warning small mt-3 mb-0">Pesawat ini <b>tidak lolos</b> uji akurasi tegangan (deviasi maks ${angka(deviasiMaks(uji), 1)}%). Mode terkoreksi tetap menghitung dengan kV aktual, tetapi pesawat perlu ditindaklanjuti.</div>` : ""}` : ""}
    </div></form>
    ${galat ? `<div class="alert alert-danger">${esc(galat)}</div>` : ""}
    ${hasil ? `<div class="row g-3">
      <div class="col-md-6"><div class="card border-primary"><div class="card-body"><div class="text-muted small">INAK (Incident Air Kerma)</div><div class="hasil-angka">${angka(hasil.inakMgy, 3)} mGy</div></div></div></div>
      <div class="col-md-6"><div class="card border-primary"><div class="card-body"><div class="text-muted small">ESAK (Entrance Surface Air Kerma)</div><div class="hasil-angka">${angka(hasil.esakMgy, 3)} mGy</div></div></div></div>
    </div>
    <div class="card mt-3"><div class="card-body small"><h2 class="h6">Rincian perhitungan</h2><table class="table table-sm mb-2">
      <tr><td>kV set → kV efektif</td><td>${angka(hasil.kvSet, 1)} → ${angka(hasil.kvEfektif, 2)} kV</td></tr>
      <tr><td>Output tabung @100 cm</td><td>${angka(hasil.outputUgyPerMas, 3)} µGy/mAs</td></tr>
      <tr><td>FSD = FFD − tebal pasien</td><td>${angka(hasil.ffdCm, 1)} − ${angka(hasil.tebalCm, 1)} = ${angka(hasil.fsdCm, 1)} cm</td></tr>
      <tr><td>INAK = output × mAs × (100/FSD)²</td><td>${angka(hasil.outputUgyPerMas, 3)} × ${angka(hasil.mas, 2)} × (100/${angka(hasil.fsdCm, 1)})² = ${angka(hasil.inakUgy, 1)} µGy</td></tr>
      <tr><td>ESAK = INAK × BSF</td><td>${angka(hasil.inakMgy, 3)} × ${angka(hasil.bsf, 2)} = ${angka(hasil.esakMgy, 3)} mGy</td></tr></table>
      ${hasil.peringatan.map(w => `<div class="alert alert-warning py-1 px-2 mb-1">${esc(w)}</div>`).join("")}</div></div>` : ""}`;

  const form = document.getElementById("fk");
  const kirim = (reset = []) => {
    const fd = new FormData(form);
    reset.forEach(k => fd.delete(k));
    const p = new URLSearchParams();
    for (const [k, val] of fd) if (val !== "") p.set(k, val);
    location.hash = "#/kalkulator?" + p.toString();
  };
  form.rs.addEventListener("change", () => kirim(["p", "u"]));
  if (form.p) form.p.addEventListener("change", () => kirim(["u"]));
  if (form.u) form.u.addEventListener("change", () => kirim());
  form.addEventListener("submit", e => { e.preventDefault(); kirim(); });
}

// ------------------------------------------------------------------ halaman: data & cadangan
function halamanData() {
  el.innerHTML = `
    <h1 class="judul mb-3">Data di browser ini</h1>
    <div class="alert alert-info small">Versi GitHub Pages menyimpan data di <b>browser perangkat ini</b> (localStorage). Data tidak
      terkirim ke server dan tidak tersinkron antar-komputer atau antar-RS. Gunakan cadangan JSON untuk memindahkan data,
      atau gunakan versi server (Flask) bila data 41 RS perlu terkumpul di satu tempat.</div>
    <div class="d-flex flex-wrap gap-2">
      <button id="ekspor" class="btn btn-outline-primary">Unduh cadangan (.json)</button>
      <label class="btn btn-outline-primary mb-0">Pulihkan dari cadangan<input type="file" id="impor" accept=".json" hidden></label>
      <button id="demo" class="btn btn-outline-secondary">Isi data demo (RS-001)</button>
      <button id="hapus" class="btn btn-outline-danger">Hapus semua data</button>
    </div>
    <p class="small text-muted mt-3">Isi saat ini: ${Object.values(data.pesawat).reduce((s, p) => s + Object.keys(p).length, 0)} pesawat,
      ${data.uji.length} sesi uji, ${data.riwayat.length} catatan unggahan.</p>`;
  document.getElementById("ekspor").onclick = () => unduh(S.eksporJson(data), `cadangan_dose_audit_${new Date().toISOString().slice(0, 10)}.json`);
  document.getElementById("impor").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    if (!confirm("Data di browser ini akan diganti isi file cadangan. Lanjutkan?")) return;
    try { data = S.imporJson(await f.text()); alert("Data dipulihkan."); halamanData(); } catch (err) { alert(err.message); }
  };
  document.getElementById("demo").onclick = () => { S.dataDemo(data); location.hash = "#/pesawat/RS-001/DEMO-RAD-01"; };
  document.getElementById("hapus").onclick = () => {
    if (!confirm("Hapus semua data pesawat dan uji di browser ini? Tindakan ini tidak bisa dibatalkan.")) return;
    S.hapusSemua(); data = S.muat(); halamanData();
  };
}

function halamanTidakAda() {
  el.innerHTML = `<div class="alert alert-light border">Halaman atau data tidak ditemukan. <a href="#/">Kembali ke daftar rumah sakit</a>.</div>`;
}

// ------------------------------------------------------------------ router
function rute() {
  hapusGrafik();
  const [jalur, qs] = (location.hash.slice(1) || "/").split("?");
  const q = new URLSearchParams(qs || "");
  const b = jalur.split("/").filter(Boolean).map(decodeURIComponent);
  const menuAktif = ["kalkulator", "data"].includes(b[0]) ? b[0] : "";
  document.querySelectorAll(".menu a[data-menu]").forEach(a => {
    const aktif = a.dataset.menu === menuAktif;
    a.classList.toggle("aktif", aktif);
    if (aktif) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (!b.length) return halamanIndex();
  if (b[0] === "rs" && b[1]) return halamanRs(b[1]);
  if (b[0] === "pesawat" && b[2]) return halamanPesawat(b[1], b[2], q.get("u"));
  if (b[0] === "kalkulator") return halamanKalkulator(q);
  if (b[0] === "data") return halamanData();
  halamanTidakAda();
}

async function mulai() {
  try {
    REF = await (await fetch("data/rumah_sakit.json", { cache: "no-cache" })).json();
  } catch {
    el.innerHTML = '<div class="alert alert-danger">Gagal memuat data/rumah_sakit.json.</div>';
    return;
  }
  if (!window.XLSX) console.warn("SheetJS belum termuat; unggah Excel tidak akan berfungsi.");
  window.addEventListener("hashchange", rute);
  window.addEventListener("storage", () => { data = S.muat(); rute(); });
  rute();
}
mulai();
