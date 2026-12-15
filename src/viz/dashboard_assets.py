"""Static HTML/CSS/JS assets for the Moneyball Obsidian Terminal (User-Friendly Edition).

Follows ``docs/spec/ACTIVE-SPEC.md``, ``design-system/moneyball-nlp/pages/dashboard.md``,
and ``ui-craft``:
- Obsidian terminal palette (#0B0E11 / #12161C / #181D25) + Amber (#FFB020) + Emerald (#34D399) + Crimson (#F87171)
- Plain-language Indonesian labels, 1-click quick presets, active filter feedback bar, and 1-sentence player verdict
- Custom 6px dark scrollbars & aligned equal-height 3-pane 100dvh desktop workbench
- Full-screen mobile #inspector-drawer with >= 44x44px touch targets & zero horizontal overflow
- Text-First, Number-Second: bukti tidak cukup excluded, <NA> labelled, zero raw per-90 stats on main
"""

from __future__ import annotations

DASHBOARD_HTML = """<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MONEYBALL // EPL-2526 — Analisis Pemain Undervalued</title>
  <link rel="stylesheet" href="styles.css">
  <script src="vendor/plotly.min.js" defer></script>
  <script src="app.js" defer></script>
</head>
<body>
  <a class="skip-link" href="#main-content">Langsung ke konten utama</a>

  <header class="cmd-bar">
    <div class="cmd-inner">
      <div class="cmd-brand">
        <svg class="brand-icon" width="18" height="18" viewBox="0 0 28 28" fill="none" aria-hidden="true">
          <rect x="2" y="4" width="24" height="20" rx="2" stroke="currentColor" stroke-width="2"/>
          <line x1="14" y1="4" x2="14" y2="24" stroke="currentColor" stroke-width="1.75"/>
          <circle cx="14" cy="14" r="3.5" stroke="currentColor" stroke-width="1.75"/>
        </svg>
        <span class="wordmark">MONEYBALL // EPL-2526</span>
        <span class="cmd-tag">SCOUTING NLP</span>
      </div>

      <div class="cmd-search-wrap">
        <label class="sr-only" for="search-player">Cari pemain, klub, atau aspek</label>
        <svg class="search-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <circle cx="11" cy="11" r="7" stroke="currentColor" stroke-width="2"/>
          <path d="M16.5 16.5L21 21" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
        </svg>
        <input id="search-player" type="search" placeholder="Cari pemain, klub, atau aspek... (tekan /)">
        <kbd class="kbd-hint" aria-hidden="true">/</kbd>
      </div>

      <nav class="cmd-tabs" role="tablist" aria-label="Menu utama dashboard">
        <button type="button" class="tab-btn is-active" role="tab" id="tab-candidates" aria-selected="true" aria-controls="panel-candidates" data-tab="candidates">
          <span class="kbd-idx num" aria-hidden="true">1</span>
          <span>Meja Kerja</span>
        </button>
        <button type="button" class="tab-btn" role="tab" id="tab-charts" aria-selected="false" aria-controls="panel-charts" data-tab="charts">
          <span class="kbd-idx num" aria-hidden="true">2</span>
          <span>Grafik</span>
        </button>
        <button type="button" class="tab-btn" role="tab" id="tab-overhyped" aria-selected="false" aria-controls="panel-overhyped" data-tab="overhyped">
          <span class="kbd-idx num" aria-hidden="true">3</span>
          <span>Avoid List</span>
        </button>
        <button type="button" class="tab-btn" role="tab" id="tab-methodology" aria-selected="false" aria-controls="panel-methodology" data-tab="methodology">
          <span class="kbd-idx num" aria-hidden="true">4</span>
          <span>Metodologi</span>
        </button>
        <button type="button" class="tab-btn" role="tab" id="tab-edaml" aria-selected="false" aria-controls="panel-edaml" data-tab="edaml">
          <span class="kbd-idx num" aria-hidden="true">5</span>
          <span>EDA &amp; Klasifikasi</span>
        </button>
      </nav>
    </div>
  </header>

  <section class="ticker-bar" aria-label="Ringkasan data dan status gate">
    <div class="ticker-inner num">
      <div class="ticker-metrics">
        <span class="tick-item"><span class="tick-k">Sampel</span> <strong id="tick-sample">70</strong></span>
        <span class="tick-item"><span class="tick-k">Kalimat</span> <strong id="hdr-sentences">—</strong></span>
        <span class="tick-item"><span class="tick-k">Bukti Cukup</span> <strong class="val-pos" id="kpi-sufficient">—</strong></span>
        <span class="tick-item"><span class="tick-k">Dikeluarkan (&lt;10)</span> <strong id="tick-excluded">—</strong></span>
        <span class="tick-item"><span class="tick-k">Undervalued Ketat</span> <strong class="val-amber" id="kpi-undervalued">—</strong></span>
        <span class="tick-item"><span class="tick-k">Bukti Utama</span> <strong id="kpi-hit-rate">—</strong></span>
        <span class="tick-item"><span class="tick-k">Cap Numerik</span> <strong>31,6%</strong></span>
        <span class="tick-item"><span class="tick-k">Avoid List</span> <strong class="val-neg" id="kpi-overhyped">—</strong></span>
      </div>
      <div class="gate-status" role="status" aria-live="polite">
        <span class="pulse-dot" aria-hidden="true"></span>
        <span>Evaluasi NLP 136/136 selesai (VADER 52%) · Gate relevansi retrieval 0/100</span>
      </div>
    </div>
  </section>

  <main id="main-content" class="terminal-shell">
    <section class="terminal-thesis" aria-labelledby="hero-title">
      <h1 id="hero-title">Teks Mengindikasikan Kualitas · Angka Memvalidasi Performa · Harga Menunjukkan Peluang</h1>
      <p class="thesis-sub">
        Klik satu pemain untuk melihat ringkasan, profil 8 aspek, dan kutipan asli Reddit (Arctic Shift) + YouTube.
      </p>
    </section>

    <section id="panel-candidates" class="tab-panel is-active" role="tabpanel" aria-labelledby="tab-candidates">
      <div class="terminal-grid">
        <!-- LEFT PANE: USER-FRIENDLY FILTERS & QUICK PRESETS -->
        <aside class="rail-pane" aria-label="Filter dan pencarian cepat">
          <div class="pane-title-row">
            <h2>FILTER &amp; PINTASAN</h2>
            <button type="button" id="reset-filters" class="rail-reset-btn">Reset</button>
          </div>

          <div class="rail-block">
            <span class="rail-label">PINTASAN CEPAT</span>
            <div id="quick-presets" class="preset-grid" role="group" aria-label="Pintasan filter cepat">
              <button type="button" class="preset-btn is-active" data-preset="ALL">Semua Layak</button>
              <button type="button" class="preset-btn" data-preset="HIGH_TEXT_LOW_PRICE">Skor Tinggi &amp; Murah</button>
              <button type="button" class="preset-btn" data-preset="ABOVE_MEDIAN">Di Atas Median</button>
              <button type="button" class="preset-btn" data-preset="UNVALIDATED">Belum Ada Rating</button>
            </div>
          </div>

          <div class="rail-block">
            <span class="rail-label">POSISI PEMAIN</span>
            <div class="pos-grid" role="group" aria-label="Filter kelompok posisi">
              <button type="button" class="pos-btn is-active" data-pos="ALL">Semua</button>
              <button type="button" class="pos-btn" data-pos="GK">GK</button>
              <button type="button" class="pos-btn" data-pos="DEF">DEF</button>
              <button type="button" class="pos-btn" data-pos="MID">MID</button>
              <button type="button" class="pos-btn" data-pos="FWD">FWD</button>
            </div>
          </div>

          <div class="rail-block">
            <span class="rail-label">FILTER LANJUTAN</span>
            <div class="select-grid">
              <label class="sr-only" for="filter-validation">Status validasi rating</label>
              <select id="filter-validation">
                <option value="ALL">Validasi: Semua status</option>
                <option value="ABOVE">Validasi: Di atas median</option>
                <option value="BELOW">Validasi: Di bawah median</option>
                <option value="NA">Validasi: Belum ada rating (&lt;NA&gt;)</option>
              </select>

              <label class="sr-only" for="filter-evidence">Tingkat kecukupan bukti</label>
              <select id="filter-evidence">
                <option value="ELIGIBLE">Bukti: Layak tampil (≥ 10 komentar)</option>
                <option value="bukti cukup">Bukti: Cukup (≥ 30 komentar)</option>
                <option value="bukti terbatas">Bukti: Terbatas (10–29 komentar)</option>
              </select>

              <label class="sr-only" for="sort-by">Urutkan tabel</label>
              <select id="sort-by">
                <option value="tqs_desc">Urut: Skor Teks tertinggi</option>
                <option value="value_asc">Urut: Harga termurah</option>
                <option value="texts_desc">Urut: Komentar terbanyak</option>
                <option value="z_desc">Urut: Rating z-score tertinggi</option>
              </select>
            </div>
          </div>

          <div class="rail-block">
            <div class="rail-head-inline">
              <span class="rail-label">KLIK ASPEK UNTUK FILTER</span>
              <span class="rail-hint num" id="aspect-active-label">Semua</span>
            </div>
            <div id="aspect-rail" class="aspect-rail" role="group" aria-label="Filter 8 aspek NLP"></div>
          </div>
        </aside>

        <!-- CENTER PANE: SCREENER TABLE -->
        <section class="screener-pane" aria-label="Daftar pemain sampel">
          <div class="pane-title-row">
            <div class="screener-head-left">
              <h2>DAFTAR PEMAIN</h2>
              <span class="screener-count num" id="visible-count">—</span>
            </div>
            <span class="screener-rule-note">6 pemain <code>bukti tidak cukup</code> (&lt; 10 komentar) dikeluarkan (Aturan 8)</span>
          </div>

          <div id="active-filters-bar" class="active-filters-bar" aria-live="polite"></div>

          <div class="table-wrap" tabindex="0" aria-label="Tabel daftar pemain">
            <table class="data-table">
              <thead>
                <tr>
                  <th scope="col">Pemain &amp; Klub</th>
                  <th scope="col">Aspek Unggulan &amp; Teks</th>
                  <th scope="col" class="num-col"><button type="button" class="sort-hdr" data-sort-col="tqs" title="Urutkan berdasarkan Skor Kualitas Teks">Skor Teks <span class="sort-ind" id="ind-tqs">▼</span></button></th>
                  <th scope="col" class="num-col"><button type="button" class="sort-hdr" data-sort-col="value" title="Urutkan berdasarkan Harga Pasar">Harga Pasar <span class="sort-ind" id="ind-value"></span></button></th>
                  <th scope="col"><button type="button" class="sort-hdr" data-sort-col="z" title="Urutkan berdasarkan Z-Score Rating">Validasi Rating <span class="sort-ind" id="ind-z"></span></button></th>
                </tr>
              </thead>
              <tbody id="players-tbody"></tbody>
            </table>
          </div>

          <div id="players-mobile-list" class="mobile-list" aria-label="Daftar pemain versi mobile"></div>
        </section>

        <!-- RIGHT PANE: USER-FRIENDLY DOSSIER + VERDICT + SVG + QUOTES -->
        <aside id="inspector-drawer" class="dossier-pane" data-inspector-sheet="true" aria-live="polite" aria-labelledby="inspector-title">
          <div class="drawer-mobile-bar">
            <span class="cmd-tag">DETAIL PEMAIN</span>
            <button type="button" id="close-inspector" class="close-drawer-btn" aria-label="Tutup panel kutipan">
              <svg class="inline-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M18 6L6 18M6 6l12 12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
              <span>Tutup</span>
            </button>
          </div>

          <div class="dossier-head">
            <div class="dossier-kicker-row">
              <span class="dossier-kicker">DETAIL &amp; KUTIPAN ASLI</span>
              <span class="dossier-id num" id="inspector-pid">—</span>
            </div>
            <h2 id="inspector-title">Pilih pemain</h2>
            <p class="dossier-sub" id="inspector-sub">Klik satu baris pemain di tabel untuk membaca ringkasan aspek &amp; kutipannya.</p>
          </div>

          <div id="inspector-body" class="dossier-body is-empty">
            <p class="empty-copy">Belum ada pemain yang dipilih.</p>
          </div>
        </aside>
      </div>
    </section>

    <section id="panel-charts" class="tab-panel" role="tabpanel" aria-labelledby="tab-charts" hidden>
      <div class="analytics-grid">
        <article class="panel-card analytics-wide">
          <div class="pane-title-row">
            <div>
              <h2>SKOR KUALITAS TEKS VS HARGA PASAR (€ JUTA)</h2>
              <p class="screener-rule-note">Klik titik pemain mana saja untuk langsung membuka detail &amp; kutipan aslinya.</p>
            </div>
          </div>
          <div id="plotly-scatter" class="plotly-box"></div>
        </article>
        <article class="panel-card">
          <div class="pane-title-row">
            <div>
              <h2>PETA SENTIMEN 8 ASPEK × POSISI</h2>
              <p class="screener-rule-note">Rata-rata skor VADER per aspek di setiap kelompok posisi.</p>
            </div>
          </div>
          <div id="plotly-heatmap" class="plotly-box"></div>
        </article>
        <article class="panel-card">
          <div class="pane-title-row">
            <div>
              <h2>SEBARAN SUMBER (REDDIT VS YOUTUBE)</h2>
              <p class="screener-rule-note">Jumlah kalimat valid dan rata-rata sentimen per sumber.</p>
            </div>
          </div>
          <div id="plotly-sources" class="plotly-box"></div>
        </article>
      </div>
    </section>

    <section id="panel-overhyped" class="tab-panel" role="tabpanel" aria-labelledby="tab-overhyped" hidden>
      <article class="panel-card">
        <div class="pane-title-row">
          <div>
            <h2>ANALISIS SEKUNDER: AVOID LIST (OVERHYPED)</h2>
            <p class="screener-rule-note">Buzz ≥ persentil 75 dan rating tervalidasi di bawah median posisi (`rating_above_median == False`). Pemain <code>&lt;NA&gt;</code> tidak disertakan.</p>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th scope="col">Pemain &amp; Klub</th>
                <th scope="col">Pos</th>
                <th scope="col" class="num-col">Komentar (Buzz)</th>
                <th scope="col" class="num-col">Skor Teks</th>
                <th scope="col" class="num-col">Rating z-score</th>
                <th scope="col">Aspek Dominan</th>
              </tr>
            </thead>
            <tbody id="overhyped-tbody"></tbody>
          </table>
        </div>
        <div id="overhyped-mobile-list" class="mobile-list"></div>
      </article>
    </section>

    <section id="panel-methodology" class="tab-panel" role="tabpanel" aria-labelledby="tab-methodology" hidden>
      <div class="audit-grid">
        <article class="panel-card">
          <h2>ARSITEKTUR &amp; KEPATUHAN ATURAN</h2>
          <ul class="audit-list">
            <li><strong>Populasi terstruktur:</strong> 340 pemain Premier League 2025/26 (menit ≥ 900) dari FotMob; sampel terkunci 70 pemain berstrata posisi × kuartil harga (<code>seed=20252026</code>).</li>
            <li><strong>Isolasi validator:</strong> <code>metrics_numeric.parquet</code> (340×32) dipisahkan sebagai validator internal Tahap A/E; statistik per-90 mentah tidak ditampilkan di halaman utama.</li>
            <li><strong>Dual-Tier Numeric Cap:</strong> <code>texts_deduped</code> 5,9%, <code>text_analysis</code> 14,3% (≤ 20%), dan <code>player_summary</code> 6/19 = 31,6% numerik (≤ 35%).</li>
            <li><strong>Penanganan &lt;NA&gt;:</strong> 10/70 pemain sampel absen di <code>rating.json</code> FotMob dan ditandai <em>Tidak tervalidasi rating</em> (tidak diimputasi menjadi <code>False</code>).</li>
          </ul>
        </article>
        <article class="panel-card">
          <h2>KETERBATASAN &amp; STATUS GATE MANUSIA</h2>
          <ul class="audit-list">
            <li><strong>Cakupan sampel:</strong> analisis teks mencakup 70 pemain (19/20 klub; Bournemouth 0 pemain) pada satu liga (Premier League) dan satu musim (2025/26).</li>
            <li><strong>Model NLP sederhana:</strong> VADER + kamus 8 aspek mencapai akurasi sentimen 52,0% (macro-F1 0,497) dan cakupan aspek 13,6%; sarkasme dan slang masih sering salah klasifikasi.</li>
            <li><strong>Makna istilah:</strong> <em>hidden gem</em> di Premier League berarti <em>underrated</em>, bukan pemain anonim.</li>
            <li><strong>Gate manusia:</strong> evaluasi entity linking (98,0%) &amp; sentimen (52,0%) telah selesai 136/136; lembar relevansi retrieval (Reddit &amp; YouTube) masih 0/100 menunggu pelabelan tim.</li>
          </ul>
        </article>
      </div>
    </section>

    <section id="panel-edaml" class="tab-panel" role="tabpanel" aria-labelledby="tab-edaml" hidden>
      <div id="edaml-root" class="edaml-grid">
        <article class="panel-card">
          <h2>MEMUAT HASIL EDA &amp; KLASIFIKASI ML...</h2>
          <p class="screener-rule-note">Jalankan <code>python -m src.ml.classify</code> atau <code>make uas-offline</code> untuk menghasilkan <code>eda_ml_summary.json</code>.</p>
        </article>
      </div>
    </section>
  </main>

  <footer class="terminal-footer">
    <div class="footer-inner num">
      <span>Sumber: FotMob 2025/26 · Reddit (Arctic Shift) · YouTube (5 kanal whitelist)</span>
      <span>Pintasan: [/] Cari · [1-5] Tab · [↑/↓] Pilih Baris · [Esc] Tutup</span>
    </div>
  </footer>
</body>
</html>
"""

