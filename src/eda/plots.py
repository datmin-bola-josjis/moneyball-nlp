"""High-DPI matplotlib visualizations for CRISP-DM Data Understanding & EDA.

Generates 8 focused, publication-grade figures answering specific analytical
questions across all four EDA pillars (A: Profiling, B: Player & Market Value,
C: Text & NLP, D: Multivariate & Discrepancies).
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "moneyball-mpl"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.eda.loader import LoadedWorkspace  # noqa: E402

PALETTE = {
    "navy": "#1E3A5F",
    "teal": "#0F766E",
    "emerald": "#059669",
    "amber": "#D97706",
    "crimson": "#DC2626",
    "slate": "#475569",
    "muted": "#94A3B8",
    "bg": "#FFFFFF",
    "grid": "#E2E8F0",
    "purple": "#6D28D9",
}


def _apply_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": PALETTE["bg"],
            "axes.facecolor": PALETTE["bg"],
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "axes.grid": True,
            "grid.color": PALETTE["grid"],
            "grid.linewidth": 0.7,
            "grid.alpha": 0.8,
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.2,
            "figure.titlesize": 13,
            "figure.titleweight": "bold",
        }
    )


def _save(fig: plt.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_01_profiling_missingness_and_target(eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar A: Missingness profile, sample cohort funnel, and target class balance by position."""
    _apply_style()
    df = eda["players_master"]
    target_df = eda["target_distribution"]
    positions = ["GK", "DEF", "MID", "FWD"]

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))

    # Panel 1: Missingness on key variables
    ax = axes[0]
    miss_cols = [
        ("buzz_percentile", "buzz_percentile\n(censored quota)"),
        ("rating_above_median", "rating_above_median\n(<NA> unrated)"),
        ("rating_pos_zscore", "rating_pos_zscore\n(<NA> unrated)"),
        ("text_quality_score", "text_quality_score\n(<10 texts)"),
        ("aspect_sent_mean", "aspect_sent_mean\n(0 aspect hits)"),
        ("market_value_eur", "market_value_eur"),
        ("minutes", "minutes"),
    ]
    labels = [lbl for _, lbl in miss_cols]
    pcts = [float(df[c].isna().mean() * 100.0) if c in df.columns else 0.0 for c, _ in miss_cols]
    colors = [PALETTE["amber"] if p > 0 else PALETTE["emerald"] for p in pcts]
    y = np.arange(len(labels))
    bars = ax.barh(y, pcts, color=colors, edgecolor="#334155", linewidth=0.5)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 136)
    ax.set_xlabel("Missing Values (%)")
    ax.set_title("A1. Missingness & Censoring (n=70)")
    ax.grid(axis="y", visible=False)
    for bar, p in zip(bars, pcts):
        cnt = int(round(p / 100.0 * len(df)))
        ax.text(p + 1.8, bar.get_y() + bar.get_height() / 2, f"{p:.1f}% ({cnt})", va="center", fontsize=8)

    # Panel 2: Target class distribution across cohorts
    ax = axes[1]
    cohort_labels = ["All Sample\n(n=70)", "All Rated\n(n=60)", "Eligible ML\n(n>=10, n=55)", "Sufficient\n(n>=30, n=48)"]
    x = np.arange(len(target_df))
    pos_v = target_df["n_positive_above_median"].to_numpy()
    neg_v = target_df["n_negative_at_or_below_median"].to_numpy()
    na_v = target_df["n_missing_na"].to_numpy()
    ax.bar(x, pos_v, color=PALETTE["emerald"], label="Above Median (1)")
    ax.bar(x, neg_v, bottom=pos_v, color=PALETTE["crimson"], alpha=0.85, label="<= Median (0)")
    ax.bar(x, na_v, bottom=pos_v + neg_v, color=PALETTE["muted"], label="Unrated (<NA>)")
    for i, (pv, nv, av) in enumerate(zip(pos_v, neg_v, na_v)):
        if pv:
            ax.text(i, pv / 2, str(pv), ha="center", va="center", color="white", fontweight="bold", fontsize=8.5)
        if nv:
            ax.text(i, pv + nv / 2, str(nv), ha="center", va="center", color="white", fontweight="bold", fontsize=8.5)
        if av:
            ax.text(i, pv + nv + av / 2, str(av), ha="center", va="center", color="#1E293B", fontweight="bold", fontsize=8.5)
    ax.set_xticks(x, cohort_labels[: len(target_df)])
    ax.set_ylabel("Number of Players")
    ax.set_title("A2. Target Cohort & Class Balance")
    ax.legend(loc="upper right", frameon=True)
    ax.grid(axis="x", visible=False)

    # Panel 3: Eligible class split by position group
    ax = axes[2]
    elig = df[df["rating_above_median"].notna() & (df["n_texts"].fillna(0) >= 10)]
    pos_counts = [int(((elig["position_group"] == g) & (elig["rating_above_median"] == True)).sum()) for g in positions]  # noqa: E712
    neg_counts = [int(((elig["position_group"] == g) & (elig["rating_above_median"] == False)).sum()) for g in positions]  # noqa: E712
    xp = np.arange(len(positions))
    w = 0.36
    b1 = ax.bar(xp - w / 2, pos_counts, width=w, color=PALETTE["emerald"], label="Above Median (1)")
    b2 = ax.bar(xp + w / 2, neg_counts, width=w, color=PALETTE["crimson"], alpha=0.85, label="<= Median (0)")
    for b in (*b1, *b2):
        h = int(b.get_height())
        ax.text(b.get_x() + b.get_width() / 2, h + 0.25, str(h), ha="center", va="bottom", fontsize=8.5)
    ax.set_xticks(xp, positions)
    ax.set_ylim(0, max(pos_counts + neg_counts) + 2.2)
    ax.set_ylabel("Eligible Players (n=55)")
    ax.set_title("A3. Eligible Target Split by Position")
    ax.legend(loc="upper left", frameon=True)
    ax.grid(axis="x", visible=False)

    fig.suptitle("Pillar A — Dataset Profiling: Missingness, Cohort Filtering, and Target Class Balance", y=1.03)
    fig.tight_layout()
    return _save(fig, out_dir / "01_profiling_missingness_and_target.png")


