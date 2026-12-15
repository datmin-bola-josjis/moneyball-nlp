(function () {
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