DASHBOARD_CSS = """/* Moneyball Obsidian Terminal — User-Friendly Edition */
:root {
  --font-sans: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
  --font-mono: "JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --bg-canvas: #0B0E11;
  --bg-panel: #12161C;
  --bg-elevated: #181D25;
  --ink-primary: #F1F5F9;
  --ink-muted: #94A3B8;
  --accent-amber: #FFB020;
  --ink-on-amber: #0B0E11;
  --signal-pos: #34D399;
  --signal-neg: #F87171;
  --signal-warn: #FBBF24;
  --border-hairline: #252C37;
  --border-control: #64748B;
}

*, *::before, *::after { box-sizing: border-box; }

* {
  scrollbar-width: thin;
  scrollbar-color: #334155 #0B0E11;
}
*::-webkit-scrollbar { width: 6px; height: 6px; }
*::-webkit-scrollbar-track { background: #0B0E11; }
*::-webkit-scrollbar-thumb { background: #334155; border-radius: 0; }
*::-webkit-scrollbar-thumb:hover { background: var(--accent-amber); }

html, body {
  margin: 0;
  padding: 0;
  max-width: 100%;
  overflow-x: hidden;
  background: var(--bg-canvas);
  color: var(--ink-primary);
  font-family: var(--font-sans);
  font-size: 14px;
  line-height: 1.48;
  -webkit-font-smoothing: antialiased;
}

.num, .mono {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  border: 0;
}

.skip-link {
  position: absolute;
  left: -9999px;
  top: 0;
  background: var(--accent-amber);
  color: var(--ink-on-amber);
  padding: 12px 16px;
  font-weight: 700;
  z-index: 200;
}
.skip-link:focus { left: 12px; top: 12px; }

:focus-visible {
  outline: 2px solid var(--accent-amber);
  outline-offset: 2px;
}

/* Command Bar */
.cmd-bar {
  background: var(--bg-panel);
  border-bottom: 1px solid var(--border-hairline);
}
.cmd-inner {
  max-width: 1600px;
  margin: 0 auto;
  padding: 8px 16px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.cmd-brand { display: flex; align-items: center; gap: 8px; }
.brand-icon { color: var(--accent-amber); flex-shrink: 0; }
.wordmark {
  font-family: var(--font-mono);
  font-weight: 700;
  font-size: clamp(0.95rem, 1.2vw, 1.05rem);
  letter-spacing: 0.04em;
  color: var(--ink-primary);
}
.cmd-tag {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--accent-amber);
  border: 1px solid var(--border-hairline);
  background: var(--bg-elevated);
  padding: 2px 7px;
  border-radius: 2px;
}

.cmd-search-wrap {
  flex: 1 1 320px;
  max-width: 480px;
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-control);
  border-radius: 3px;
  padding: 0 10px;
  min-height: 44px;
}
.cmd-search-wrap:focus-within { border-color: var(--accent-amber); }
.search-icon { color: var(--accent-amber); flex-shrink: 0; }
.cmd-search-wrap input {
  width: 100%;
  min-height: 44px;
  border: 0;
  background: transparent;
  color: var(--ink-primary);
  font-family: var(--font-sans);
  font-size: 0.875rem;
  outline: none;
}
.cmd-search-wrap input::placeholder { color: var(--ink-muted); }
.kbd-hint {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--ink-muted);
  border: 1px solid var(--border-hairline);
  padding: 2px 6px;
  border-radius: 2px;
}

.cmd-tabs { display: flex; flex-wrap: wrap; gap: 6px; }
.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 44px;
  padding: 6px 12px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: var(--bg-elevated);
  color: var(--ink-muted);
  font-family: var(--font-sans);
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
}
.tab-btn:hover { color: var(--ink-primary); border-color: var(--ink-primary); }
.tab-btn.is-active {
  background: var(--accent-amber);
  color: var(--ink-on-amber);
  border-color: var(--accent-amber);
  font-weight: 700;
}
.kbd-idx { opacity: 0.85; font-size: 0.72rem; }

/* Ticker Bar */
.ticker-bar {
  background: var(--bg-canvas);
  border-bottom: 1px solid var(--border-hairline);
}
.ticker-inner {
  max-width: 1600px;
  margin: 0 auto;
  padding: 6px 16px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 0.77rem;
}
.ticker-metrics { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }
.tick-item { display: inline-flex; gap: 5px; align-items: baseline; }
.tick-k { color: var(--ink-muted); }
.val-pos { color: var(--signal-pos); }
.val-neg { color: var(--signal-neg); }
.val-amber { color: var(--accent-amber); }

.gate-status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--signal-warn);
  font-weight: 600;
}
.pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--signal-warn);
  flex-shrink: 0;
}

/* Shell & Thesis */
.terminal-shell {
  max-width: 1600px;
  margin: 0 auto;
  padding: 12px 16px 32px 16px;
}
.terminal-thesis {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 20px;
  padding-bottom: 8px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--border-hairline);
}
h1 {
  margin: 0;
  font-size: clamp(1.05rem, 1.55vw, 1.32rem);
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--ink-primary);
}
h2 {
  margin: 0;
  font-family: var(--font-mono);
  font-size: clamp(0.8rem, 0.95vw, 0.9rem);
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--accent-amber);
}
.thesis-sub { margin: 0; font-size: 0.82rem; color: var(--ink-muted); }

/* 3-Pane Workbench */
.terminal-grid {
  display: grid;
  grid-template-columns: 280px minmax(0, 1.35fr) 430px;
  gap: 10px;
  align-items: stretch;
}
.rail-pane, .screener-pane, .dossier-pane, .panel-card {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: 3px;
  padding: 12px;
  min-width: 0;
}
.pane-title-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding-bottom: 8px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--border-hairline);
}

/* Left Rail */
.rail-reset-btn {
  min-height: 44px;
  min-width: 56px;
  padding: 4px 10px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: var(--bg-elevated);
  color: var(--ink-primary);
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}
.rail-reset-btn:hover { border-color: var(--accent-amber); color: var(--accent-amber); }

.rail-block { margin-bottom: 12px; }
.rail-block:last-child { margin-bottom: 0; }
.rail-label {
  display: block;
  font-family: var(--font-mono);
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  margin-bottom: 6px;
}
.rail-head-inline { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px; }
.rail-head-inline .rail-label { margin-bottom: 0; }
.rail-hint { font-size: 0.72rem; color: var(--accent-amber); font-weight: 700; }

.preset-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}
.preset-btn {
  min-height: 44px;
  padding: 6px 8px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: var(--bg-elevated);
  color: var(--ink-primary);
  font-size: 0.76rem;
  font-weight: 600;
  text-align: center;
  cursor: pointer;
}
.preset-btn:hover { border-color: var(--accent-amber); }
.preset-btn.is-active {
  background: var(--accent-amber);
  color: var(--ink-on-amber);
  border-color: var(--accent-amber);
  font-weight: 700;
}

.pos-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}
.pos-btn {
  min-height: 44px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: var(--bg-elevated);
  color: var(--ink-primary);
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}
.pos-btn:hover { border-color: var(--accent-amber); }
.pos-btn.is-active {
  background: var(--accent-amber);
  color: var(--ink-on-amber);
  border-color: var(--accent-amber);
  font-weight: 700;
}

.select-grid { display: grid; gap: 6px; }
.select-grid select {
  width: 100%;
  min-height: 44px;
  padding: 6px 8px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: var(--bg-canvas);
  color: var(--ink-primary);
  font-family: var(--font-sans);
  font-size: 0.82rem;
}

.aspect-rail { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
.aspect-row-btn {
  width: 100%;
  min-height: 44px;
  padding: 6px 8px;
  border: 1px solid var(--border-hairline);
  border-radius: 3px;
  background: var(--bg-canvas);
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  display: grid;
  gap: 4px;
}
.aspect-row-btn:hover { border-color: var(--border-control); background: var(--bg-elevated); }
.aspect-row-btn.is-active { border-color: var(--accent-amber); background: var(--bg-elevated); }
.aspect-row-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.75rem;
  font-weight: 600;
}
.aspect-bar-bg { width: 100%; height: 3px; background: var(--border-hairline); }
.aspect-bar-fill { height: 100%; background: var(--signal-pos); }

/* Center Screener */
.screener-head-left { display: flex; align-items: baseline; gap: 10px; }
.screener-count { font-size: 0.8rem; color: var(--ink-muted); }
.screener-rule-note { font-size: 0.76rem; color: var(--ink-muted); margin: 0; }
.screener-rule-note code { color: var(--accent-amber); font-family: var(--font-mono); }

.active-filters-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 0.78rem;
  color: var(--ink-muted);
}
.active-filters-bar:empty { display: none; }
.filter-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-control);
  color: var(--ink-primary);
  padding: 3px 8px;
  border-radius: 3px;
}
.clear-inline-btn {
  min-height: 44px;
  padding: 4px 10px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: transparent;
  color: var(--accent-amber);
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}

.table-wrap { width: 100%; max-height: 620px; overflow: auto; }
.data-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
.data-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  text-align: left;
  background: var(--bg-elevated);
  color: var(--ink-muted);
  padding: 8px 8px;
  border-bottom: 1px solid var(--border-control);
  font-size: 0.74rem;
  font-weight: 700;
}
.data-table th.num-col, .data-table td.num-col { text-align: right; }
.sort-hdr {
  min-height: 44px;
  min-width: 44px;
  padding: 4px 6px;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}
.sort-hdr:hover { color: var(--accent-amber); }
.sort-ind { color: var(--accent-amber); }

.data-table tbody tr { border-bottom: 1px solid var(--border-hairline); }
.data-table tbody tr:hover { background: var(--bg-elevated); }
.data-table tbody tr.is-selected-row { background: var(--bg-elevated); }
.data-table td { padding: 8px 8px; vertical-align: middle; }

.player-select-btn {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  text-align: left;
  min-height: 44px;
  padding: 4px 6px 4px 10px;
  margin: -4px 0 -4px -8px;
  border: 0;
  border-left: 3px solid transparent;
  background: transparent;
  color: var(--ink-primary);
  font: inherit;
  cursor: pointer;
}
.player-select-btn.is-selected { border-left-color: var(--accent-amber); }
.player-name { font-weight: 700; color: var(--ink-primary); }
.player-meta { font-size: 0.77rem; color: var(--ink-muted); }
.pos-code {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--accent-amber);
  margin-right: 5px;
}
.lim-mark {
  font-family: var(--font-mono);
  font-size: 0.68rem;
  color: var(--signal-warn);
  margin-left: 6px;
}

.signal-aspects { font-size: 0.81rem; color: var(--ink-primary); }
.signal-counts { font-family: var(--font-mono); font-size: 0.73rem; color: var(--ink-muted); }

/* Diverging sentiment bar */
.tqs-cell { display: inline-flex; flex-direction: column; align-items: flex-end; gap: 4px; }
.div-track {
  position: relative;
  width: 68px;
  height: 4px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
}
.div-zero { position: absolute; left: 50%; top: -1px; bottom: -1px; width: 1px; background: var(--border-control); }
.div-fill { position: absolute; top: 0; bottom: 0; }
.div-fill.is-pos { left: 50%; background: var(--signal-pos); }
.div-fill.is-neg { right: 50%; background: var(--signal-neg); }

.val-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.78rem;
  font-weight: 600;
  white-space: nowrap;
}
.val-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.val-good { color: var(--signal-pos); }
.val-good .val-dot { background: var(--signal-pos); }
.val-bad { color: var(--signal-neg); }
.val-bad .val-dot { background: var(--signal-neg); }
.val-na { color: var(--ink-muted); font-weight: 500; }
.val-na .val-dot { border: 1.5px solid var(--border-control); }

/* Right Dossier */
.dossier-pane { position: sticky; top: 12px; }
.drawer-mobile-bar { display: none; }
.close-drawer-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 44px;
  padding: 8px 12px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: var(--bg-elevated);
  color: var(--ink-primary);
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
}
.dossier-kicker-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.dossier-kicker {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent-amber);
}
.dossier-id { font-size: 0.72rem; color: var(--ink-muted); }
.dossier-head h2 {
  font-family: var(--font-sans);
  font-size: clamp(1.15rem, 1.5vw, 1.35rem);
  color: var(--ink-primary);
  letter-spacing: -0.015em;
  margin-top: 2px;
}
.dossier-sub { margin: 2px 0 0 0; font-size: 0.81rem; color: var(--ink-muted); }
.dossier-body { margin-top: 10px; display: grid; gap: 8px; }

.dossier-kpi-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
}
.dk-cell { padding: 6px 9px; border-right: 1px solid var(--border-hairline); }
.dk-cell:last-child { border-right: none; }
.dk-k { display: block; font-size: 0.72rem; color: var(--ink-muted); }
.dk-v { font-family: var(--font-mono); font-size: 0.92rem; font-weight: 700; }

.verdict-box {
  border-left: 3px solid var(--accent-amber);
  background: var(--bg-elevated);
  padding: 8px 10px;
  font-size: 0.82rem;
  color: var(--ink-primary);
  line-height: 1.48;
}

.fingerprint-box {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  padding: 7px 10px;
}
.fp-title {
  display: flex;
  justify-content: space-between;
  font-family: var(--font-mono);
  font-size: 0.7rem;
  color: var(--ink-muted);
  margin-bottom: 4px;
}
.fp-svg { width: 100%; height: auto; display: block; }

.quote-filter-row { display: flex; flex-wrap: wrap; gap: 6px; }
.quote-filter-btn {
  min-height: 44px;
  min-width: 52px;
  padding: 6px 11px;
  border: 1px solid var(--border-control);
  border-radius: 3px;
  background: var(--bg-elevated);
  color: var(--ink-muted);
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}
.quote-filter-btn:hover { color: var(--ink-primary); }
.quote-filter-btn.is-active {
  background: var(--accent-amber);
  color: var(--ink-on-amber);
  border-color: var(--accent-amber);
  font-weight: 700;
}

.quotes-list { display: grid; gap: 8px; max-height: 300px; overflow-y: auto; padding-right: 4px; }
.quote-item {
  border-left: 2px solid var(--signal-pos);
  border-bottom: 1px solid var(--border-hairline);
  background: var(--bg-elevated);
  padding: 8px 10px;
}
.quote-item.is-neg { border-left-color: var(--signal-neg); }
.quote-item.is-neu { border-left-color: var(--border-control); }
.quote-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 4px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--ink-muted);
}
.quote-meta strong { color: var(--accent-amber); }
.quote-text { margin: 0; font-size: 0.84rem; color: var(--ink-primary); line-height: 1.48; }

.secondary-details { border-top: 1px solid var(--border-hairline); padding-top: 4px; }
.secondary-details summary {
  min-height: 44px;
  display: flex;
  align-items: center;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--ink-muted);
  cursor: pointer;
}
.validator-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 6px;
  font-size: 0.82rem;
  color: var(--ink-muted);
}
.validator-grid strong { color: var(--ink-primary); }

/* Mobile list */
.mobile-list { display: none; gap: 8px; }
.mobile-player-card {
  width: 100%;
  text-align: left;
  min-height: 44px;
  padding: 10px 12px;
  border: 1px solid var(--border-hairline);
  border-left: 3px solid var(--border-control);
  background: var(--bg-elevated);
  color: var(--ink-primary);
  cursor: pointer;
  display: grid;
  gap: 4px;
}
.mobile-player-card.is-selected { border-left-color: var(--accent-amber); }
.mobile-card-top { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.mobile-card-meta { display: flex; flex-wrap: wrap; gap: 10px; font-family: var(--font-mono); font-size: 0.76rem; color: var(--ink-muted); }

/* Analytics & Audit */
.analytics-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.analytics-wide { grid-column: 1 / -1; }
.plotly-box { width: 100%; min-height: 390px; }

.audit-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.edaml-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.edaml-wide { grid-column: 1 / -1; }
.edaml-kpi-row { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin-top: 8px; }
.edaml-kpi { background: var(--bg-canvas); border: 1px solid var(--border-hairline); padding: 8px 10px; border-radius: 3px; }
.edaml-kpi .k { display: block; font-size: 0.72rem; color: var(--ink-muted); }
.edaml-kpi .v { font-family: var(--font-mono); font-size: 1.0rem; font-weight: 700; color: var(--ink-primary); }
.edaml-gallery { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-top: 8px; }
.edaml-fig { background: var(--bg-canvas); border: 1px solid var(--border-hairline); padding: 8px; border-radius: 3px; }
.edaml-fig img { width: 100%; height: auto; display: block; background: #fff; border-radius: 2px; }
.edaml-fig figcaption { font-size: 0.76rem; color: var(--ink-muted); margin-top: 6px; }
.fallback-fig { width: 100%; height: auto; display: block; background: #fff; border-radius: 2px; }
.audit-list { padding-left: 18px; margin: 10px 0 0 0; display: grid; gap: 10px; color: var(--ink-muted); }
.audit-list strong { color: var(--ink-primary); }
.audit-list code { color: var(--accent-amber); font-family: var(--font-mono); }

.terminal-footer {
  border-top: 1px solid var(--border-hairline);
  background: var(--bg-panel);
  padding: 10px 16px;
  font-size: 0.75rem;
  color: var(--ink-muted);
}
.footer-inner {
  max-width: 1600px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
}

@media (min-width: 1181px) and (min-height: 680px) {
  body {
    height: 100dvh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .cmd-inner { padding: 6px 16px; }
  .ticker-inner { padding: 5px 16px; }
  .terminal-shell {
    width: 100%;
    flex: 1 1 0;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 8px 16px 10px 16px;
  }
  .terminal-thesis { padding-bottom: 6px; margin-bottom: 10px; }
  .tab-panel.is-active { flex: 1 1 0; min-height: 0; overflow-y: auto; }
  #panel-candidates.is-active { display: flex; overflow: hidden; }
  .terminal-grid { width: 100%; height: 100%; }
  .rail-pane, .screener-pane, .dossier-pane {
    position: static;
    height: 100%;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .rail-pane { overflow-y: auto; }
  .table-wrap { flex: 1 1 0; min-height: 0; max-height: none; }
  .dossier-body { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; gap: 8px; }
  .quotes-list { flex: 1 1 0; min-height: 110px; max-height: none; }
  .terminal-footer { padding: 7px 16px; }
}

@media (max-width: 1180px) {
  .terminal-grid { grid-template-columns: minmax(0, 1fr) 390px; }
  .rail-pane {
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .rail-pane .pane-title-row { grid-column: 1 / -1; margin-bottom: 0; }
  .rail-block { margin-bottom: 0; }
  .aspect-rail { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 1024px) {
  .terminal-grid { grid-template-columns: 1fr; }
  .analytics-grid, .audit-grid, .edaml-grid, .edaml-gallery { grid-template-columns: 1fr; }
  .edaml-kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }

  .dossier-pane {
    display: none;
    position: fixed;
    inset: 0;
    z-index: 100;
    overflow-y: auto;
    border-radius: 0;
    border: none;
    padding: 16px;
  }
  .dossier-pane.is-open { display: block; }
  .drawer-mobile-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 10px;
    margin-bottom: 10px;
    border-bottom: 1px solid var(--border-hairline);
  }
}

@media (max-width: 767px) {
  .cmd-inner { padding: 8px 12px; }
  .cmd-search-wrap { max-width: none; flex-basis: 100%; }
  .cmd-tabs { width: 100%; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tab-btn { justify-content: center; }
  .terminal-shell { padding: 10px 12px 24px 12px; }
  .rail-pane { grid-template-columns: 1fr; }
  .aspect-rail { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .table-wrap { display: none; }
  .mobile-list { display: grid; }
  .plotly-box { min-height: 320px; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
"""