def plot_02_club_and_representativeness(eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar B: 20-club distribution, 4x4 stratification matrix, and sample vs 340-player population."""
    _apply_style()
    club_df = eda["club_distribution"]
    strat = eda["stratification_matrix"]
    pop_bench = eda["population_benchmarks"]

    fig = plt.figure(figsize=(15.5, 6.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1.0], hspace=0.45, wspace=0.28)
    ax_club = fig.add_subplot(gs[:, 0])
    ax_strat = fig.add_subplot(gs[0, 1])
    ax_rep = fig.add_subplot(gs[1, 1])

    # Club distribution (all 20 clubs)
    y = np.arange(len(club_df))
    vals = club_df["n_sample_players"].to_numpy()
    cols = [PALETTE["crimson"] if v == 0 else PALETTE["navy"] for v in vals]
    bars = ax_club.barh(y, vals, color=cols, alpha=0.9)
    ax_club.set_yticks(y, club_df["club"])
    ax_club.invert_yaxis()
    ax_club.set_xlim(0, max(vals) + 1.5)
    ax_club.set_xlabel("Players in Locked Sample (Total = 70)")
    ax_club.set_title("B1. Sample Coverage Across 20 EPL Clubs (19/20 Represented)")
    ax_club.grid(axis="y", visible=False)
    for bar, v in zip(bars, vals):
        txt = "0 (absent)" if v == 0 else str(v)
        ax_club.text(v + 0.12, bar.get_y() + bar.get_height() / 2, txt, va="center", fontsize=8)

    # 4x4 Stratification matrix
    mat = strat.to_numpy(dtype=float)
    im = ax_strat.imshow(mat, cmap="Blues", vmin=0, vmax=max(6, float(mat.max())), aspect="auto")
    ax_strat.set_xticks(range(strat.shape[1]), strat.columns)
    ax_strat.set_yticks(range(strat.shape[0]), strat.index)
    ax_strat.set_title("B2. Locked Sample Strata (Position × Market Value Quartile)")
    ax_strat.grid(False)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = int(mat[i, j])
            ax_strat.text(j, i, str(val), ha="center", va="center", color="white" if val >= 4 else "#1E293B", fontweight="bold")
    fig.colorbar(im, ax=ax_strat, fraction=0.046, pad=0.04, label="Players")

    # Population vs Sample representativeness
    if not pop_bench.empty:
        x = np.arange(len(pop_bench))
        w = 0.28
        pop_cov = pop_bench["pop_rating_coverage"].to_numpy() * 100.0
        samp_cov = pop_bench["sample_rating_coverage"].to_numpy() * 100.0
        samp_rate = pop_bench["sampling_rate"].to_numpy() * 100.0
        ax_rep.bar(x - w, pop_cov, width=w, color=PALETTE["slate"], label="Pop. Rating Coverage %")
        ax_rep.bar(x, samp_cov, width=w, color=PALETTE["teal"], label="Sample Rating Coverage %")
        ax_rep.bar(x + w, samp_rate, width=w, color=PALETTE["amber"], label="Sampling Rate (Sample/Pop %)")
        ax_rep.set_xticks(x, pop_bench["position_group"])
        ax_rep.set_ylim(0, 145)
        ax_rep.set_ylabel("Percentage (%)")
        ax_rep.set_title("B3. Sample vs 340-Player Population Coverage")
        ax_rep.legend(loc="upper center", ncol=2, fontsize=7.2, frameon=True)
        ax_rep.grid(axis="x", visible=False)
        for i, sr in enumerate(samp_rate):
            ax_rep.text(i + w, sr + 2.0, f"{sr:.0f}%", ha="center", fontsize=7.5)

    fig.suptitle("Pillar B — Club Distribution, Stratified Sampling Balance, and Population Representativeness", y=1.01)
    return _save(fig, out_dir / "02_club_and_sample_representativeness.png")


def plot_03_market_value_and_rating(eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar B: Market value & rating distributions by position and Market Value vs Rating relationship."""
    _apply_style()
    df = eda["players_master"]
    positions = ["GK", "DEF", "MID", "FWD"]
    rng = np.random.default_rng(20252026)

    fig, axes = plt.subplots(1, 3, figsize=(15.8, 4.9))

    # Panel 1: Market value boxplot by position
    ax = axes[0]
    mv_groups = [df.loc[df["position_group"] == p, "market_value_m"].dropna().to_numpy() for p in positions]
    bp = ax.boxplot(mv_groups, tick_labels=positions, patch_artist=True, widths=0.5, showfliers=False)
    pos_colors = [PALETTE["amber"], PALETTE["navy"], PALETTE["teal"], PALETTE["purple"]]
    for patch, c in zip(bp["boxes"], pos_colors):
        patch.set_facecolor(c)
        patch.set_alpha(0.35)
    for i, (vals, c) in enumerate(zip(mv_groups, pos_colors), start=1):
        jitter = rng.uniform(-0.14, 0.14, size=len(vals))
        ax.scatter(np.full(len(vals), i) + jitter, vals, color=c, s=26, alpha=0.85, edgecolors="white", linewidth=0.4)
    ax.set_ylabel("Market Value (€ Millions, FotMob)")
    ax.set_title("B4. Market Value Distribution by Position")
    ax.grid(axis="x", visible=False)

    # Panel 2: Rating z-score boxplot by position
    ax = axes[1]
    rt_groups = [df.loc[df["position_group"] == p, "rating_pos_zscore"].dropna().to_numpy() for p in positions]
    bp2 = ax.boxplot(rt_groups, tick_labels=positions, patch_artist=True, widths=0.5, showfliers=False)
    for patch, c in zip(bp2["boxes"], pos_colors):
        patch.set_facecolor(c)
        patch.set_alpha(0.35)
    for i, (vals, c) in enumerate(zip(rt_groups, pos_colors), start=1):
        jitter = rng.uniform(-0.14, 0.14, size=len(vals))
        ax.scatter(np.full(len(vals), i) + jitter, vals, color=c, s=26, alpha=0.85, edgecolors="white", linewidth=0.4)
    ax.axhline(0.0, color=PALETTE["slate"], linestyle="--", linewidth=1.0, alpha=0.7)
    ax.set_ylabel("FotMob Rating Z-Score (Within Position)")
    ax.set_title("B5. Rating Z-Score Distribution (n=60 Rated)")
    ax.grid(axis="x", visible=False)

    # Panel 3: Market value vs actual rating z-score
    ax = axes[2]
    rated = df[df["rating_pos_zscore"].notna()].copy()
    for q, c in [("Q1", PALETTE["emerald"]), ("Q2", PALETTE["teal"]), ("Q3", PALETTE["amber"]), ("Q4", PALETTE["crimson"])]:
        sub = rated[rated["price_quartile"] == q]
        ax.scatter(
            sub["market_value_m"],
            sub["rating_pos_zscore"],
            c=c,
            s=48,
            alpha=0.85,
            edgecolors="white",
            linewidth=0.5,
            label=f"{q} (n={len(sub)})",
        )
    # Trendline in log10(market_value_m)
    logx = np.log10(rated["market_value_m"].clip(lower=0.5))
    slope, intercept = np.polyfit(logx, rated["rating_pos_zscore"], 1)
    xs = np.linspace(rated["market_value_m"].min(), rated["market_value_m"].max(), 100)
    ax.plot(xs, slope * np.log10(xs) + intercept, color=PALETTE["navy"], linestyle="--", linewidth=1.5, label="Log-linear fit")
    ax.axhline(0.0, color=PALETTE["muted"], linestyle=":", linewidth=1.0)
    ax.set_xscale("log")
    ax.set_xlabel("Market Value (€ Millions, log scale)")
    ax.set_ylabel("FotMob Rating Z-Score")
    corr_info = eda["insights"]["key_correlations_eligible"].get("market_value_vs_rating", {})
    rho = corr_info.get("spearman_rho", float("nan"))
    pval = corr_info.get("p_value", float("nan"))
    ax.set_title(f"B6. Market Value vs Performance (ρ={rho:+.2f}, p={pval:.3f})")
    ax.legend(loc="lower right", frameon=True, ncol=2, fontsize=7.6)

    fig.suptitle("Pillar B — Player Market Value, Performance Ratings, and Price-Performance Alignment", y=1.03)
    fig.tight_layout()
    return _save(fig, out_dir / "03_market_value_and_rating_by_position.png")


def plot_04_text_volume_censoring_and_sources(ws: LoadedWorkspace, eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar C: Comment/sentence volume censoring, Reddit vs YouTube volume & sentiment, and text lengths."""
    _apply_style()
    df = eda["players_master"]
    sb = ws.source_breakdown

    fig, axes = plt.subplots(1, 3, figsize=(15.8, 4.8))

    # Panel 1: Comment volume distribution highlighting 60-cap & 100-cap censoring
    ax = axes[0]
    bins = np.arange(0, 110, 10)
    ax.hist(df["n_texts"].dropna(), bins=bins, color=PALETTE["navy"], alpha=0.85, edgecolor="white")
    ax.axvline(10, color=PALETTE["crimson"], linestyle="--", linewidth=1.3, label="Min threshold (10)")
    ax.axvline(30, color=PALETTE["amber"], linestyle="--", linewidth=1.3, label="Sufficient (30)")
    ax.axvline(60, color=PALETTE["emerald"], linestyle="-.", linewidth=1.5, label="Reddit cap (60)")
    ax.set_xlabel("Valid Linked Comments per Player (n_texts)")
    ax.set_ylabel("Number of Players")
    ax.set_title("C1. Comment Volume & Quota Censoring (n=70)")
    ax.legend(loc="upper left", fontsize=7.8, frameon=True)

    # Panel 2: Reddit vs YouTube corpus comparison (sentences & mean sentiment)
    ax = axes[1]
    x = np.arange(len(sb))
    bars = ax.bar(x, sb["sentence_count"], color=[PALETTE["amber"], PALETTE["teal"]], width=0.52, alpha=0.9)
    ax.set_xticks(x, ["Reddit\n(Arctic Shift)", "YouTube\n(5 Whitelist Channels)"])
    ax.set_ylabel("Valid Linked Sentences")
    ax.set_ylim(0, max(sb["sentence_count"]) * 1.24)
    ax.set_title("C2. Corpus Volume & Mean VADER by Source")
    ax.grid(axis="x", visible=False)
    for bar, r in zip(bars, sb.itertuples()):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 90,
            f"{r.sentence_count:,} ({r.sentence_share * 100:.1f}%)\nMean VADER: {r.mean_sentiment:+.3f}\nPlayers: {r.players_with_source}/70",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
        )

    # Panel 3: Sentence word-length distribution by source (curated quotes, capped at 90 words for display)
    ax = axes[2]
    q = ws.quotes_df
    if not q.empty:
        r_w = q.loc[q["source_label"] == "Reddit", "word_count"].clip(upper=90)
        y_w = q.loc[q["source_label"] == "YouTube", "word_count"].clip(upper=90)
        bins_w = np.arange(0, 95, 5)
        ax.hist(r_w, bins=bins_w, density=True, alpha=0.55, color=PALETTE["amber"], label=f"Reddit (med={int(q.loc[q['source_label']=='Reddit','word_count'].median())}w)")
        ax.hist(y_w, bins=bins_w, density=True, alpha=0.55, color=PALETTE["teal"], label=f"YouTube (med={int(q.loc[q['source_label']=='YouTube','word_count'].median())}w)")
        ax.set_xlabel("Words per Sentence (clipped at 90w)")
        ax.set_ylabel("Density")
        p_txt = eda["insights"].get("source_length_test", {}).get("p_value")
        p_str = (", MW p<0.0001" if p_txt < 0.0001 else f", MW p={p_txt:.4f}") if p_txt is not None else ""
        is_full = not bool(ws.corpus_meta.get("quotes_non_aspect_truncated", True))
        unit_lbl = "Sentences" if is_full else "Quotes"
        ax.set_title(f"C3. Sentence Length (n={len(q):,} {unit_lbl}{p_str})")
        ax.legend(loc="upper right", frameon=True, fontsize=8)

    fig.suptitle("Pillar C — Text Volume Censoring, Source Composition, and Sentence Length Characteristics", y=1.03)
    fig.tight_layout()
    return _save(fig, out_dir / "04_text_volume_censoring_and_sources.png")


def plot_05_sentiment_and_aspects(ws: LoadedWorkspace, eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar C: Full-corpus vs curated sentiment distribution, 8-aspect coverage, and aspect x position heatmap."""
    _apply_style()
    asp_df = ws.aspect_corpus.sort_values("mention_count", ascending=True)
    hm = ws.aspect_heatmap
    nlp_counts = ws.corpus_meta.get("nlp_corpus", {}).get("sentiment_counts", {})

    fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.0))

    # Panel 1: Sentiment polarity breakdown (by source in full-corpus mode, or quote-bias check in snapshot mode)
    ax = axes[0]
    labels = ["Positive", "Neutral", "Negative"]
    full_tot = sum(nlp_counts.values()) or 1
    full_pct = [nlp_counts.get(k, 0) / full_tot * 100.0 for k in ("positive", "neutral", "negative")]
    asp_s = ws.aspect_sentences_df
    asp_pct = [float((asp_s["sentiment_label"] == k).mean() * 100.0) if not asp_s.empty else 0.0 for k in ("positive", "neutral", "negative")]
    q_s = ws.quotes_df
    is_full = not bool(ws.corpus_meta.get("quotes_non_aspect_truncated", True))

    x = np.arange(3)
    if is_full and not q_s.empty:
        red_s = q_s[q_s["source_label"] == "Reddit"]
        yt_s = q_s[q_s["source_label"] == "YouTube"]
        red_pct = [float((red_s["sentiment_label"] == k).mean() * 100.0) if not red_s.empty else 0.0 for k in ("positive", "neutral", "negative")]
        yt_pct = [float((yt_s["sentiment_label"] == k).mean() * 100.0) if not yt_s.empty else 0.0 for k in ("positive", "neutral", "negative")]
        w = 0.25
        ax.bar(x - w, red_pct, width=w, color=PALETTE["amber"], label=f"Reddit (n={len(red_s):,})")
        ax.bar(x, yt_pct, width=w, color=PALETTE["teal"], label=f"YouTube (n={len(yt_s):,})")
        ax.bar(x + w, asp_pct, width=w, color=PALETTE["navy"], label=f"Aspect-Bearing (n={len(asp_s)})")
        for i in range(3):
            ax.text(i - w, red_pct[i] + 1.0, f"{red_pct[i]:.1f}%", ha="center", fontsize=7.2)
            ax.text(i, yt_pct[i] + 1.0, f"{yt_pct[i]:.1f}%", ha="center", fontsize=7.2)
            ax.text(i + w, asp_pct[i] + 1.0, f"{asp_pct[i]:.1f}%", ha="center", fontsize=7.2)
        sent_p = eda["insights"].get("source_sentiment_test", {}).get("p_value")
        p_note = ("MW p<0.0001" if sent_p < 0.0001 else f"MW p={sent_p:.4f}") if sent_p is not None else ""
        ax.set_title(f"C4. VADER Polarity: Reddit vs YouTube vs Aspect ({p_note})")
    else:
        q_pct = [float((q_s["sentiment_label"] == k).mean() * 100.0) if not q_s.empty else 0.0 for k in ("positive", "neutral", "negative")]
        w = 0.26
        ax.bar(x - w, full_pct, width=w, color=PALETTE["navy"], label=f"Full Corpus (n={full_tot:,})")
        ax.bar(x, asp_pct, width=w, color=PALETTE["teal"], label=f"Aspect Sentences (n={len(asp_s)})")
        ax.bar(x + w, q_pct, width=w, color=PALETTE["amber"], alpha=0.85, label=f"Curated Quotes (n={len(q_s):,})")
        for i in range(3):
            ax.text(i - w, full_pct[i] + 1.0, f"{full_pct[i]:.1f}%", ha="center", fontsize=7.4)
            ax.text(i, asp_pct[i] + 1.0, f"{asp_pct[i]:.1f}%", ha="center", fontsize=7.4)
            ax.text(i + w, q_pct[i] + 1.0, f"{q_pct[i]:.1f}%", ha="center", fontsize=7.4)
        ax.set_title("C4. Sentiment Distribution & Quote Selection Bias")
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 82)
    ax.set_ylabel("Share of Sentences (%)")
    ax.legend(loc="upper right", fontsize=7.5, frameon=True)
    ax.grid(axis="x", visible=False)

    # Panel 2: 8-aspect mention count colored by mean sentiment
    ax = axes[1]
    y = np.arange(len(asp_df))
    bars = ax.barh(y, asp_df["mention_count"], color=PALETTE["teal"], alpha=0.88)
    ax.set_yticks(y, asp_df["aspect"])
    ax.set_xlim(0, max(asp_df["mention_count"]) * 1.44)
    ax.set_xlabel(f"Matched Sentences (Total Mentions = {int(asp_df['mention_count'].sum()):,})")
    ax.set_title("C5. 8-Aspect Coverage & Mean VADER")
    ax.grid(axis="y", visible=False)
    for bar, r in zip(bars, asp_df.itertuples()):
        ax.text(
            bar.get_width() + 4,
            bar.get_y() + bar.get_height() / 2,
            f"{r.mention_count} ({r.mean_sentiment:+.2f}, {r.players_covered}/70p)",
            va="center",
            fontsize=8,
        )

    # Panel 3: Aspect x Position heatmap
    ax = axes[2]
    mat = hm.to_numpy(dtype=float)
    im = ax.imshow(mat, cmap="RdYlGn", vmin=-0.15, vmax=0.60, aspect="auto")
    ax.set_xticks(range(hm.shape[1]), hm.columns)
    ax.set_yticks(range(hm.shape[0]), hm.index)
    ax.set_title("C6. Mean VADER Sentiment: Aspect × Position")
    ax.grid(False)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:+.2f}", ha="center", va="center", fontsize=8, color="#0F172A", fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Mean VADER")

    fig.suptitle("Pillar C — Sentiment Polarity, 8 Football Aspects Coverage, and Positional Sentiment Map", y=1.03)
    fig.tight_layout()
    return _save(fig, out_dir / "05_sentiment_and_eight_aspects.png")