DASHBOARD_JS = """(function () {
  "use strict";

  const state = {
    data: null,
    edaMl: null,
    preset: "ALL",
    posFilter: "ALL",
    aspectFilter: "ALL",
    sortField: "tqs",
    sortDir: "desc",
    selectedPlayerId: null,
    quoteFilter: "ALL",
    chartsRendered: false,
  };

  function el(id) { return document.getElementById(id); }

  function escapeHtml(text) {
    return String(text ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatEuroM(val) {
    if (val === null || val === undefined || Number.isNaN(val)) return "—";
    return "€" + (val / 1e6).toFixed(1) + "M";
  }

  function formatRatingStatus(player) {
    if (player.rating_above_median === null || player.rating_above_median === undefined) {
      return '<span class="val-status val-na"><span class="val-dot" aria-hidden="true"></span>Tidak tervalidasi rating</span>';
    }
    const z = player.rating_pos_zscore !== null ? (player.rating_pos_zscore >= 0 ? "+" : "") + player.rating_pos_zscore.toFixed(2) + "σ" : "—";
    if (player.rating_above_median) {
      return '<span class="val-status val-good"><span class="val-dot" aria-hidden="true"></span>' + z + ' · Di atas median</span>';
    }
    return '<span class="val-status val-bad"><span class="val-dot" aria-hidden="true"></span>' + z + ' · Di bawah median</span>';
  }

  function buildPlainVerdict(player) {
    const tqs = player.text_quality_score !== null ? (player.text_quality_score >= 0 ? "+" : "") + player.text_quality_score.toFixed(3) : "—";
    const pct = Math.round(player.value_pos_percentile);
    const evNote = player.evidence_level === "bukti terbatas" ? " (catatan: bukti masih terbatas)" : "";
    if (player.rating_above_median === null || player.rating_above_median === undefined) {
      return "Diskusi publik mengindikasikan skor teks " + tqs + " dengan harga di persentil ke-" + pct + ", namun belum memiliki rating FotMob (<NA>) untuk validasi." + evNote;
    }
    if (player.rating_above_median) {
      return "Sinyal teks (" + tqs + ") konsisten dengan rating FotMob di atas median posisi (+" + player.rating_pos_zscore.toFixed(2) + "σ) pada harga persentil ke-" + pct + "." + evNote;
    }
    return "Temuan kontras: skor teks " + tqs + " pada harga persentil ke-" + pct + ", tetapi rating FotMob berada di bawah median posisi (" + player.rating_pos_zscore.toFixed(2) + "σ)." + evNote;
  }

  function divergingBarHtml(score) {
    if (score === null || score === undefined) return "—";
    const sign = score >= 0 ? "+" : "";
    const halfPct = Math.min(50, Math.max(4, Math.round(Math.abs(score) * 110)));
    const cls = score < 0 ? "is-neg" : "is-pos";
    const valCls = score < 0 ? "val-neg" : "val-pos";
    return (
      '<div class="tqs-cell">' +
        '<span class="' + valCls + '"><strong>' + sign + score.toFixed(3) + '</strong></span>' +
        '<div class="div-track" aria-hidden="true"><div class="div-zero"></div><div class="div-fill ' + cls + '" style="width:' + halfPct + '%"></div></div>' +
      '</div>'
    );
  }

  function renderAspectRail() {
    const corpus = state.data.aspect_corpus || {};
    const rail = el("aspect-rail");
    const entries = Object.entries(corpus);
    el("aspect-active-label").textContent = state.aspectFilter === "ALL" ? "Semua" : state.aspectFilter;
    rail.innerHTML = entries.map(([asp, st]) => {
      const active = state.aspectFilter === asp ? " is-active" : "";
      const w = Math.min(100, Math.max(8, Math.round((st.mean + 0.1) * 200)));
      const s = (st.mean >= 0 ? "+" : "") + Number(st.mean).toFixed(2);
      const label = asp.charAt(0).toUpperCase() + asp.slice(1);
      return (
        '<button type="button" class="aspect-row-btn' + active + '" data-aspect="' + escapeHtml(asp) + '">' +
          '<div class="aspect-row-top">' +
            '<span>' + escapeHtml(label) + '</span>' +
            '<span class="val-pos num">' + s + ' (' + st.count + ')</span>' +
          '</div>' +
          '<div class="aspect-bar-bg" aria-hidden="true"><div class="aspect-bar-fill" style="width:' + w + '%"></div></div>' +
        '</button>'
      );
    }).join("");
  }

  function renderAspectFingerprintSvg(pid) {
    const stats = (state.data.aspect_stats && state.data.aspect_stats[pid]) || {};
    const aspects = Object.keys(state.data.aspect_corpus || {});
    if (!aspects.length) return "";
    const rowH = 19;
    const h = aspects.length * rowH + 12;
    const bars = aspects.map((asp, idx) => {
      const st = stats[asp] || { count: 0, mean: 0 };
      const y = 6 + idx * rowH;
      const mean = Number(st.mean || 0);
      const cnt = Number(st.count || 0);
      const midX = 185;
      const barW = cnt ? Math.min(82, Math.max(4, Math.round(Math.abs(mean) * 90))) : 0;
      const bx = mean >= 0 ? midX : midX - barW;
      const fill = mean >= 0 ? "#34D399" : "#F87171";
      const valTxt = cnt ? (mean >= 0 ? "+" : "") + mean.toFixed(2) + " (" + cnt + ")" : "0";
      return (
        '<text x="4" y="' + (y + 12) + '" fill="#94A3B8" font-family="monospace" font-size="10.5">' + escapeHtml(asp.slice(0, 11).toUpperCase()) + '</text>' +
        '<rect x="103" y="' + (y + 4) + '" width="164" height="10" fill="#12161C" stroke="#252C37" stroke-width="1"/>' +
        '<line x1="' + midX + '" y1="' + (y + 3) + '" x2="' + midX + '" y2="' + (y + 15) + '" stroke="#64748B" stroke-width="1"/>' +
        (barW ? '<rect x="' + bx + '" y="' + (y + 5) + '" width="' + barW + '" height="8" fill="' + fill + '"/>' : '') +
        '<text x="352" y="' + (y + 12) + '" text-anchor="end" fill="' + (cnt ? '#F1F5F9' : '#64748B') + '" font-family="monospace" font-size="10.5">' + valTxt + '</text>'
      );
    }).join("");

    return (
      '<div class="fingerprint-box" id="aspect-fingerprint">' +
        '<div class="fp-title"><span>PROFIL SENTIMEN 8 ASPEK</span><span>VADER (N)</span></div>' +
        '<svg class="fp-svg" viewBox="0 0 360 ' + h + '" role="img" aria-label="Grafik sentimen 8 aspek pemain">' +
          bars +
        '</svg>' +
      '</div>'
    );
  }

  function filteredPlayers() {
    const players = state.data.players || [];
    const q = el("search-player").value.trim().toLowerCase();
    const pos = state.posFilter;
    const asp = state.aspectFilter;
    const valF = el("filter-validation").value;
    const ev = el("filter-evidence").value;

    const list = players.filter(p => {
      // Rule 8: never display bukti tidak cukup in candidate table
      if (p.evidence_level === "bukti tidak cukup") return false;
      if (state.preset === "HIGH_TEXT_LOW_PRICE") {
        if ((p.text_quality_score ?? -9) < 0.18 || (p.value_pos_percentile ?? 100) > 40) return false;
      } else if (state.preset === "ABOVE_MEDIAN") {
        if (p.rating_above_median !== true) return false;
      } else if (state.preset === "UNVALIDATED") {
        if (p.rating_above_median !== null) return false;
      }
      if (ev !== "ELIGIBLE" && p.evidence_level !== ev) return false;
      if (pos !== "ALL" && p.position_group !== pos) return false;
      if (asp !== "ALL" && !(p.matched_aspects || []).includes(asp)) return false;
      if (valF === "ABOVE" && p.rating_above_median !== true) return false;
      if (valF === "BELOW" && p.rating_above_median !== false) return false;
      if (valF === "NA" && p.rating_above_median !== null) return false;
      if (q) {
        const hay = (p.name_canonical + " " + p.club + " " + p.top_aspects + " " + (p.matched_aspects || []).join(" ")).toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const dir = state.sortDir === "asc" ? 1 : -1;
    list.sort((a, b) => {
      if (state.sortField === "value") return dir * ((a.market_value_eur ?? 1e12) - (b.market_value_eur ?? 1e12));
      if (state.sortField === "texts") return dir * ((a.n_texts ?? 0) - (b.n_texts ?? 0));
      if (state.sortField === "z") return dir * ((a.rating_pos_zscore ?? -99) - (b.rating_pos_zscore ?? -99));
      return dir * ((a.text_quality_score ?? -99) - (b.text_quality_score ?? -99));
    });

    return list;
  }

  function renderActiveFiltersBar() {
    const bar = el("active-filters-bar");
    const tags = [];
    if (state.preset !== "ALL") {
      const map = { HIGH_TEXT_LOW_PRICE: "Skor Tinggi & Murah", ABOVE_MEDIAN: "Di Atas Median", UNVALIDATED: "Belum Ada Rating" };
      tags.push("Pintasan: " + (map[state.preset] || state.preset));
    }
    if (state.posFilter !== "ALL") tags.push("Posisi: " + state.posFilter);
    if (state.aspectFilter !== "ALL") tags.push("Aspek: " + state.aspectFilter);
    const valF = el("filter-validation").value;
    if (valF !== "ALL") tags.push("Validasi: " + valF);
    const ev = el("filter-evidence").value;
    if (ev !== "ELIGIBLE") tags.push("Bukti: " + ev);
    const q = el("search-player").value.trim();
    if (q) tags.push('Cari: "' + q + '"');

    if (!tags.length) {
      bar.innerHTML = "";
      return;
    }
    bar.innerHTML =
      '<span>Filter aktif:</span>' +
      tags.map(t => '<span class="filter-tag">' + escapeHtml(t) + '</span>').join("") +
      '<button type="button" class="clear-inline-btn" id="inline-clear-filters">Hapus semua filter</button>';
  }

  function updateSortIndicators() {
    ["tqs", "value", "z"].forEach(k => {
      const node = el("ind-" + k);
      if (!node) return;
      node.textContent = state.sortField === k ? (state.sortDir === "asc" ? "▲" : "▼") : "";
    });
  }

  function renderPlayers() {
    renderActiveFiltersBar();
    const list = filteredPlayers();
    el("visible-count").textContent = "(" + list.length + " pemain)";
    updateSortIndicators();

    const tbody = el("players-tbody");
    const mobileList = el("players-mobile-list");

    if (!list.length) {
      tbody.innerHTML = '<tr><td colspan="5">Tidak ada pemain yang cocok dengan kombinasi filter saat ini. Klik Reset untuk melihat semua pemain.</td></tr>';
      mobileList.innerHTML = '<p class="empty-copy">Tidak ada pemain yang cocok dengan filter saat ini.</p>';
      return;
    }

    tbody.innerHTML = list.map(p => {
      const selected = p.player_id === state.selectedPlayerId;
      const lim = p.evidence_level === "bukti terbatas" ? '<span class="lim-mark">[Terbatas]</span>' : "";
      return (
        '<tr class="' + (selected ? "is-selected-row" : "") + '">' +
          '<td><button type="button" class="player-select-btn' + (selected ? " is-selected" : "") + '" data-player-id="' + escapeHtml(p.player_id) + '">' +
            '<span class="player-name">' + escapeHtml(p.name_canonical) + lim + '</span>' +
            '<span class="player-meta"><span class="pos-code">' + escapeHtml(p.position_group) + '</span>' + escapeHtml(p.club) + '</span>' +
          '</button></td>' +
          '<td>' +
            '<div class="signal-aspects">' + escapeHtml(p.top_aspects) + '</div>' +
            '<div class="signal-counts">' + p.n_texts + ' komentar · kalimat: Reddit ' + (p.reddit_count ?? 0) + ' · YT ' + (p.youtube_count ?? 0) + '</div>' +
          '</td>' +
          '<td class="num-col num">' + divergingBarHtml(p.text_quality_score) + '</td>' +
          '<td class="num-col num">' + formatEuroM(p.market_value_eur) + '<div class="player-meta">Pct ' + Math.round(p.value_pos_percentile) + '%</div></td>' +
          '<td>' + formatRatingStatus(p) + '</td>' +
        '</tr>'
      );
    }).join("");

    mobileList.innerHTML = list.map(p => {
      const selected = p.player_id === state.selectedPlayerId;
      const tqs = p.text_quality_score !== null ? (p.text_quality_score >= 0 ? "+" : "") + p.text_quality_score.toFixed(3) : "—";
      const lim = p.evidence_level === "bukti terbatas" ? '<span class="lim-mark">[Terbatas]</span>' : "";
      return (
        '<button type="button" class="mobile-player-card' + (selected ? " is-selected" : "") + '" data-player-id="' + escapeHtml(p.player_id) + '">' +
          '<div class="mobile-card-top">' +
            '<span class="player-name"><span class="pos-code">' + escapeHtml(p.position_group) + '</span>' + escapeHtml(p.name_canonical) + lim + '</span>' +
            '<span class="num ' + (p.text_quality_score < 0 ? 'val-neg' : 'val-pos') + '"><strong>' + tqs + '</strong></span>' +
          '</div>' +
          '<div class="player-meta">' + escapeHtml(p.club) + ' · ' + escapeHtml(p.top_aspects) + '</div>' +
          '<div class="mobile-card-meta">' +
            '<span>' + p.n_texts + ' komentar</span>' +
            '<span>' + formatEuroM(p.market_value_eur) + '</span>' +
            '<span>' + formatRatingStatus(p) + '</span>' +
          '</div>' +
        '</button>'
      );
    }).join("");

    if (list.length && (!state.selectedPlayerId || !list.some(p => p.player_id === state.selectedPlayerId))) {
      selectPlayer(list[0].player_id, false);
    }
  }

  function openMobileDrawer() {
    if (window.matchMedia("(max-width: 1024px)").matches) {
      el("inspector-drawer").classList.add("is-open");
    }
  }

  function closeMobileDrawer() {
    el("inspector-drawer").classList.remove("is-open");
  }

  function selectPlayer(pid, openDrawer) {
    state.selectedPlayerId = pid;
    document.querySelectorAll("[data-player-id]").forEach(btn => {
      const match = btn.getAttribute("data-player-id") === pid;
      btn.classList.toggle("is-selected", match);
      const tr = btn.closest("tr");
      if (tr) tr.classList.toggle("is-selected-row", match);
    });

    const player = (state.data.players || []).find(p => p.player_id === pid);
    if (!player) return;

    el("inspector-pid").textContent = player.player_id;
    el("inspector-title").textContent = player.name_canonical;
    el("inspector-sub").textContent = player.club + " · " + player.position_group + " · " + player.evidence_level + " (Reddit " + (player.reddit_count ?? 0) + " / YouTube " + (player.youtube_count ?? 0) + ")";

    const allQuotes = (state.data.quotes && state.data.quotes[pid]) || [];
    const quotes = allQuotes.filter(q => {
      if (state.quoteFilter === "ASPECT") return q.is_aspect_bearing;
      if (state.quoteFilter === "POSITIVE") return q.sentiment_label === "positive";
      if (state.quoteFilter === "NEGATIVE") return q.sentiment_label === "negative";
      return true;
    });

    const tqs = player.text_quality_score !== null ? (player.text_quality_score >= 0 ? "+" : "") + player.text_quality_score.toFixed(3) : "—";
    const zVal = player.rating_pos_zscore !== null ? (player.rating_pos_zscore >= 0 ? "+" : "") + player.rating_pos_zscore.toFixed(2) + "σ" : "Tidak tervalidasi rating";

    const body = el("inspector-body");
    body.classList.remove("is-empty");
    body.innerHTML = (
      '<div class="dossier-kpi-strip">' +
        '<div class="dk-cell"><span class="dk-k">Skor Teks</span><span class="dk-v ' + (player.text_quality_score < 0 ? 'val-neg' : 'val-pos') + '">' + tqs + '</span></div>' +
        '<div class="dk-cell"><span class="dk-k">Harga Pasar</span><span class="dk-v">' + formatEuroM(player.market_value_eur) + '</span></div>' +
        '<div class="dk-cell"><span class="dk-k">Persentil Buzz</span><span class="dk-v val-amber">' + (player.buzz_percentile == null ? '—' : Math.round(player.buzz_percentile) + '%') + '</span></div>' +
      '</div>' +
      '<div class="verdict-box" id="dossier-verdict">' + escapeHtml(buildPlainVerdict(player)) + '</div>' +
      renderAspectFingerprintSvg(pid) +
      '<div class="quote-filter-row" role="group" aria-label="Filter kutipan">' +
        '<button type="button" class="quote-filter-btn' + (state.quoteFilter === "ALL" ? " is-active" : "") + '" data-qfilter="ALL">Semua (' + allQuotes.length + ')</button>' +
        '<button type="button" class="quote-filter-btn' + (state.quoteFilter === "ASPECT" ? " is-active" : "") + '" data-qfilter="ASPECT">Aspek</button>' +
        '<button type="button" class="quote-filter-btn' + (state.quoteFilter === "POSITIVE" ? " is-active" : "") + '" data-qfilter="POSITIVE">Positif</button>' +
        '<button type="button" class="quote-filter-btn' + (state.quoteFilter === "NEGATIVE" ? " is-active" : "") + '" data-qfilter="NEGATIVE">Negatif</button>' +
      '</div>' +
      '<div class="quotes-list">' +
        (quotes.length
          ? quotes.map(q => {
              const cls = q.sentiment_label === "negative" ? " is-neg" : (q.sentiment_label === "neutral" ? " is-neu" : "");
              return (
                '<article class="quote-item' + cls + '">' +
                  '<div class="quote-meta">' +
                    '<strong>' + escapeHtml(q.source_label) + '</strong>' +
                    '<span>' + (q.sentiment_score >= 0 ? "+" : "") + q.sentiment_score.toFixed(2) + '</span>' +
                    '<span>[' + escapeHtml(q.aspect) + ']</span>' +
                  '</div>' +
                  '<p class="quote-text">' + escapeHtml(q.text_clean) + '</p>' +
                '</article>'
              );
            }).join("")
          : '<p class="empty-copy">Tidak ada kutipan yang cocok untuk filter ini.</p>') +
      '</div>' +
      '<details class="secondary-details">' +
        '<summary>Rincian Validasi FotMob (tanpa stat per-90 mentah)</summary>' +
        '<div class="validator-grid num">' +
          '<div>Status: <strong>' + formatRatingStatus(player) + '</strong></div>' +
          '<div>Z-Score: <strong>' + zVal + '</strong></div>' +
          '<div>Persentil Harga: <strong>' + Math.round(player.value_pos_percentile) + '%</strong></div>' +
          '<div>Kuartil: <strong>' + escapeHtml(player.price_quartile) + '</strong></div>' +
        '</div>' +
      '</details>'
    );

    if (openDrawer) {
      openMobileDrawer();
    }
  }

  function renderOverhyped() {
    const rows = (state.data.players || []).filter(p => p.overhyped_flag);
    const tbody = el("overhyped-tbody");
    const mob = el("overhyped-mobile-list");
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="6">Tidak ada pemain yang memenuhi ambang avoid list.</td></tr>';
      mob.innerHTML = '<p class="empty-copy">Tidak ada pemain pada avoid list.</p>';
      return;
    }
    tbody.innerHTML = rows.map(p => (
      '<tr>' +
        '<td><strong>' + escapeHtml(p.name_canonical) + '</strong><div class="player-meta">' + escapeHtml(p.club) + '</div></td>' +
        '<td class="num">' + escapeHtml(p.position_group) + '</td>' +
        '<td class="num-col num">' + p.n_texts + (p.buzz_percentile == null ? '' : ' (' + Math.round(p.buzz_percentile) + '%)') + '</td>' +
        '<td class="num-col num">' + (p.text_quality_score >= 0 ? "+" : "") + p.text_quality_score.toFixed(3) + '</td>' +
        '<td class="num-col num"><span class="val-status val-bad">' + p.rating_pos_zscore.toFixed(2) + 'σ</span></td>' +
        '<td>' + escapeHtml(p.top_aspects) + '</td>' +
      '</tr>'
    )).join("");
    mob.innerHTML = rows.map(p => (
      '<article class="mobile-player-card">' +
        '<div class="mobile-card-top"><strong>' + escapeHtml(p.name_canonical) + '</strong><span class="val-status val-bad">z=' + p.rating_pos_zscore.toFixed(2) + '</span></div>' +
        '<div class="player-meta">' + escapeHtml(p.club) + ' · ' + escapeHtml(p.position_group) + ' · ' + escapeHtml(p.top_aspects) + '</div>' +
        '<div class="mobile-card-meta"><span>' + p.n_texts + ' komentar' + (p.buzz_percentile == null ? '' : ' (' + Math.round(p.buzz_percentile) + '%)') + '</span><span>Skor teks ' + (p.text_quality_score == null ? '—' : p.text_quality_score.toFixed(3)) + '</span></div>' +
      '</article>'
    )).join("");
  }

  function renderCharts() {
    if (state.chartsRendered) return;
    if (typeof window.Plotly === "undefined") {
      el("plotly-scatter").innerHTML = '<img class="fallback-fig" src="../figures/scatter_quality_vs_value.png" alt="Scatter Skor Kualitas Teks vs Nilai Pasar">';
      el("plotly-heatmap").innerHTML = '<img class="fallback-fig" src="../figures/heatmap_aspects.png" alt="Heatmap Sentimen 8 Aspek">';
      el("plotly-sources").innerHTML = '<img class="fallback-fig" src="../figures/eda/04_text_volume_censoring_and_sources.png" alt="Sebaran Sumber Reddit vs YouTube">';
      state.chartsRendered = true;
      return;
    }
    const players = (state.data.players || []).filter(p => p.text_quality_score !== null);

    const groups = [
      { name: "Di atas median rating", color: "#34D399", filter: p => p.rating_above_median === true },
      { name: "Di bawah median rating", color: "#F87171", filter: p => p.rating_above_median === false },
      { name: "Tidak tervalidasi rating (<NA>)", color: "#94A3B8", filter: p => p.rating_above_median === null }
    ];

    const traces = groups.map(g => {
      const sub = players.filter(g.filter);
      return {
        x: sub.map(p => p.market_value_eur / 1e6),
        y: sub.map(p => p.text_quality_score),
        customdata: sub.map(p => p.player_id),
        text: sub.map(p => p.name_canonical + " (" + p.club + ", " + p.position_group + ")<br>Komentar: " + p.n_texts + "<br>Aspek: " + p.top_aspects),
        mode: "markers",
        type: "scatter",
        name: g.name,
        marker: {
          color: g.color,
          size: sub.map(p => Math.max(9, Math.min(22, p.n_texts / 4.5))),
          opacity: 0.9,
          line: { width: 1, color: "#0B0E11" }
        },
        hovertemplate: "%{text}<br>Harga: €%{x:.1f}M<br>Skor Teks: %{y:+.3f}<extra></extra>"
      };
    });

    window.Plotly.newPlot("plotly-scatter", traces, {
      margin: { t: 20, r: 18, b: 50, l: 56 },
      paper_bgcolor: "#12161C",
      plot_bgcolor: "#0B0E11",
      font: { family: "Inter, system-ui, sans-serif", color: "#F1F5F9" },
      xaxis: { title: "Harga Pasar (€ Juta, FotMob)", gridcolor: "#252C37", zerolinecolor: "#64748B" },
      yaxis: { title: "Skor Kualitas Teks (-1 s.d. +1)", gridcolor: "#252C37", zerolinecolor: "#FFB020" },
      legend: { orientation: "h", y: -0.22 }
    }, { responsive: true, displayModeBar: false });

    const scatterEl = el("plotly-scatter");
    if (scatterEl && scatterEl.on) {
      scatterEl.on("plotly_click", ev => {
        const pt = ev && ev.points && ev.points[0];
        if (pt && pt.customdata) {
          switchTab("candidates");
          selectPlayer(pt.customdata, true);
        }
      });
    }

    const hm = state.data.aspect_heatmap;
    window.Plotly.newPlot("plotly-heatmap", [{
      z: hm.z,
      x: hm.positions,
      y: hm.aspects,
      type: "heatmap",
      colorscale: [[0, "#7F1D1D"], [0.5, "#1E293B"], [1, "#059669"]],
      zmid: 0.15,
      hoverongaps: false,
      hovertemplate: "Aspek: %{y}<br>Posisi: %{x}<br>Rata-rata VADER: %{z:+.3f}<extra></extra>"
    }], {
      margin: { t: 18, r: 24, b: 48, l: 96 },
      paper_bgcolor: "#12161C",
      plot_bgcolor: "#12161C",
      font: { family: "Inter, system-ui, sans-serif", color: "#F1F5F9" },
      xaxis: { title: "Kelompok Posisi" },
      yaxis: { automargin: true }
    }, { responsive: true, displayModeBar: false });

    const sb = state.data.source_breakdown || { reddit: { count: 0, mean: 0 }, youtube: { count: 0, mean: 0 } };
    window.Plotly.newPlot("plotly-sources", [{
      x: ["Reddit (Arctic Shift)", "YouTube (5 Kanal)"],
      y: [sb.reddit.count, sb.youtube.count],
      type: "bar",
      text: [
        sb.reddit.count + " kalimat (rata-rata " + (sb.reddit.mean >= 0 ? "+" : "") + sb.reddit.mean.toFixed(3) + ")",
        sb.youtube.count + " kalimat (rata-rata " + (sb.youtube.mean >= 0 ? "+" : "") + sb.youtube.mean.toFixed(3) + ")"
      ],
      textposition: "auto",
      marker: { color: ["#FFB020", "#34D399"] }
    }], {
      margin: { t: 18, r: 18, b: 48, l: 56 },
      paper_bgcolor: "#12161C",
      plot_bgcolor: "#0B0E11",
      font: { family: "Inter, system-ui, sans-serif", color: "#F1F5F9" },
      yaxis: { title: "Jumlah Kalimat Valid", gridcolor: "#252C37" }
    }, { responsive: true, displayModeBar: false });

    state.chartsRendered = true;
  }

  function renderEdaMl() {
    const root = el("edaml-root");
    if (!root) return;
    const d = state.edaMl;
    if (!d) {
      root.innerHTML =
        '<article class="panel-card edaml-wide"><h2>EDA &amp; KLASIFIKASI ML BELUM TERMUAT</h2>' +
        '<p class="screener-rule-note">Jalankan <code>python -m src.ml.classify</code> atau <code>make uas-offline</code> untuk menghasilkan <code>eda_ml_summary.json</code>.</p></article>';
      return;
    }
    const ds = d.dataset_summary || {};
    const models = d.models || [];
    const tracks = d.five_tracks || {};
    const t4 = tracks.track_4_supervised_classification || {};
    const best = t4.best_model || {};
    const base = t4.baselines || {};
    const topFeats = d.top_features_lr || [];
    const abl = d.ablation_summary || [];

    const modelRows = models.map(m => {
      const cls = m.is_baseline ? ' style="opacity:0.78"' : (m.model === best.key ? ' style="background:rgba(255,176,32,0.09)"' : "");
      const ciTxt = (m.oof_macro_f1_ci_low != null && m.oof_macro_f1_ci_high != null)
        ? ' <span class="muted">[' + Number(m.oof_macro_f1_ci_low).toFixed(2) + ', ' + Number(m.oof_macro_f1_ci_high).toFixed(2) + ']</span>'
        : "";
      const pTxt = (m.p_vs_dummy_stratified != null && !isNaN(Number(m.p_vs_dummy_stratified)))
        ? ' <span class="muted">(p=' + Number(m.p_vs_dummy_stratified).toFixed(3) + ')</span>'
        : "";
      return (
        '<tr' + cls + '>' +
          '<td><strong>' + escapeHtml(m.model_label) + '</strong>' + (m.model === best.key ? ' <span class="cmd-tag">TERBAIK</span>' : "") + '</td>' +
          '<td class="num-col num"><strong>' + Number(m.oof_macro_f1).toFixed(3) + '</strong>' + ciTxt + pTxt + '</td>' +
          '<td class="num-col num">' + Number(m.oof_precision_pos).toFixed(3) + '</td>' +
          '<td class="num-col num">' + Number(m.oof_recall_pos).toFixed(3) + '</td>' +
          '<td class="num-col num">' + Number(m.oof_f1_pos).toFixed(3) + '</td>' +
          '<td class="num-col num">' + Number(m.oof_accuracy).toFixed(3) + '</td>' +
          '<td class="num-col num">' + Number(m.fold_macro_f1_mean).toFixed(3) + ' ± ' + Number(m.fold_macro_f1_std).toFixed(3) + '</td>' +
          '<td class="num-col num">' + (m.overfit_gap_macro_f1 >= 0 ? "+" : "") + Number(m.overfit_gap_macro_f1).toFixed(3) + '</td>' +
        '</tr>'
      );
    }).join("");

    const featRows = topFeats.map(f => {
      const v = Number(f.importance_mean);
      const cls = v >= 0 ? "val-pos" : "val-neg";
      return (
        '<tr>' +
          '<td class="mono">' + escapeHtml(f.feature) + '</td>' +
          '<td class="num-col num ' + cls + '"><strong>' + (v >= 0 ? "+" : "") + v.toFixed(3) + '</strong></td>' +
          '<td class="num-col num">± ' + Number(f.importance_std).toFixed(3) + '</td>' +
        '</tr>'
      );
    }).join("");

    const ablRows = abl.filter(a => !a.is_baseline).map(a => (
      '<tr>' +
        '<td class="mono">' + escapeHtml(a.feature_set) + ' (' + a.n_features + 'f)</td>' +
        '<td>' + escapeHtml(a.model_label) + '</td>' +
        '<td class="num-col num"><strong>' + Number(a.oof_macro_f1).toFixed(3) + '</strong></td>' +
        '<td class="num-col num">' + Number(a.oof_precision_pos).toFixed(3) + ' / ' + Number(a.oof_recall_pos).toFixed(3) + '</td>' +
      '</tr>'
    )).join("");

    const t1 = tracks.track_1_retrieval_relevance || {};
    const t2 = tracks.track_2_entity_linking || {};
    const t3 = tracks.track_3_vader_sentiment || {};
    const t5 = tracks.track_5_undervalued_candidate_validation || {};

    root.innerHTML =
      '<article class="panel-card edaml-wide">' +
        '<h2>EKSPERIMEN KLASIFIKASI SUPERVISED (TARGET: rating_above_median)</h2>' +
        '<p class="screener-rule-note">' + escapeHtml(d.research_question || "") + ' · Mode data: <code>' + escapeHtml(d.generated_from_mode || "offline") + '</code> · Nested Stratified 5-Fold CV · <code>text_quality_score</code> &amp; fitur harga/rating dikeluarkan demi mencegah data leakage.</p>' +
        '<div class="edaml-kpi-row">' +
          '<div class="edaml-kpi"><span class="k">Sampel Eligible (≥10 komentar)</span><span class="v">' + ds.eligible_final_n + ' (' + ds.positive_above_median_n + ' pos / ' + ds.negative_at_or_below_median_n + ' neg)</span></div>' +
          '<div class="edaml-kpi"><span class="k">Dikeluarkan (&lt;NA&gt; / &lt;10)</span><span class="v">' + ds.excluded_missing_rating_na + ' &lt;NA&gt; · ' + ds.excluded_below_min_texts + ' &lt;10</span></div>' +
          '<div class="edaml-kpi"><span class="k">Model Terbaik (OOF Macro-F1)</span><span class="v val-amber">' + escapeHtml(best.label || "—") + ' (' + Number(best.oof_macro_f1 || 0).toFixed(3) + ')</span></div>' +
          '<div class="edaml-kpi"><span class="k">Selisih vs Baseline Terbaik</span><span class="v ' + ((base.gain_over_best_baseline_macro_f1 || 0) > 0 ? "val-pos" : "val-neg") + '">' + ((base.gain_over_best_baseline_macro_f1 || 0) >= 0 ? "+" : "") + Number(base.gain_over_best_baseline_macro_f1 || 0).toFixed(3) + ' Macro-F1</span></div>' +
        '</div>' +
      '</article>' +
      '<article class="panel-card edaml-wide">' +
        '<h2>PERBANDINGAN MODEL (OUT-OF-FOLD NESTED 5-FOLD CV)</h2>' +
        '<div class="table-wrap"><table class="data-table"><thead><tr>' +
          '<th>Model</th><th class="num-col">Macro F1</th><th class="num-col">Precision (+)</th><th class="num-col">Recall (+)</th><th class="num-col">F1 (+)</th><th class="num-col">Accuracy</th><th class="num-col">Fold Mean ± SD</th><th class="num-col">Overfit Δ</th>' +
        '</tr></thead><tbody>' + modelRows + '</tbody></table></div>' +
      '</article>' +
      '<article class="panel-card">' +
        '<h2>KOEFISIEN FITUR TERATAS (LOGISTIC REGRESSION)</h2>' +
        '<div class="table-wrap"><table class="data-table"><thead><tr><th>Fitur Teks</th><th class="num-col">Bobot Std.</th><th class="num-col">SD 5-Fold</th></tr></thead><tbody>' + featRows + '</tbody></table></div>' +
      '</article>' +
      '<article class="panel-card">' +
        '<h2>ABLASI FITUR (SENTIMEN MURNI VS VOLUME)</h2>' +
        '<div class="table-wrap"><table class="data-table"><thead><tr><th>Set Fitur</th><th>Model</th><th class="num-col">Macro F1</th><th class="num-col">P / R (+)</th></tr></thead><tbody>' + ablRows + '</tbody></table></div>' +
      '</article>' +
      '<article class="panel-card edaml-wide">' +
        '<h2>5 JALUR EVALUASI TERPISAH (TIDAK DICAMPUR)</h2>' +
        '<div class="table-wrap"><table class="data-table"><thead><tr><th>Jalur Evaluasi</th><th>Cakupan</th><th>Metrik Terukur</th><th>Status</th></tr></thead><tbody>' +
          '<tr><td><strong>1. Retrieval Relevance</strong></td><td>Komentar acak Stage B</td><td class="mono">0/100 label manusia (94% lama SUPERSEDED)</td><td>' + escapeHtml(t1.status || "UNMEASURED") + '</td></tr>' +
          '<tr><td><strong>2. Entity Linking</strong></td><td>100 kalimat manual Stage C</td><td class="mono">Presisi ' + ((t2.precision || 0) * 100).toFixed(1) + '% (' + t2.correct + '/' + t2.total + ')</td><td>LULUS (≥ 85%)</td></tr>' +
          '<tr><td><strong>3. Sentimen VADER</strong></td><td>98 kalimat valid Stage D</td><td class="mono">Akurasi ' + ((t3.accuracy || 0) * 100).toFixed(1) + '% · Macro-F1 ' + Number(t3.macro_f1 || 0).toFixed(3) + ' · κ=' + Number(t3.kappa_sentiment || 0).toFixed(2) + '</td><td>Di bawah 75% (dicatat)</td></tr>' +
          '<tr><td><strong>4. Klasifikasi rating_above_median</strong></td><td>' + ds.eligible_final_n + ' pemain eligible (Nested 5-Fold)</td><td class="mono">' + escapeHtml(best.label || "") + ': Macro-F1 ' + Number(best.oof_macro_f1 || 0).toFixed(3) + ' · P=' + Number(best.oof_precision_pos || 0).toFixed(2) + ' R=' + Number(best.oof_recall_pos || 0).toFixed(2) + '</td><td>' + (base.beats_best_baseline ? "Unggul di atas baseline" : "Tidak unggul baseline") + '</td></tr>' +
          '<tr><td><strong>5. Validasi Kandidat Undervalued</strong></td><td>Aturan Stage E (TQS≥p75, harga≤p40)</td><td class="mono">' + escapeHtml(t5.hit_rate_display || "1/3 (33%)") + ' · 1 kandidat tervalidasi (Bentancur)</td><td>Ambang dipertahankan</td></tr>' +
        '</tbody></table></div>' +
      '</article>' +
      '<article class="panel-card edaml-wide">' +
        '<h2>GALERI VISUALISASI EDA &amp; KLASIFIKASI (HIGH-DPI)</h2>' +
        '<div class="edaml-gallery">' +
          '<figure class="edaml-fig"><img src="../figures/eda/09_population_vs_sample_and_rating.png" alt="Populasi 340 Pemain vs Sampel 70"><figcaption>Populasi Penuh 340 Pemain (n=288 Ber-Rating): Harga Pasar vs Rating FotMob &amp; Uji Keterwakilan Sampel</figcaption></figure>' +
          '<figure class="edaml-fig"><img src="../figures/eda/06_multivariate_correlations_and_aspects.png" alt="Korelasi Multivariat dan Aspek"><figcaption>Korelasi Spearman Multivariat &amp; Kekuatan 8 Aspek terhadap Rating FotMob</figcaption></figure>' +
          '<figure class="edaml-fig"><img src="../figures/eda/07_sentiment_vs_rating_discrepancies.png" alt="Kuadran Kontras Sentimen vs Rating"><figcaption>Kuadran Sentimen vs Rating Aktual &amp; Kasus Kontras</figcaption></figure>' +
          '<figure class="edaml-fig"><img src="../figures/classification/01_model_comparison_and_overfitting.png" alt="Perbandingan Model Klasifikasi"><figcaption>Perbandingan Model Nested 5-Fold CV &amp; Diagnostik Overfitting</figcaption></figure>' +
          '<figure class="edaml-fig"><img src="../figures/classification/02_confusion_matrices.png" alt="Confusion Matrices"><figcaption>Out-of-Fold Confusion Matrix per Model</figcaption></figure>' +
          '<figure class="edaml-fig"><img src="../figures/classification/03_feature_importance.png" alt="Feature Importance"><figcaption>Interpretasi Fitur Teratas (Logistic Regression &amp; Permutation Importance)</figcaption></figure>' +
          '<figure class="edaml-fig"><img src="../figures/classification/04_ablation_and_sensitivity.png" alt="Ablasi dan Sensitivitas"><figcaption>Uji Ablasi Fitur (Sentimen Murni vs Volume) &amp; Sensitivitas Kecukupan Bukti</figcaption></figure>' +
        '</div>' +
      '</article>';
  }

  function switchTab(tabName) {
    closeMobileDrawer();
    document.querySelectorAll(".tab-btn").forEach(btn => {
      const active = btn.getAttribute("data-tab") === tabName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".tab-panel").forEach(panel => {
      const match = panel.id === "panel-" + tabName;
      panel.classList.toggle("is-active", match);
      panel.hidden = !match;
    });
    if (tabName === "charts") {
      renderCharts();
    } else if (tabName === "edaml") {
      renderEdaMl();
    }
  }

  function resetAllFilters() {
    state.preset = "ALL";
    state.posFilter = "ALL";
    state.aspectFilter = "ALL";
    el("search-player").value = "";
    el("filter-validation").value = "ALL";
    el("filter-evidence").value = "ELIGIBLE";
    el("sort-by").value = "tqs_desc";
    state.sortField = "tqs";
    state.sortDir = "desc";
    document.querySelectorAll(".preset-btn").forEach(b => b.classList.toggle("is-active", b.getAttribute("data-preset") === "ALL"));
    document.querySelectorAll(".pos-btn").forEach(b => b.classList.toggle("is-active", b.getAttribute("data-pos") === "ALL"));
    renderAspectRail();
    renderPlayers();
  }

  function stepSelection(delta) {
    const list = filteredPlayers();
    if (!list.length) return;
    const idx = list.findIndex(p => p.player_id === state.selectedPlayerId);
    const next = idx < 0 ? 0 : Math.max(0, Math.min(list.length - 1, idx + delta));
    selectPlayer(list[next].player_id, false);
  }

  function initEvents() {
    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
    });
    document.querySelectorAll(".preset-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        state.preset = btn.getAttribute("data-preset");
        document.querySelectorAll(".preset-btn").forEach(b => b.classList.toggle("is-active", b === btn));
        renderPlayers();
      });
    });
    document.querySelectorAll(".pos-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        state.posFilter = btn.getAttribute("data-pos");
        document.querySelectorAll(".pos-btn").forEach(b => b.classList.toggle("is-active", b === btn));
        renderPlayers();
      });
    });
    el("reset-filters").addEventListener("click", resetAllFilters);
    el("sort-by").addEventListener("change", () => {
      const v = el("sort-by").value;
      if (v === "value_asc") { state.sortField = "value"; state.sortDir = "asc"; }
      else if (v === "texts_desc") { state.sortField = "texts"; state.sortDir = "desc"; }
      else if (v === "z_desc") { state.sortField = "z"; state.sortDir = "desc"; }
      else { state.sortField = "tqs"; state.sortDir = "desc"; }
      renderPlayers();
    });
    ["search-player", "filter-validation", "filter-evidence"].forEach(id => {
      el(id).addEventListener("input", renderPlayers);
      el(id).addEventListener("change", renderPlayers);
    });
    document.querySelectorAll("[data-sort-col]").forEach(btn => {
      btn.addEventListener("click", () => {
        const col = btn.getAttribute("data-sort-col");
        if (state.sortField === col) {
          state.sortDir = state.sortDir === "desc" ? "asc" : "desc";
        } else {
          state.sortField = col;
          state.sortDir = col === "value" ? "asc" : "desc";
        }
        renderPlayers();
      });
    });
    el("close-inspector").addEventListener("click", closeMobileDrawer);

    document.addEventListener("keydown", evt => {
      const tag = (document.activeElement && document.activeElement.tagName) || "";
      const typing = tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA";
      if (evt.key === "Escape") {
        closeMobileDrawer();
        if (typing && document.activeElement === el("search-player")) {
          el("search-player").value = "";
          el("search-player").blur();
          renderPlayers();
        }
        return;
      }
      if (!typing && evt.key === "/") {
        evt.preventDefault();
        el("search-player").focus();
        return;
      }
      if (!typing && evt.key === "1") switchTab("candidates");
      else if (!typing && evt.key === "2") switchTab("charts");
      else if (!typing && evt.key === "3") switchTab("overhyped");
      else if (!typing && evt.key === "4") switchTab("methodology");
      else if (!typing && evt.key === "5") switchTab("edaml");
      else if (!typing && evt.key === "ArrowDown") { evt.preventDefault(); stepSelection(1); }
      else if (!typing && evt.key === "ArrowUp") { evt.preventDefault(); stepSelection(-1); }
    });

    document.body.addEventListener("click", evt => {
      if (evt.target.closest("#inline-clear-filters")) {
        resetAllFilters();
        return;
      }
      const aspBtn = evt.target.closest("[data-aspect]");
      if (aspBtn) {
        const clicked = aspBtn.getAttribute("data-aspect");
        state.aspectFilter = state.aspectFilter === clicked ? "ALL" : clicked;
        renderAspectRail();
        renderPlayers();
        return;
      }
      const playerBtn = evt.target.closest("[data-player-id]");
      if (playerBtn) {
        selectPlayer(playerBtn.getAttribute("data-player-id"), true);
        return;
      }
      const qBtn = evt.target.closest("[data-qfilter]");
      if (qBtn) {
        state.quoteFilter = qBtn.getAttribute("data-qfilter");
        if (state.selectedPlayerId) selectPlayer(state.selectedPlayerId, false);
      }
    });
  }

  async function boot() {
    initEvents();
    const res = await fetch("data.json");
    const data = await res.json();
    state.data = data;

    const m = data.meta;
    el("tick-sample").textContent = String(m.sample_players);
    el("hdr-sentences").textContent = String(m.total_sentences);
    el("kpi-sufficient").textContent = m.sufficient_count + "/" + m.sample_players;
    el("tick-excluded").textContent = String(m.insufficient_count);
    el("kpi-undervalued").textContent = String(m.undervalued_count);
    el("kpi-hit-rate").textContent = m.hit_rate_display;
    el("kpi-overhyped").textContent = String(m.overhyped_count);

    renderAspectRail();
    renderPlayers();
    renderOverhyped();
    try {
      const mlRes = await fetch("eda_ml_summary.json");
      if (mlRes.ok) {
        state.edaMl = await mlRes.json();
      }
    } catch (_err) {
      state.edaMl = null;
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
"""