def plot_06_multivariate_correlations_and_aspects(eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar D: Spearman correlation heatmap and per-aspect sentiment vs rating performance chart."""
    _apply_style()
    sp_full = eda["spearman_matrix"]
    keep_cols = [
        "market_value_m",
        "minutes",
        "age_years",
        "n_texts",
        "reddit_count",
        "youtube_count",
        "youtube_share",
        "n_aspects_covered",
        "player_aspect_weighted_mean",
        "text_quality_score",
        "rating_pos_zscore",
    ]
    cols = [c for c in keep_cols if c in sp_full.columns]
    sp = sp_full.loc[cols, cols]
    short_names = {
        "market_value_m": "Market Value (€M)",
        "minutes": "Minutes",
        "age_years": "Age (yrs)",
        "n_texts": "Comments (n_texts)",
        "reddit_count": "Reddit Sentences",
        "youtube_count": "YouTube Sentences",
        "youtube_share": "YouTube Share",
        "n_aspects_covered": "Aspects Covered",
        "player_aspect_weighted_mean": "Aspect Sent. Mean",
        "text_quality_score": "Text Quality Score",
        "rating_pos_zscore": "Rating Z-Score",
    }
    labels = [short_names.get(c, c) for c in cols]
    asp_perf = eda["aspect_performance"].sort_values("spearman_mean_vs_rating_z", ascending=True)

    fig, axes = plt.subplots(1, 2, figsize=(15.8, 6.2), gridspec_kw={"width_ratios": [1.3, 1.0]})

    # Panel 1: Lower-triangle Spearman correlation heatmap
    ax = axes[0]
    mat = sp.to_numpy(dtype=float)
    mask = np.triu(np.ones_like(mat, dtype=bool), k=1)
    masked = np.ma.array(mat, mask=mask)
    im = ax.imshow(masked, cmap="RdBu_r", vmin=-1.0, vmax=1.0, aspect="auto")
    ax.set_xticks(range(len(labels)), labels, rotation=38, ha="right", fontsize=8.2)
    ax.set_yticks(range(len(labels)), labels, fontsize=8.2)
    ax.set_title("D1. Spearman Correlation Matrix (Eligible Rated Players, n=55)")
    ax.grid(False)
    for i in range(len(labels)):
        for j in range(i + 1):
            v = mat[i, j]
            if not np.isnan(v):
                txt_col = "white" if abs(v) > 0.55 else "#0F172A"
                ax.text(j, i, f"{v:+.2f}", ha="center", va="center", fontsize=7.5, color=txt_col)
    fig.colorbar(im, ax=ax, fraction=0.042, pad=0.03, label="Spearman ρ")

    # Panel 2: Per-aspect sentiment vs rating_pos_zscore
    ax = axes[1]
    y = np.arange(len(asp_perf))
    rhos = asp_perf["spearman_mean_vs_rating_z"].to_numpy()
    pvals = asp_perf["spearman_p"].to_numpy()
    ns = asp_perf["eligible_players_observed"].to_numpy()
    bar_colors = [
        PALETTE["emerald"] if (pd.notna(p) and p < 0.05 and r > 0)
        else (PALETTE["teal"] if r > 0 else PALETTE["crimson"])
        for r, p in zip(rhos, pvals)
    ]
    bars = ax.barh(y, rhos, color=bar_colors, alpha=0.88, edgecolor="#334155", linewidth=0.5)
    ax.axvline(0.0, color="#334155", linewidth=1.0)
    ax.set_yticks(y, asp_perf["aspect"])
    ax.set_xlim(-0.82, 0.96)
    ax.set_xlabel("Spearman ρ (Aspect Mean Sentiment vs Rating Z-Score)")
    ax.set_title("D2. Per-Aspect Sentiment Link to Actual Rating")
    ax.grid(axis="y", visible=False)
    for bar, r, p, n in zip(bars, rhos, pvals, ns):
        offset = 0.02 if r >= 0 else -0.02
        ha = "left" if r >= 0 else "right"
        star = " *" if pd.notna(p) and p < 0.05 else ""
        ax.text(r + offset, bar.get_y() + bar.get_height() / 2, f"{r:+.2f} (n={n}, p={p:.3f}){star}", va="center", ha=ha, fontsize=8)

    fig.suptitle("Pillar D — Multivariate Correlations and Aspect-Level Performance Alignment (* p < 0.05)", y=1.02)
    fig.tight_layout()
    return _save(fig, out_dir / "06_multivariate_correlations_and_aspects.png")


def plot_07_sentiment_vs_rating_discrepancies(eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar D: Sentiment vs Rating discrepancy quadrants and Text Quality Score vs Market Value."""
    _apply_style()
    disc = eda["discrepancy_players"]
    df = eda["players_master"]

    fig, axes = plt.subplots(1, 2, figsize=(15.8, 5.8))

    # Panel 1: Quadrant scatter of TQS vs Rating Z-Score
    ax = axes[0]
    quad_colors = {
        "Aligned High (High Text, Above Median)": PALETTE["emerald"],
        "Contrast: High Sentiment / Low Rating": PALETTE["amber"],
        "Contrast: Low Sentiment / High Rating": PALETTE["purple"],
        "Aligned Low (Low Text, Below/Eq Median)": PALETTE["crimson"],
    }
    for quad, color in quad_colors.items():
        sub = disc[disc["quadrant"] == quad]
        if sub.empty:
            continue
        ax.scatter(
            sub["text_quality_score"],
            sub["rating_pos_zscore"],
            s=sub["n_texts"].clip(lower=15) * 1.2,
            c=color,
            alpha=0.82,
            edgecolors="white",
            linewidth=0.6,
            label=f"{quad} (n={len(sub)})",
        )
    # Highlight validated undervalued player
    uv = disc[disc["undervalued_flag"].astype(bool)]
    if not uv.empty:
        ax.scatter(
            uv["text_quality_score"],
            uv["rating_pos_zscore"],
            s=230,
            facecolors="none",
            edgecolors="#0F172A",
            linewidth=2.2,
            label="Validated Undervalued (Stage E)",
        )
    tqs_med = float(disc["text_quality_score"].median())
    ax.axvline(tqs_med, color=PALETTE["slate"], linestyle="--", linewidth=1.0, alpha=0.7)
    ax.axhline(0.0, color=PALETTE["slate"], linestyle="--", linewidth=1.0, alpha=0.7)

    # Annotate top contrast players + undervalued candidate cleanly
    hi_lo = disc[disc["quadrant"] == "Contrast: High Sentiment / Low Rating"].head(3)
    lo_hi = disc[disc["quadrant"] == "Contrast: Low Sentiment / High Rating"].sort_values("discrepancy_tqs_z_minus_rating_z").head(3)
    to_label = pd.concat([hi_lo, lo_hi, uv]).drop_duplicates("player_id")
    custom_offsets = {
        "Gabriel Gudmundsson": (-60, 22),
        "Brenden Aaronson": (-40, -34),
        "Brian Brobbey": (-84, -28),
        "Bruno Guimarães": (-96, -2),
        "Mohamed Salah": (-12, 16),
        "Diego Gómez": (8, 8),
        "Rodrigo Bentancur": (10, 10),
    }
    for r in to_label.itertuples():
        dx, dy = custom_offsets.get(r.name_canonical, (8, 8))
        ax.annotate(
            r.name_canonical,
            (r.text_quality_score, r.rating_pos_zscore),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=7.6,
            fontweight="bold",
            arrowprops={"arrowstyle": "-", "color": "#64748B", "lw": 0.7},
            bbox={"boxstyle": "round,pad=0.18", "fc": "white", "ec": "#CBD5E1", "alpha": 0.9},
        )
    ax.set_xlim(-0.01, 0.34)
    ax.set_ylim(-2.3, 3.8)
    corr_tqs = eda["insights"]["key_correlations_eligible"].get("tqs_vs_rating", {})
    ax.set_xlabel("Text Quality Score (Shrunk VADER, -1..+1)")
    ax.set_ylabel("FotMob Rating Z-Score (Within Position)")
    ax.set_title(f"D3. Sentiment vs Performance Quadrants (n={len(disc)}, ρ={corr_tqs.get('spearman_rho', 0):+.2f})")
    ax.legend(loc="upper left", fontsize=7.2, frameon=True)

    # Panel 2: Text Quality Score vs Market Value (showing initial candidates)
    ax = axes[1]
    scored = df[df["text_quality_score"].notna()].copy()
    status_groups = [
        ("Above Median", scored[scored["rating_above_median"] == True], PALETTE["emerald"]),  # noqa: E712
        ("<= Median", scored[scored["rating_above_median"] == False], PALETTE["crimson"]),  # noqa: E712
        ("Unrated (<NA>)", scored[scored["rating_above_median"].isna()], PALETTE["muted"]),
    ]
    for lbl, sub, col in status_groups:
        ax.scatter(
            sub["market_value_m"],
            sub["text_quality_score"],
            s=sub["n_texts"].clip(lower=15) * 1.1,
            c=col,
            alpha=0.82,
            edgecolors="white",
            linewidth=0.6,
            label=f"{lbl} (n={len(sub)})",
        )
    cand_ids = {c["player_id"] for c in eda["insights"].get("initial_text_price_candidates", [])}
    cands = scored[scored["player_id"].isin(cand_ids)]
    if not cands.empty:
        ax.scatter(
            cands["market_value_m"],
            cands["text_quality_score"],
            s=220,
            facecolors="none",
            edgecolors=PALETTE["navy"],
            linewidth=2.0,
            label=f"Stage E Initial Candidates (n={len(cands)})",
        )
        for idx, r in enumerate(cands.itertuples()):
            ax.annotate(
                f"{r.name_canonical}",
                (r.market_value_m, r.text_quality_score),
                xytext=(7, 5 if idx % 2 == 0 else -12),
                textcoords="offset points",
                fontsize=7.8,
                fontweight="bold",
                bbox={"boxstyle": "round,pad=0.18", "fc": "white", "ec": "#94A3B8", "alpha": 0.9},
            )
    ax.set_xscale("log")
    corr_mv = eda["insights"]["key_correlations_eligible"].get("tqs_vs_market_value", {})
    ax.set_xlabel("Market Value (€ Millions, log scale)")
    ax.set_ylabel("Text Quality Score")
    ax.set_title(f"D4. Text Quality Score vs Market Value (ρ={corr_mv.get('spearman_rho', 0):+.2f}, p={corr_mv.get('p_value', 1):.3f})")
    ax.legend(loc="lower left", fontsize=7.6, frameon=True)

    fig.suptitle("Pillar D — Sentiment-Performance Contrast Cases and Price Independence Check", y=1.02)
    fig.tight_layout()
    return _save(fig, out_dir / "07_sentiment_vs_rating_discrepancies.png")


def plot_08_vader_limitations_and_volume_bias(ws: LoadedWorkspace, eda: dict[str, Any], out_dir: Path) -> Path:
    """Pillar C & D: Manual VADER confusion matrix alongside YouTube popularity/media-attention bias."""
    _apply_style()
    df = eda["players_master"]
    elig = df[df["rating_pos_zscore"].notna() & (df["n_texts"].fillna(0) >= 10)].copy()
    meval = ws.corpus_meta.get("manual_eval", {})
    conf = meval.get("vader_confusion", {})

    fig, axes = plt.subplots(1, 2, figsize=(15.0, 5.2))

    # Panel 1: Manual VADER confusion matrix (98 valid sentences from evaluasi_pemodelan.md)
    ax = axes[0]
    classes = ["positive", "neutral", "negative"]
    mat = np.array([[conf.get(g, {}).get(p, 0) for p in classes] for g in classes], dtype=float)
    im = ax.imshow(mat, cmap="OrRd", aspect="auto")
    ax.set_xticks(range(3), [f"Pred: {c}" for c in classes])
    ax.set_yticks(range(3), [f"Gold: {c}" for c in classes])
    acc = meval.get("vader_accuracy", float("nan"))
    mf1 = meval.get("vader_macro_f1", float("nan"))
    ax.set_title(f"C7. VADER Manual Eval Confusion Matrix (n=98)\nAcc={acc * 100:.1f}% (<75% target) | Macro-F1={mf1:.3f}")
    ax.grid(False)
    for i in range(3):
        for j in range(3):
            v = int(mat[i, j])
            pct = v / mat[i].sum() * 100.0 if mat[i].sum() > 0 else 0.0
            ax.text(
                j,
                i,
                f"{v}\n({pct:.0f}%)",
                ha="center",
                va="center",
                color="white" if v >= 15 else "#0F172A",
                fontweight="bold",
                fontsize=9.5,
            )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Sentences")

    # Panel 2: YouTube media-attention confound (YouTube volume vs Market Value & Rating)
    ax = axes[1]
    sc = ax.scatter(
        elig["market_value_m"],
        elig["youtube_count"],
        c=elig["rating_pos_zscore"],
        cmap="RdYlGn",
        vmin=-1.5,
        vmax=1.8,
        s=70,
        edgecolors="#334155",
        linewidth=0.6,
        alpha=0.9,
    )
    ax.set_xscale("log")
    yt_mv = eda["insights"]["key_correlations_eligible"].get("youtube_count_vs_market_value", {})
    yt_rt = eda["insights"]["key_correlations_eligible"].get("youtube_count_vs_rating", {})
    yt_mv_p = yt_mv.get("p_value", 1.0)
    yt_rt_p = yt_rt.get("p_value", 1.0)
    mv_p_s = "p<0.001" if yt_mv_p < 0.001 else f"p={yt_mv_p:.3f}"
    rt_p_s = "p<0.001" if yt_rt_p < 0.001 else f"p={yt_rt_p:.3f}"
    ax.set_xlabel("Market Value (€ Millions, log scale)")
    ax.set_ylabel("YouTube Linked Sentences per Player")
    ax.set_title(
        f"C8/D5. Media-Attention Bias: YouTube Volume vs Price & Rating\n"
        f"vs Price ρ={yt_mv.get('spearman_rho', 0):+.2f} ({mv_p_s}) | "
        f"vs Rating ρ={yt_rt.get('spearman_rho', 0):+.2f} ({rt_p_s})"
    )
    fig.colorbar(sc, ax=ax, fraction=0.046, pad=0.04, label="Rating Z-Score")

    fig.suptitle("Pillar C/D — VADER Lexicon Limitations and Media-Attention Confounding Bias", y=1.03)
    fig.tight_layout()
    return _save(fig, out_dir / "08_vader_limitations_and_popularity_bias.png")


def plot_09_population_vs_sample_and_rating(ws: LoadedWorkspace, eda: dict[str, Any], out_dir: Path) -> Path | None:
    """Pillar B (Full 340-Player Population): Market Value vs FotMob Rating & Sample Representativeness."""
    if ws.metrics_df is None or ws.metrics_df.empty:
        return None
    _apply_style()
    pop = ws.metrics_df.copy()
    pop["market_value_m"] = pd.to_numeric(pop["market_value_eur"], errors="coerce") / 1e6
    pop["avg_rating"] = pd.to_numeric(pop["avg_rating"], errors="coerce")
    pop["minutes"] = pd.to_numeric(pop["minutes"], errors="coerce")
    locked_ids = set(ws.text_sample["player_id"].astype(str))
    pop["in_locked"] = pop["player_id"].astype(str).isin(locked_ids)

    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.4), gridspec_kw={"width_ratios": [1.3, 1.0]})

    # Panel 1: All 288 rated Premier League players — Market Value vs Actual FotMob Rating
    ax = axes[0]
    rated = pop[pop["avg_rating"].notna()].copy()
    non_samp = rated[~rated["in_locked"]]
    samp = rated[rated["in_locked"]]
    ax.scatter(
        non_samp["market_value_m"],
        non_samp["avg_rating"],
        c=PALETTE["muted"],
        s=34,
        alpha=0.55,
        edgecolors="white",
        linewidth=0.4,
        label=f"Non-Sample PL Rated (n={len(non_samp)})",
    )
    ax.scatter(
        samp["market_value_m"],
        samp["avg_rating"],
        c=PALETTE["teal"],
        s=52,
        alpha=0.9,
        edgecolors="#0F172A",
        linewidth=0.6,
        label=f"Locked Sample Rated (n={len(samp)})",
    )
    # Highlight validated undervalued player (Rodrigo Bentancur)
    uv_ids = set(eda["players_master"].loc[eda["players_master"]["undervalued_flag"].astype(bool), "player_id"].astype(str))
    uv_pop = rated[rated["player_id"].astype(str).isin(uv_ids)]
    if not uv_pop.empty:
        ax.scatter(
            uv_pop["market_value_m"],
            uv_pop["avg_rating"],
            s=190,
            facecolors="none",
            edgecolors=PALETTE["crimson"],
            linewidth=2.2,
            label="Validated Undervalued (Stage E)",
        )
        for r in uv_pop.itertuples():
            ax.annotate(
                f"{r.name_canonical}\n(€{r.market_value_m:.1f}M, {r.avg_rating:.2f})",
                (r.market_value_m, r.avg_rating),
                xytext=(-90, 26),
                textcoords="offset points",
                fontsize=7.8,
                fontweight="bold",
                arrowprops={"arrowstyle": "->", "color": PALETTE["crimson"], "lw": 1.0},
                bbox={"boxstyle": "round,pad=0.2", "fc": "white", "ec": PALETTE["crimson"], "alpha": 0.92},
            )
    logx = np.log10(rated["market_value_m"].clip(lower=0.5))
    slope, intercept = np.polyfit(logx, rated["avg_rating"], 1)
    xs = np.linspace(rated["market_value_m"].min(), rated["market_value_m"].max(), 120)
    ax.plot(xs, slope * np.log10(xs) + intercept, color=PALETTE["navy"], linestyle="--", linewidth=1.6, label="Population Log-Linear Fit")
    ax.set_xscale("log")
    ax.set_xlabel("FotMob Market Value (€ Millions, log scale)")
    ax.set_ylabel("FotMob Season Average Rating")
    pop_mv_rt = eda["insights"].get("population_analysis", {}).get("pop_mv_vs_avg_rating", {})
    rho_p = pop_mv_rt.get("spearman_rho", float("nan"))
    p_p = pop_mv_rt.get("p_value", float("nan"))
    p_lbl = "p<0.0001" if pd.notna(p_p) and p_p < 0.0001 else f"p={p_p:.4f}"
    ax.set_title(f"B7. Full PL Population (n={len(rated)} Rated): Market Value vs Rating (ρ={rho_p:+.2f}, {p_lbl})")
    ax.legend(loc="lower right", frameon=True, fontsize=7.8)

    # Panel 2: Sample vs Population Representativeness (Normalized Quantile / KS & MW p-values)
    ax = axes[1]
    rep_df = eda["population_representativeness"]
    if not rep_df.empty:
        vars_order = ["market_value_m", "minutes", "avg_rating", "rating_pos_zscore", "age_years"]
        rep_sub = rep_df.set_index("variable").reindex([v for v in vars_order if v in rep_df["variable"].values]).reset_index()
        nice = {
            "market_value_m": "Market Value (€M)",
            "minutes": "Minutes Played",
            "avg_rating": "FotMob Avg Rating",
            "rating_pos_zscore": "Rating Z-Score",
            "age_years": "Age (Years)",
        }
        y = np.arange(len(rep_sub))
        w = 0.34
        mw_ps = rep_sub["mannwhitney_p"].to_numpy()
        ks_ps = rep_sub["ks_p"].to_numpy()
        ax.barh(y - w / 2, mw_ps, height=w, color=PALETTE["navy"], alpha=0.88, label="Mann-Whitney U p-value")
        ax.barh(y + w / 2, ks_ps, height=w, color=PALETTE["teal"], alpha=0.88, label="2-Sample KS p-value")
        ax.axvline(0.05, color=PALETTE["crimson"], linestyle="--", linewidth=1.4, label="α = 0.05 (No Bias Threshold)")
        ax.set_yticks(y, [nice.get(v, v) for v in rep_sub["variable"]])
        ax.invert_yaxis()
        ax.set_xlim(0, 1.15)
        ax.set_xlabel("Two-Sided Test p-value (Sample n=70 vs Non-Sample n=270)")
        ax.set_title("B8. Formal Representativeness Tests (Higher p = Closer Match)")
        ax.grid(axis="y", visible=False)
        for i, (mp, kp) in enumerate(zip(mw_ps, ks_ps)):
            ax.text(mp + 0.02, i - w / 2, f"{mp:.3f}", va="center", fontsize=7.8)
            ax.text(kp + 0.02, i + w / 2, f"{kp:.3f}", va="center", fontsize=7.8)
        ax.legend(loc="lower right", frameon=True, fontsize=7.8)

    fig.suptitle("Pillar B (Full 340-Player Population) — Price vs Actual Rating and Sample Representativeness Audit", y=1.02)
    fig.tight_layout()
    return _save(fig, out_dir / "09_population_vs_sample_and_rating.png")


def generate_all_eda_plots(ws: LoadedWorkspace, eda: dict[str, Any], out_dir: Path) -> list[Path]:
    """Generate all high-DPI EDA figures (8 core + 9th full-population chart when metrics_numeric is present)."""
    paths = [
        plot_01_profiling_missingness_and_target(eda, out_dir),
        plot_02_club_and_representativeness(eda, out_dir),
        plot_03_market_value_and_rating(eda, out_dir),
        plot_04_text_volume_censoring_and_sources(ws, eda, out_dir),
        plot_05_sentiment_and_aspects(ws, eda, out_dir),
        plot_06_multivariate_correlations_and_aspects(eda, out_dir),
        plot_07_sentiment_vs_rating_discrepancies(eda, out_dir),
        plot_08_vader_limitations_and_volume_bias(ws, eda, out_dir),
    ]
    p9 = plot_09_population_vs_sample_and_rating(ws, eda, out_dir)
    if p9 is not None:
        paths.append(p9)
    return paths
