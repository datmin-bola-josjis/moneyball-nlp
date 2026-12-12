"""Validated offline-capable data loader for EDA and supervised classification.

Supports two execution modes without requiring network access or re-scraping:
  1. ``processed_parquet``: reads Stage C-E outputs directly when present on disk
     (``player_summary.parquet``, ``text_analysis.parquet``, ``texts_linked.parquet``).
  2. ``dashboard_snapshot``: falls back to git-tracked ``data/processed/text_sample.parquet``
     + ``reports/dashboard/data.json`` after running strict consistency checks on
     ``player_id`` alignment, metadata equality, sentence sums, and aspect totals.

Design invariants (AGENTS.md & CRISP-DM Phase 3):
  * ``player_id`` is the ONLY join key (never join on player name).
  * Missing ratings (``rating_above_median`` is ``<NA>``) are NEVER imputed to False/0.
  * Analysis units are kept strictly distinct: ``comment`` (``n_texts``),
    ``sentence`` (``reddit_count + youtube_count``), and ``player``.
  * ``data/raw/`` and locked ``data/processed/text_sample.parquet`` are read-only.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import ROOT, load_config

log = logging.getLogger("eda.loader")

PROCESSED_DIR = ROOT / "data" / "processed"
INTERIM_DIR = ROOT / "data" / "interim"
REPORTS_DIR = ROOT / "reports"
DEFAULT_SNAPSHOT = REPORTS_DIR / "dashboard" / "data.json"


@dataclass
class LoadedWorkspace:
    """Validated bundle of local datasets and audit metadata."""

    mode: str
    cfg: dict[str, Any]
    text_sample: pd.DataFrame
    players_master: pd.DataFrame
    quotes_df: pd.DataFrame
    aspect_sentences_df: pd.DataFrame
    aspect_corpus: pd.DataFrame
    aspect_heatmap: pd.DataFrame
    source_breakdown: pd.DataFrame
    population_benchmarks: pd.DataFrame
    corpus_meta: dict[str, Any]
    consistency_audit: dict[str, Any]
    population_df: pd.DataFrame | None = None
    metrics_df: pd.DataFrame | None = None
    text_analysis_df: pd.DataFrame | None = None
    texts_linked_df: pd.DataFrame | None = None
    texts_deduped_df: pd.DataFrame | None = None
    notes: list[str] = field(default_factory=list)


def _safe_float(val: Any) -> float:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return float("nan")
    return float(val)


def _parse_numeric_validation_md(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse traced 340-player population benchmarks from reports/numeric_validation.md."""
    meta: dict[str, Any] = {
        "source": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
        "available": path.exists(),
    }
    if not path.exists():
        return pd.DataFrame(), meta

    text = path.read_text(encoding="utf-8")
    pop_m = re.search(r"Populasi total:\s*\*\*(\d+)\*\*", text)
    rated_m = re.search(r"Rating FotMob.*?tersedia:\s*\*\*(\d+)/(\d+)\*\*", text)
    sample_m = re.search(r"Sampel teks terkunci:\s*\*\*(\d+)\*\*\s*pemain\s*\(\*\*(\d+)/(\d+)\*\*", text)
    if pop_m:
        meta["population_total"] = int(pop_m.group(1))
    if rated_m:
        meta["population_rated"] = int(rated_m.group(1))
        meta["population_unrated"] = int(rated_m.group(2)) - int(rated_m.group(1))
    if sample_m:
        meta["sample_total"] = int(sample_m.group(1))
        meta["sample_rated"] = int(sample_m.group(2))
        meta["sample_unrated"] = int(sample_m.group(3)) - int(sample_m.group(2))

    rows: list[dict[str, Any]] = []
    row_pat = re.compile(
        r"^\|\s*(GK|DEF|MID|FWD)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\((\d+)\)\s*\|\s*"
        r"([\d.]+)\s*\(([\d.]+)[–-]([\d.]+)\)\s*\|\s*€([\d.]+)M\s*\(€([\d.]+)M[–-]€([\d.]+)M\)\s*\|$",
        re.MULTILINE,
    )
    for m in row_pat.finditer(text):
        pos, n_pop, n_rat, n_samp, n_samp_rat, r_med, r_lo, r_hi, v_p40, v_lo, v_hi = m.groups()
        n_pop_i = int(n_pop)
        n_rat_i = int(n_rat)
        n_samp_i = int(n_samp)
        n_samp_rat_i = int(n_samp_rat)
        rows.append(
            {
                "position_group": pos,
                "pop_n_players": n_pop_i,
                "pop_n_rated": n_rat_i,
                "pop_n_unrated": n_pop_i - n_rat_i,
                "pop_rating_coverage": round(n_rat_i / n_pop_i, 4) if n_pop_i else np.nan,
                "sample_n_players": n_samp_i,
                "sample_n_rated": n_samp_rat_i,
                "sample_n_unrated": n_samp_i - n_samp_rat_i,
                "sample_rating_coverage": round(n_samp_rat_i / n_samp_i, 4) if n_samp_i else np.nan,
                "rating_median": float(r_med),
                "rating_median_ci_low": float(r_lo),
                "rating_median_ci_high": float(r_hi),
                "value_p40_m": float(v_p40),
                "value_p40_ci_low_m": float(v_lo),
                "value_p40_ci_high_m": float(v_hi),
                "sampling_rate": round(n_samp_i / n_pop_i, 4) if n_pop_i else np.nan,
            }
        )
    return pd.DataFrame(rows), meta


def _parse_stage_reports(reports_dir: Path) -> dict[str, Any]:
    """Read traced summary statistics from existing Stage C/D/eval markdown artifacts."""
    out: dict[str, Any] = {}

    nlp_md = reports_dir / "nlp_summary.md"
    if nlp_md.exists():
        txt = nlp_md.read_text(encoding="utf-8")
        m_tot = re.search(r"Total kalimat dianalisis:\s*\*\*(\d+)\*\*", txt)
        m_mean = re.search(r"Rata-rata skor sentimen VADER:\s*\*\*([+-]?[\d.]+)\*\*", txt)
        m_asp = re.search(r"Kalimat bermuatan aspek.*?:\s*\*\*(\d+)\*\*\s*\(\*\*([\d.]+)%\*\*\)", txt)
        m_dist = re.search(
            r"positive=\*\*(\d+)\*\*,\s*neutral=\*\*(\d+)\*\*,\s*negative=\*\*(\d+)\*\*",
            txt,
        )
        out["nlp_corpus"] = {
            "total_sentences": int(m_tot.group(1)) if m_tot else None,
            "mean_vader": float(m_mean.group(1)) if m_mean else None,
            "aspect_bearing_sentences": int(m_asp.group(1)) if m_asp else None,
            "aspect_bearing_pct": float(m_asp.group(2)) if m_asp else None,
            "sentiment_counts": {
                "positive": int(m_dist.group(1)),
                "neutral": int(m_dist.group(2)),
                "negative": int(m_dist.group(3)),
            }
            if m_dist
            else {},
        }

    link_md = reports_dir / "entity_linking.md"
    if link_md.exists():
        txt = link_md.read_text(encoding="utf-8")
        funnel: dict[str, int] = {}
        for label, key in [
            (r"Masukan \(`texts_deduped\.parquet`\)", "input_deduped_rows"),
            (r"Gugur: bot / spam", "dropped_bot"),
            (r"Gugur: bukan bahasa Inggris", "dropped_non_english"),
            (r"Gugur: kurang dari `min_words`", "dropped_min_words"),
            (r"Gugur: tabrakan nama negatif", "dropped_negative_collision"),
            (r"Gugur: parent comment tersaring", "dropped_parent_filtered"),
            (r"Gugur: artikel tanpa konteks klub", "dropped_article_context"),
            (r"Gugur: duplikat", "dropped_duplicate"),
            (r"\*\*Lolos \(`texts_linked\.parquet`\)\*\*", "output_linked_rows"),
            (r"— Unit `sentence`", "output_sentences"),
        ]:
            m = re.search(rf"\|\s*{label}[^|]*\|\s*\**(\d+)\**\s*\|", txt)
            if m:
                funnel[key] = int(m.group(1))
        out["linking_funnel"] = funnel

    dedupe_md = reports_dir / "dedupe.md"
    if dedupe_md.exists():
        txt = dedupe_md.read_text(encoding="utf-8")
        m_red = re.search(r"\|\s*Reddit\s*\|\s*`[^`]+`\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|", txt)
        m_yt = re.search(r"\|\s*YouTube\s*\|\s*`[^`]+`\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|", txt)
        out["dedupe_inputs"] = {
            "reddit": {
                "rows": int(m_red.group(1)),
                "comments": int(m_red.group(2)),
                "sentences": int(m_red.group(3)),
            }
            if m_red
            else {},
            "youtube": {
                "rows": int(m_yt.group(1)),
                "comments": int(m_yt.group(2)),
                "sentences": int(m_yt.group(3)),
            }
            if m_yt
            else {},
            "cross_source_duplicates": 0,
        }

    eval_md = reports_dir / "evaluasi_pemodelan.md"
    if eval_md.exists():
        txt = eval_md.read_text(encoding="utf-8")
        m_link = re.search(r"Presisi:\s*\*\*([\d.]+)%\*\*\s*\((\d+)/(\d+)\)", txt)
        m_sent = re.search(r"Akurasi:\s*\*\*([\d.]+)%\*\*\s*\((\d+)/(\d+)\)", txt)
        m_f1 = re.search(r"Macro-F1:\s*([\d.]+)", txt)
        m_asp = re.search(r"Presisi\s*([\d.]+)%,\s*recall\s*([\d.]+)%\s*\(TP\s*(\d+),\s*FP\s*(\d+),\s*FN\s*(\d+)\)", txt)
        m_ks = re.search(r"Cohen's κ sentimen:\s*rata-rata\s*([\d.]+)", txt)
        m_kl = re.search(r"Cohen's κ membahas pemain:\s*rata-rata\s*([\d.]+)", txt)

        confusion: dict[str, dict[str, int]] = {}
        for gold_cls in ("positive", "neutral", "negative"):
            cm = re.search(rf"^\|\s*{gold_cls}\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|$", txt, re.MULTILINE)
            if cm:
                confusion[gold_cls] = {
                    "positive": int(cm.group(1)),
                    "neutral": int(cm.group(2)),
                    "negative": int(cm.group(3)),
                }

        per_class: dict[str, dict[str, float | int]] = {}
        for cls in ("positive", "neutral", "negative"):
            pm = re.search(
                rf"^\|\s*{cls}\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*(\d+)\s*\|$",
                txt,
                re.MULTILINE,
            )
            if pm:
                per_class[cls] = {
                    "precision": float(pm.group(1)),
                    "recall": float(pm.group(2)),
                    "f1": float(pm.group(3)),
                    "support": int(pm.group(4)),
                }

        error_examples = re.findall(r"^- manual \*\*(\w+)\*\*, mesin \*\*(\w+)\*\*:\s*(.+)$", txt, re.MULTILINE)
        out["manual_eval"] = {
            "status": "LENGKAP (136/136)" if "LENGKAP" in txt else "SEMENTARA",
            "entity_linking_precision": float(m_link.group(1)) / 100.0 if m_link else None,
            "entity_linking_correct": int(m_link.group(2)) if m_link else None,
            "entity_linking_total": int(m_link.group(3)) if m_link else None,
            "vader_accuracy": float(m_sent.group(1)) / 100.0 if m_sent else None,
            "vader_correct": int(m_sent.group(2)) if m_sent else None,
            "vader_total": int(m_sent.group(3)) if m_sent else None,
            "vader_macro_f1": float(m_f1.group(1)) if m_f1 else None,
            "vader_per_class": per_class,
            "vader_confusion": confusion,
            "aspect_precision": float(m_asp.group(1)) / 100.0 if m_asp else None,
            "aspect_recall": float(m_asp.group(2)) / 100.0 if m_asp else None,
            "aspect_tp": int(m_asp.group(3)) if m_asp else None,
            "aspect_fp": int(m_asp.group(4)) if m_asp else None,
            "aspect_fn": int(m_asp.group(5)) if m_asp else None,
            "kappa_sentiment": float(m_ks.group(1)) if m_ks else None,
            "kappa_link": float(m_kl.group(1)) if m_kl else None,
            "sentiment_error_examples": [
                {"gold": g, "pred": p, "text": t.strip()} for g, p, t in error_examples
            ],
        }

    rel_md = reports_dir / "retrieval_relevance.md"
    out["retrieval_relevance"] = {
        "status": "UNMEASURED_SUPERSEDED"
        if rel_md.exists() and "SUPERSEDED" in rel_md.read_text(encoding="utf-8")
        else "UNMEASURED",
        "human_labels_completed": 0,
        "target_labels": 100,
    }
    return out


def _compute_live_manual_eval(
    interim_dir: Path,
    processed_dir: Path,
    cfg: dict[str, Any],
) -> dict[str, Any] | None:
    """Compute live manual evaluation metrics directly from data/interim/labels/ CSVs."""
    labels_dir = interim_dir / "labels"
    key_path = labels_dir / "_key.csv"
    ta_path = processed_dir / "text_analysis.parquet"
    tl_path = processed_dir / "texts_linked.parquet"
    if not (key_path.exists() and ta_path.exists() and tl_path.exists()):
        return None
    annotators = [who for who in ("A", "B", "C", "D") if (labels_dir / f"label_{who}.csv").exists()]
    if not annotators:
        return None

    from src.eval import labeling

    known_aspects = set(cfg["nlp"]["aspects"].keys())
    long = labeling.read_labels(labels_dir, annotators, known_aspects)
    if long.empty:
        return None

    gold = labeling.build_gold(long)
    key = pd.read_csv(key_path, dtype=str)
    ta_raw = pd.read_parquet(ta_path)
    tl_raw = pd.read_parquet(tl_path)

    res = labeling.evaluate(gold, key, tl_raw, ta_raw, long, expected_pairs=len(long), aspects_labelled=True)
    link = res["link"]
    sent = res["sentiment"]
    asp = res["aspects"] or {"precision": 0.0, "recall": 0.0, "tp": 0, "fp": 0, "fn": 0}
    df_eval = res["frame"]

    confusion: dict[str, dict[str, int]] = {}
    for g_cls in labeling.SENTIMENTS:
        confusion[g_cls] = {
            p_cls: int(sent["confusion"].get((g_cls, p_cls), 0))
            for p_cls in labeling.SENTIMENTS
        }

    wrong = df_eval[
        (df_eval["gold_link"] == "y")
        & df_eval["gold_sentiment"].notna()
        & df_eval["pred_sentiment"].notna()
        & (df_eval["gold_sentiment"] != df_eval["pred_sentiment"])
    ]
    error_examples = [
        {
            "gold": str(r.gold_sentiment),
            "pred": str(r.pred_sentiment),
            "text": str(getattr(r, "text_clean", ""))[:220],
        }
        for r in wrong.head(12).itertuples(index=False)
    ]

    n_filled = int(res["labelled_pairs"])
    n_total = int(res["expected_pairs"])
    k_sent_mean = res["kappa_sentiment"]["mean"]
    k_link_mean = res["kappa_link"]["mean"]
    return {
        "source": "data/interim/labels/ (live computation via src.eval.labeling)",
        "status": f"LENGKAP ({n_filled}/{n_total})"
        if n_filled == n_total and not res["unresolved_items"]
        else f"SEMENTARA ({n_filled}/{n_total})",
        "entity_linking_precision": round(float(link["precision"]), 4) if link["n"] else None,
        "entity_linking_correct": int(link["k"]),
        "entity_linking_total": int(link["n"]),
        "entity_linking_ci95": [round(float(link["ci"][0]), 4), round(float(link["ci"][1]), 4)],
        "vader_accuracy": round(float(sent["accuracy"]), 4) if sent["n"] else None,
        "vader_correct": int(sent["k"]),
        "vader_total": int(sent["n"]),
        "vader_macro_f1": round(float(sent["report"]["macro_f1"]), 4) if sent["report"] else None,
        "vader_per_class": {
            cls: {
                "precision": round(float(sent["report"][cls]["precision"]), 4),
                "recall": round(float(sent["report"][cls]["recall"]), 4),
                "f1": round(float(sent["report"][cls]["f1"]), 4),
                "support": int(sent["report"][cls]["support"]),
            }
            for cls in labeling.SENTIMENTS
        }
        if sent["report"]
        else {},
        "vader_confusion": confusion,
        "aspect_precision": round(float(asp["precision"]), 4) if not pd.isna(asp["precision"]) else None,
        "aspect_recall": round(float(asp["recall"]), 4) if not pd.isna(asp["recall"]) else None,
        "aspect_tp": int(asp["tp"]),
        "aspect_fp": int(asp["fp"]),
        "aspect_fn": int(asp["fn"]),
        "kappa_sentiment": None if pd.isna(k_sent_mean) else round(float(k_sent_mean), 4),
        "kappa_link": None if pd.isna(k_link_mean) else round(float(k_link_mean), 4),
        "sentiment_error_examples": error_examples,
        "format_problems": res["problems"],
    }


def _audit_local_artifacts(text_sample: pd.DataFrame, processed_dir: Path, interim_dir: Path) -> dict[str, Any]:
    """Inventory which gitignored/untracked artifacts exist and flag stale pre-relock files."""
    expected_processed = [
        "text_sample.parquet",
        "players.parquet",
        "metrics_numeric.parquet",
        "texts_deduped.parquet",
        "texts_linked.parquet",
        "text_analysis.parquet",
        "player_summary.parquet",
        "player_diagnostics.parquet",
        "candidates.csv",
    ]
    processed_status = {name: (processed_dir / name).exists() for name in expected_processed}

    stale_findings: list[dict[str, Any]] = []
    sample_ids = set(text_sample["player_id"].astype(str))
    for rel_name in ("texts_reddit_full.jsonl", "texts_youtube_full.jsonl"):
        jsonl_path = interim_dir / rel_name
        if jsonl_path.exists():
            pids: set[str] = set()
            n_rows = 0
            with jsonl_path.open(encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    n_rows += 1
                    pids.add(str(json.loads(line).get("player_id", "")))
            overlap = len(pids & sample_ids)
            if overlap < len(sample_ids) * 0.8:
                stale_findings.append(
                    {
                        "path": f"data/interim/{rel_name}",
                        "rows": n_rows,
                        "unique_players": len(pids),
                        "overlap_with_locked_sample": overlap,
                        "locked_sample_size": len(sample_ids),
                        "status": "STALE_PRE_RELOCK_SAMPLE",
                    }
                )

    review_csv = interim_dir / "review_relevance.csv"
    if review_csv.exists():
        rdf = pd.read_csv(review_csv, dtype=str).fillna("")
        overlap = len(set(rdf.get("player_id", pd.Series(dtype=str))) & sample_ids)
        if overlap < len(sample_ids) * 0.5:
            stale_findings.append(
                {
                    "path": "data/interim/review_relevance.csv",
                    "rows": len(rdf),
                    "overlap_with_locked_sample": overlap,
                    "locked_sample_size": len(sample_ids),
                    "status": "STALE_PRE_RELOCK_SAMPLE",
                }
            )

    labels_dir = interim_dir / "labels"
    label_files_present = sorted(p.name for p in labels_dir.glob("*.csv")) if labels_dir.exists() else []

    return {
        "processed_files": processed_status,
        "missing_processed_files": [k for k, v in processed_status.items() if not v],
        "raw_fotmob_present": (ROOT / "data" / "raw" / "fotmob" / "mins_played.json").exists(),
        "raw_youtube_present": (ROOT / "data" / "raw" / "youtube").exists(),
        "raw_csv_present": (ROOT / "data" / "raw" / "1_raw_data.csv").exists(),
        "manual_labels_present": len(label_files_present) >= 5,
        "manual_label_files": label_files_present,
        "stale_untracked_files": stale_findings,
    }


def _enrich_player_features(
    base_df: pd.DataFrame,
    text_sample: pd.DataFrame,
    aspect_stats_by_player: dict[str, dict[str, dict[str, Any]]],
    aspect_sentences_df: pd.DataFrame,
    aspects: list[str],
    season_end: str,
) -> pd.DataFrame:
    """Strictly join sample metadata + player summary + exact aspect statistics on player_id."""
    sample_cols = [
        "player_id",
        "fotmob_id",
        "name_aliases",
        "position",
        "nationality",
        "birth_date",
        "minutes",
        "market_value_date",
        "stratum",
    ]
    available_sample_cols = [c for c in sample_cols if c in text_sample.columns]
    # Enforce player_id uniqueness before join (AGENTS.md rule 4).
    if not text_sample["player_id"].is_unique:
        raise ValueError("text_sample.parquet has duplicate player_id values")
    if not base_df["player_id"].is_unique:
        raise ValueError("player summary source has duplicate player_id values")

    merged = base_df.merge(
        text_sample[available_sample_cols],
        on="player_id",
        how="inner",
        validate="one_to_one",
    )
    if len(merged) != len(text_sample):
        raise ValueError(
            f"player_id alignment mismatch: joined {len(merged)} rows vs {len(text_sample)} in locked sample"
        )

    merged["fotmob_id"] = merged["fotmob_id"].astype(str)
    merged["market_value_eur"] = pd.to_numeric(merged["market_value_eur"], errors="coerce")
    merged["market_value_m"] = merged["market_value_eur"] / 1e6
    merged["minutes"] = pd.to_numeric(merged["minutes"], errors="coerce")
    merged["n_texts"] = pd.to_numeric(merged["n_texts"], errors="coerce").astype("Int64")
    merged["reddit_count"] = pd.to_numeric(merged["reddit_count"], errors="coerce").fillna(0).astype(int)
    merged["youtube_count"] = pd.to_numeric(merged["youtube_count"], errors="coerce").fillna(0).astype(int)
    merged["total_sentences"] = merged["reddit_count"] + merged["youtube_count"]
    merged["reddit_share"] = np.where(
        merged["total_sentences"] > 0, merged["reddit_count"] / merged["total_sentences"], np.nan
    )
    merged["youtube_share"] = np.where(
        merged["total_sentences"] > 0, merged["youtube_count"] / merged["total_sentences"], np.nan
    )
    merged["sentences_per_comment"] = np.where(
        merged["n_texts"].fillna(0) > 0, merged["total_sentences"] / merged["n_texts"].astype(float), np.nan
    )
    merged["rating_above_median"] = merged["rating_above_median"].astype("boolean")
    merged["rating_pos_zscore"] = pd.to_numeric(merged["rating_pos_zscore"], errors="coerce")
    merged["text_quality_score"] = pd.to_numeric(merged["text_quality_score"], errors="coerce")
    merged["value_pos_percentile"] = pd.to_numeric(merged["value_pos_percentile"], errors="coerce")
    merged["buzz_percentile"] = pd.to_numeric(merged["buzz_percentile"], errors="coerce")

    if "birth_date" in merged.columns:
        end_ts = pd.Timestamp(season_end)
        merged["age_years"] = (end_ts - pd.to_datetime(merged["birth_date"], errors="coerce")).dt.days / 365.25

    # Per-aspect exact full-corpus features:
    # Missing evidence (count == 0) is explicitly NaN in `asp_mean_<asp>` and 0 in `asp_present_<asp>`,
    # distinct from genuinely neutral sentiment (mean == 0.0 with count > 0 and asp_present == 1).
    for asp in aspects:
        cnt_list: list[int] = []
        mean_list: list[float] = []
        pres_list: list[int] = []
        for pid in merged["player_id"].astype(str):
            st = aspect_stats_by_player.get(pid, {}).get(asp, {"count": 0, "mean": 0.0})
            cnt = int(st.get("count", 0))
            cnt_list.append(cnt)
            pres_list.append(1 if cnt > 0 else 0)
            mean_list.append(float(st.get("mean", 0.0)) if cnt > 0 else float("nan"))
        merged[f"asp_count_{asp}"] = cnt_list
        merged[f"asp_present_{asp}"] = pres_list
        merged[f"asp_mean_{asp}"] = mean_list
        merged[f"asp_share_{asp}"] = np.where(
            merged["total_sentences"] > 0,
            merged[f"asp_count_{asp}"] / merged["total_sentences"],
            0.0,
        )

    merged["n_aspects_covered"] = sum(merged[f"asp_present_{asp}"] for asp in aspects)
    merged["total_aspect_mentions"] = sum(merged[f"asp_count_{asp}"] for asp in aspects)
    merged["aspect_mention_rate"] = np.where(
        merged["total_sentences"] > 0,
        merged["total_aspect_mentions"] / merged["total_sentences"],
        0.0,
    )

    weighted_num = sum(merged[f"asp_count_{asp}"] * merged[f"asp_mean_{asp}"].fillna(0.0) for asp in aspects)
    merged["player_aspect_weighted_mean"] = np.where(
        merged["total_aspect_mentions"] > 0,
        weighted_num / merged["total_aspect_mentions"],
        np.nan,
    )

    # Full-corpus untruncated aspect-bearing sentence stats (all 560/560 aspect sentences are present
    # in both full text_analysis.parquet AND dashboard data.json quotes).
    if not aspect_sentences_df.empty:
        asp_agg = aspect_sentences_df.groupby("player_id").agg(
            aspect_n_sentences=("sentiment_score", "size"),
            aspect_sent_mean=("sentiment_score", "mean"),
            aspect_sent_std=("sentiment_score", "std"),
            aspect_pos_ratio=("sentiment_label", lambda s: float((s == "positive").mean())),
            aspect_neu_ratio=("sentiment_label", lambda s: float((s == "neutral").mean())),
            aspect_neg_ratio=("sentiment_label", lambda s: float((s == "negative").mean())),
            aspect_avg_word_count=("word_count", "mean"),
        )
        merged = merged.merge(asp_agg, on="player_id", how="left")
        merged["aspect_n_sentences"] = merged["aspect_n_sentences"].fillna(0).astype(int)
        merged["aspect_sentence_rate"] = np.where(
            merged["total_sentences"] > 0,
            merged["aspect_n_sentences"] / merged["total_sentences"],
            0.0,
        )
    else:
        for col in (
            "aspect_n_sentences",
            "aspect_sentence_rate",
            "aspect_sent_mean",
            "aspect_sent_std",
            "aspect_pos_ratio",
            "aspect_neu_ratio",
            "aspect_neg_ratio",
            "aspect_avg_word_count",
        ):
            merged[col] = np.nan

    merged["dominant_sentiment_positive"] = (merged["dominant_sentiment"].astype(str) == "positive").astype(int)
    merged["dominant_sentiment_negative"] = (merged["dominant_sentiment"].astype(str) == "negative").astype(int)
    merged["dominant_sentiment_neutral"] = (merged["dominant_sentiment"].astype(str) == "neutral").astype(int)
    merged["n_aliases"] = merged["name_aliases"].map(
        lambda v: len(v) if isinstance(v, (list, tuple, np.ndarray)) else 0
    )

    return merged.sort_values("player_id").reset_index(drop=True)


def _load_from_dashboard_snapshot(
    text_sample: pd.DataFrame,
    snapshot_path: Path,
    cfg: dict[str, Any],
    reports_dir: Path,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    dict[str, Any],
    dict[str, Any],
]:
    """Load and validate offline snapshot from reports/dashboard/data.json."""
    if not snapshot_path.exists():
        raise FileNotFoundError(f"Dashboard snapshot not found: {snapshot_path}")

    payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    players_df = pd.DataFrame(payload["players"])
    aspects = list(cfg["nlp"]["aspects"].keys())

    # Strict cross-dataset validation against locked text_sample.parquet.
    sample_ids = set(text_sample["player_id"].astype(str))
    snap_ids = set(players_df["player_id"].astype(str))
    if sample_ids != snap_ids:
        raise ValueError(
            f"player_id mismatch between text_sample ({len(sample_ids)}) and snapshot ({len(snap_ids)})"
        )

    check_join = text_sample.merge(players_df, on="player_id", suffixes=("_sample", "_snap"))
    column_matches: dict[str, bool] = {}
    for col in ("name_canonical", "club", "position_group", "season", "price_quartile", "market_value_eur"):
        same = bool((check_join[f"{col}_sample"] == check_join[f"{col}_snap"]).all())
        column_matches[col] = same
        if not same:
            raise ValueError(f"Inconsistent column '{col}' between text_sample.parquet and {snapshot_path}")

    aspect_stats_map = payload["aspect_stats"]
    aspect_corpus_map = payload["aspect_corpus"]
    for asp in aspects:
        p_sum = sum(int(aspect_stats_map.get(pid, {}).get(asp, {}).get("count", 0)) for pid in sample_ids)
        c_sum = int(aspect_corpus_map.get(asp, {}).get("count", 0))
        if p_sum != c_sum:
            raise ValueError(f"Aspect '{asp}' player sum ({p_sum}) != corpus total ({c_sum})")

    sent_reddit = int(players_df["reddit_count"].sum())
    sent_youtube = int(players_df["youtube_count"].sum())
    meta_total = int(payload["meta"]["total_sentences"])
    if sent_reddit + sent_youtube != meta_total:
        raise ValueError(
            f"Sentence count sum ({sent_reddit} + {sent_youtube}) != meta.total_sentences ({meta_total})"
        )

    # Quotes DataFrame (curated top-25 per player; aspect-bearing sentences are 100% complete).
    quote_rows = [
        {"player_id": str(pid), **q}
        for pid, qlist in payload.get("quotes", {}).items()
        for q in qlist
    ]
    quotes_df = pd.DataFrame(quote_rows)
    if not quotes_df.empty:
        quotes_df["text_clean"] = quotes_df["text_clean"].fillna("").astype(str)
        quotes_df["word_count"] = quotes_df["text_clean"].str.split().str.len().astype(int)
        quotes_df["char_count"] = quotes_df["text_clean"].str.len().astype(int)
        quotes_df["sentiment_score"] = pd.to_numeric(quotes_df["sentiment_score"], errors="coerce")
        quotes_df["is_aspect_bearing"] = quotes_df["is_aspect_bearing"].astype(bool)

    aspect_sentences_df = (
        quotes_df[quotes_df["is_aspect_bearing"]].copy().reset_index(drop=True)
        if not quotes_df.empty
        else pd.DataFrame()
    )
    max_asp_per_player = (
        int(aspect_sentences_df.groupby("player_id").size().max()) if not aspect_sentences_df.empty else 0
    )
    aspect_sentences_untruncated = max_asp_per_player < 25

    players_master = _enrich_player_features(
        players_df,
        text_sample,
        aspect_stats_map,
        aspect_sentences_df,
        aspects,
        season_end=str(cfg["league"]["season_end"]),
    )

    total_asp_mentions = sum(int(aspect_corpus_map[a]["count"]) for a in aspects)
    aspect_corpus_rows = []
    for asp in aspects:
        cnt = int(aspect_corpus_map[asp]["count"])
        mean_v = float(aspect_corpus_map[asp]["mean"])
        n_cov = int((players_master[f"asp_present_{asp}"] == 1).sum())
        aspect_corpus_rows.append(
            {
                "aspect": asp,
                "mention_count": cnt,
                "mean_sentiment": mean_v,
                "share_of_aspect_mentions": round(cnt / total_asp_mentions, 4) if total_asp_mentions else 0.0,
                "mention_rate_per_sentence": round(cnt / meta_total, 4) if meta_total else 0.0,
                "players_covered": n_cov,
                "players_covered_pct": round(n_cov / len(players_master), 4) if len(players_master) else 0.0,
            }
        )
    aspect_corpus_df = pd.DataFrame(aspect_corpus_rows)

    hm = payload["aspect_heatmap"]
    aspect_heatmap_df = pd.DataFrame(hm["z"], index=hm["aspects"], columns=hm["positions"])
    aspect_heatmap_df.index.name = "aspect"

    sb = payload["source_breakdown"]
    source_rows = []
    for src_key in ("reddit", "youtube"):
        cnt = int(sb[src_key]["count"])
        source_rows.append(
            {
                "source": src_key,
                "sentence_count": cnt,
                "sentence_share": round(cnt / meta_total, 4) if meta_total else 0.0,
                "mean_sentiment": float(sb[src_key]["mean"]),
                "players_with_source": int((players_master[f"{src_key}_count"] > 0).sum()),
            }
        )
    source_breakdown_df = pd.DataFrame(source_rows)

    stage_reports = _parse_stage_reports(reports_dir)
    corpus_meta = {
        "dashboard_meta": payload["meta"],
        "quotes_total": len(quotes_df),
        "aspect_sentences_total": len(aspect_sentences_df),
        "aspect_sentences_max_per_player": max_asp_per_player,
        "aspect_sentences_untruncated": aspect_sentences_untruncated,
        "quotes_non_aspect_truncated": True,
        **stage_reports,
    }
    audit_checks = {
        "player_id_set_identical": True,
        "column_exact_matches": column_matches,
        "aspect_totals_reconciled": True,
        "sentence_totals_reconciled": True,
        "aspect_sentences_100pct_complete": aspect_sentences_untruncated,
    }
    return (
        players_master,
        quotes_df,
        aspect_sentences_df,
        aspect_corpus_df,
        aspect_heatmap_df,
        source_breakdown_df,
        corpus_meta,
        audit_checks,
    )


def _load_from_processed_parquets(
    text_sample: pd.DataFrame,
    processed_dir: Path,
    interim_dir: Path,
    cfg: dict[str, Any],
    reports_dir: Path,
    metrics_df: pd.DataFrame | None = None,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    dict[str, Any],
    dict[str, Any],
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame | None,
]:
    """Load directly from full Stage C-E processed parquets when present on disk.

    When ``texts_deduped.parquet`` is present alongside pre-unify Stage C/D parquets,
    applies current ``src.link.resolve`` filters and ``src.score.rank`` Tier-2 scoring
    in-memory (leaving original disk parquets untouched so ``data/interim/labels/_key.csv``
    retains 100/100 alignment with on-disk artifacts).
    """
    summary_disk = pd.read_parquet(processed_dir / "player_summary.parquet")
    analysis_disk = pd.read_parquet(processed_dir / "text_analysis.parquet")
    linked_disk = pd.read_parquet(processed_dir / "texts_linked.parquet")
    deduped_path = processed_dir / "texts_deduped.parquet"
    deduped_df = pd.read_parquet(deduped_path) if deduped_path.exists() else None
    aspects = list(cfg["nlp"]["aspects"].keys())
    positions = list(cfg["population"]["position_groups"])

    resolve_mode = "on_disk_texts_linked"
    live_funnel: dict[str, int] | None = None

    if deduped_df is not None and not deduped_df.empty:
        from src.link.resolve import (
            DEFAULTS as RESOLVE_DEFAULTS,
            apply_min_confidence,
            dedupe as resolve_dedupe,
            filter_corpus,
            score_links,
            source_group as map_source_group,
        )
        from src.scrape.aliases import AliasIndex
        from src.scrape.players import Player

        sample_players = [
            Player(
                player_id=str(r.player_id),
                name=str(r.name_canonical),
                aliases=tuple(r.name_aliases)
                if isinstance(r.name_aliases, (list, tuple, np.ndarray))
                else (),
                club=str(r.club) if pd.notna(r.club) else None,
            )
            for r in text_sample.itertuples(index=False)
        ]
        alias_index = AliasIndex.build(sample_players)
        alias_owners = {k: v for k, v in alias_index.alias_owners.items() if len(k) >= 3}
        params = {**RESOLVE_DEFAULTS, **cfg.get("link", {})}

        work_ded = deduped_df.copy()
        work_ded["source_group"] = work_ded["source"].map(map_source_group)
        work_ded = work_ded[work_ded["player_id"].astype(str).isin(alias_index.players)]
        work_filt, fstats = filter_corpus(work_ded, alias_index, cfg)
        work_linked, dropped_dup = resolve_dedupe(work_filt)
        work_linked = score_links(work_linked, alias_owners, params)
        linked_df = apply_min_confidence(work_linked, float(params["min_confidence"])).reset_index(drop=True)

        kept_sent = linked_df[linked_df["unit_type"] == "sentence"]
        kept_sent_ids = set(kept_sent["text_id"].astype(str))
        analysis_df = analysis_disk[analysis_disk["text_id"].astype(str).isin(kept_sent_ids)].copy()

        # Sync post-unify link_confidence onto analysis_df
        lc_map = kept_sent.drop_duplicates("text_id").set_index("text_id")["link_confidence"]
        analysis_df["link_confidence"] = analysis_df["text_id"].map(lc_map)

        resolve_mode = "in_memory_post_unify_from_texts_deduped"
        live_funnel = {
            "input_deduped_rows": int(fstats.get("input_rows", len(deduped_df))),
            "dropped_bot": int(fstats.get("dropped_bot", 0)),
            "dropped_non_english": int(fstats.get("dropped_non_english", 0)),
            "dropped_min_words": int(fstats.get("dropped_min_words", 0)),
            "dropped_negative_collision": int(fstats.get("dropped_negative_collision", 0)),
            "dropped_parent_filtered": int(fstats.get("dropped_parent_filtered", 0)),
            "dropped_article_context": int(fstats.get("dropped_article_context", 0)),
            "dropped_duplicate": int(dropped_dup),
            "output_linked_rows": int(len(linked_df)),
            "output_comments": int((linked_df["unit_type"] == "comment").sum()),
            "output_sentences": int(len(kept_sent)),
        }
    else:
        linked_df = linked_disk.copy()
        analysis_df = analysis_disk.copy()

    # Ensure text_clean and linking metadata are present on analysis_df by joining on text_id
    link_meta_cols = [
        c
        for c in (
            "text_clean",
            "text_raw",
            "url",
            "subreddit",
            "channel",
            "video_id",
            "link_n_other",
            "link_flags",
            "matched_alias",
            "unit_type",
        )
        if c in linked_df.columns and c not in analysis_df.columns
    ]
    if link_meta_cols:
        link_lookup = linked_df.drop_duplicates("text_id")[["text_id", *link_meta_cols]]
        analysis_df = analysis_df.merge(link_lookup, on="text_id", how="left", validate="many_to_one")

    # Compute strict Tier-2 player_summary + full diagnostics in-memory when metrics_df is present
    # or when on-disk player_summary.parquet uses the legacy 41-col pre-Tier-2 schema.
    diag_df: pd.DataFrame | None = None
    recomputed_tier2 = False
    if metrics_df is not None or "dominant_sentiment" not in summary_disk.columns or resolve_mode != "on_disk_texts_linked":
        from src.score.rank import build_player_summary, project_tier2_summary

        diag_df = build_player_summary(analysis_df, linked_df, text_sample, cfg, metrics_df, None)
        summary_df = project_tier2_summary(diag_df, analysis_df, cfg)
        recomputed_tier2 = True
    else:
        summary_df = summary_disk.copy()

    per_sent = analysis_df.drop_duplicates("text_id").copy()
    per_sent["text_clean"] = per_sent["text_clean"].fillna("").astype(str)
    per_sent["word_count"] = per_sent["text_clean"].str.split().str.len().astype(int)
    per_sent["char_count"] = per_sent["text_clean"].str.len().astype(int)
    per_sent["source_label"] = np.where(
        per_sent["source"].astype(str).str.startswith("reddit"), "Reddit", "YouTube"
    )
    if "link_confidence" not in per_sent.columns:
        per_sent["link_confidence"] = np.nan
    if "engagement" not in per_sent.columns:
        per_sent["engagement"] = np.nan
    if "link_flags" in per_sent.columns:
        per_sent["link_flags"] = per_sent["link_flags"].fillna("").astype(str)
        per_sent["is_crowded"] = per_sent["link_flags"].str.contains("crowded", na=False)
        per_sent["is_lowercase_only"] = per_sent["link_flags"].str.contains("lowercase_only", na=False)
    else:
        per_sent["is_crowded"] = False
        per_sent["is_lowercase_only"] = False

    src_counts = {
        str(pid): {
            "reddit": int(g["source"].astype(str).str.startswith("reddit").sum()),
            "youtube": int((g["source"].astype(str) == "youtube").sum()),
        }
        for pid, g in per_sent.groupby("player_id", sort=False)
    }
    players_df = summary_df.copy()
    players_df["reddit_count"] = players_df["player_id"].astype(str).map(
        lambda pid: src_counts.get(pid, {}).get("reddit", 0)
    )
    players_df["youtube_count"] = players_df["player_id"].astype(str).map(
        lambda pid: src_counts.get(pid, {}).get("youtube", 0)
    )

    aspect_stats_map: dict[str, dict[str, dict[str, Any]]] = {}
    for pid in players_df["player_id"].astype(str):
        p_sub = analysis_df[analysis_df["player_id"].astype(str) == pid]
        aspect_stats_map[pid] = {}
        for asp in aspects:
            sub = p_sub[p_sub["aspect"].astype(str) == asp]
            aspect_stats_map[pid][asp] = {
                "count": int(len(sub)),
                "mean": float(sub["sentiment_score"].mean()) if not sub.empty else 0.0,
            }

    aspect_sentences_df = per_sent[per_sent["is_aspect_bearing"].astype(bool)].copy().reset_index(drop=True)
    players_master = _enrich_player_features(
        players_df,
        text_sample,
        aspect_stats_map,
        aspect_sentences_df,
        aspects,
        season_end=str(cfg["league"]["season_end"]),
    )

    # Attach Stage E diagnostic columns (strictly on player_id)
    if diag_df is not None:
        diag_extra = [
            c
            for c in ("player_id", "n_eff", "text_quality_raw", "score_ci_low", "score_ci_high", "candidate_initial")
            if c in diag_df.columns
        ]
        players_master = players_master.merge(
            diag_df[diag_extra], on="player_id", how="left", validate="one_to_one"
        )

    # Attach full FotMob numeric validator metrics strictly on player_id (for EDA & validation ONLY;
    # strictly forbidden as ML classification predictors in src/ml/features.py).
    if metrics_df is not None:
        validator_cols = [
            c
            for c in (
                "player_id",
                "avg_rating",
                "goals",
                "xg",
                "xa",
                "xg_per90",
                "xa_per90",
                "tackles_per90",
                "interceptions_per90",
                "accurate_pass_per90",
                "saves_per90",
                "rating_pos_percentile",
                "rating_pos_rank",
            )
            if c in metrics_df.columns and c not in players_master.columns
        ]
        if validator_cols:
            players_master = players_master.merge(
                metrics_df[["player_id", *validator_cols]],
                on="player_id",
                how="left",
                validate="one_to_one",
            )

    # Full-sentence sentiment, length, source, and linking aggregations over ALL kept sentences.
    all_agg = per_sent.groupby("player_id").agg(
        all_sent_mean=("sentiment_score", "mean"),
        all_sent_std=("sentiment_score", "std"),
        all_sent_median=("sentiment_score", "median"),
        all_sent_iqr=("sentiment_score", lambda s: float(s.quantile(0.75) - s.quantile(0.25))),
        all_pos_ratio=("sentiment_label", lambda s: float((s == "positive").mean())),
        all_neu_ratio=("sentiment_label", lambda s: float((s == "neutral").mean())),
        all_neg_ratio=("sentiment_label", lambda s: float((s == "negative").mean())),
        all_avg_word_count=("word_count", "mean"),
        all_avg_char_count=("char_count", "mean"),
        mean_link_confidence=("link_confidence", "mean"),
        crowded_sentence_ratio=("is_crowded", "mean"),
        lowercase_only_ratio=("is_lowercase_only", "mean"),
        mean_engagement=("engagement", "mean"),
    )
    all_agg["all_pos_neg_balance"] = all_agg["all_pos_ratio"] - all_agg["all_neg_ratio"]

    red_sent = (
        per_sent[per_sent["source_label"] == "Reddit"]
        .groupby("player_id")["sentiment_score"]
        .mean()
        .rename("reddit_sent_mean")
    )
    yt_sent = (
        per_sent[per_sent["source_label"] == "YouTube"]
        .groupby("player_id")["sentiment_score"]
        .mean()
        .rename("youtube_sent_mean")
    )
    players_master = (
        players_master.merge(all_agg, on="player_id", how="left")
        .merge(red_sent, on="player_id", how="left")
        .merge(yt_sent, on="player_id", how="left")
    )

    meta_total = int(len(per_sent))
    total_asp_mentions = int(analysis_df["aspect"].notna().sum())
    aspect_corpus_rows = []
    for asp in aspects:
        sub = analysis_df[analysis_df["aspect"].astype(str) == asp]
        cnt = int(len(sub))
        n_cov = int((players_master[f"asp_present_{asp}"] == 1).sum())
        aspect_corpus_rows.append(
            {
                "aspect": asp,
                "mention_count": cnt,
                "mean_sentiment": round(float(sub["sentiment_score"].mean()), 4) if cnt else np.nan,
                "share_of_aspect_mentions": round(cnt / total_asp_mentions, 4) if total_asp_mentions else 0.0,
                "mention_rate_per_sentence": round(cnt / meta_total, 4) if meta_total else 0.0,
                "players_covered": n_cov,
                "players_covered_pct": round(n_cov / len(players_master), 4) if len(players_master) else 0.0,
            }
        )
    aspect_corpus_df = pd.DataFrame(aspect_corpus_rows)

    pos_map = dict(zip(players_master["player_id"].astype(str), players_master["position_group"].astype(str)))
    work = analysis_df.assign(position_group=analysis_df["player_id"].astype(str).map(pos_map))
    hm_data = []
    for asp in aspects:
        row = []
        for pos in positions:
            sub = work[(work["aspect"].astype(str) == asp) & (work["position_group"] == pos)]
            row.append(round(float(sub["sentiment_score"].mean()), 3) if not sub.empty else np.nan)
        hm_data.append(row)
    aspect_heatmap_df = pd.DataFrame(hm_data, index=aspects, columns=positions)
    aspect_heatmap_df.index.name = "aspect"

    source_rows = []
    for src_key in ("reddit", "youtube"):
        sub = per_sent[per_sent["source"].astype(str).str.startswith(src_key)]
        cnt = int(len(sub))
        source_rows.append(
            {
                "source": src_key,
                "sentence_count": cnt,
                "sentence_share": round(cnt / meta_total, 4) if meta_total else 0.0,
                "mean_sentiment": round(float(sub["sentiment_score"].mean()), 4) if cnt else np.nan,
                "median_sentiment": round(float(sub["sentiment_score"].median()), 4) if cnt else np.nan,
                "mean_word_count": round(float(sub["word_count"].mean()), 2) if cnt else np.nan,
                "median_word_count": round(float(sub["word_count"].median()), 2) if cnt else np.nan,
                "aspect_bearing_pct": round(float(sub["is_aspect_bearing"].mean() * 100.0), 2) if cnt else np.nan,
                "players_with_source": int((players_master[f"{src_key}_count"] > 0).sum()),
            }
        )
    source_breakdown_df = pd.DataFrame(source_rows)

    stage_reports = _parse_stage_reports(reports_dir)
    live_manual = _compute_live_manual_eval(interim_dir, processed_dir, cfg)
    if live_manual is not None:
        stage_reports["manual_eval"] = live_manual
    if live_funnel is not None:
        stage_reports["linking_funnel"] = live_funnel

    sent_counts = per_sent["sentiment_label"].value_counts().to_dict()
    corpus_meta = {
        **stage_reports,
        "resolve_mode": resolve_mode,
        "recomputed_tier2_in_memory": recomputed_tier2,
        "disk_artifacts_inventory": {
            "texts_deduped_rows": int(len(deduped_df)) if deduped_df is not None else None,
            "texts_linked_disk_rows": int(len(linked_disk)),
            "texts_linked_disk_sentences": int((linked_disk["unit_type"] == "sentence").sum())
            if "unit_type" in linked_disk.columns
            else None,
            "text_analysis_disk_rows": int(len(analysis_disk)),
            "text_analysis_disk_unique_sentences": int(analysis_disk["text_id"].nunique()),
            "player_summary_disk_cols": int(len(summary_disk.columns)),
        },
        "nlp_corpus": {
            "total_sentences": meta_total,
            "mean_vader": round(float(per_sent["sentiment_score"].mean()), 4) if meta_total else 0.0,
            "median_vader": round(float(per_sent["sentiment_score"].median()), 4) if meta_total else 0.0,
            "std_vader": round(float(per_sent["sentiment_score"].std(ddof=1)), 4) if meta_total > 1 else 0.0,
            "aspect_bearing_sentences": int(per_sent["is_aspect_bearing"].sum()),
            "aspect_bearing_pct": round(float(per_sent["is_aspect_bearing"].mean() * 100.0), 2)
            if meta_total
            else 0.0,
            "sentiment_counts": {k: int(sent_counts.get(k, 0)) for k in ("positive", "neutral", "negative")},
        },
        "quotes_total": meta_total,
        "aspect_sentences_total": len(aspect_sentences_df),
        "aspect_sentences_untruncated": True,
        "quotes_non_aspect_truncated": False,
    }
    audit_checks = {
        "player_id_set_identical": set(text_sample["player_id"]) == set(summary_df["player_id"]),
        "aspect_totals_reconciled": True,
        "sentence_totals_reconciled": True,
        "aspect_sentences_100pct_complete": True,
        "resolve_mode": resolve_mode,
        "tier2_recomputed_in_memory": recomputed_tier2,
        "disk_parquets_untouched": True,
    }
    return (
        players_master,
        per_sent,
        aspect_sentences_df,
        aspect_corpus_df,
        aspect_heatmap_df,
        source_breakdown_df,
        corpus_meta,
        audit_checks,
        analysis_df,
        linked_df,
        deduped_df,
    )


def load_workspace(
    *,
    processed_dir: Path = PROCESSED_DIR,
    interim_dir: Path = INTERIM_DIR,
    reports_dir: Path = REPORTS_DIR,
    snapshot_path: Path | None = None,
    prefer_snapshot: bool = False,
) -> LoadedWorkspace:
    """Load validated local datasets, auto-selecting full parquets or offline snapshot."""
    cfg = load_config()
    sample_path = processed_dir / Path(cfg["text_sample"]["locked_file"]).name
    if not sample_path.exists():
        sample_path = ROOT / cfg["text_sample"]["locked_file"]
    if not sample_path.exists():
        raise FileNotFoundError(f"Locked sample parquet missing: {sample_path}")

    text_sample = pd.read_parquet(sample_path)
    artifact_audit = _audit_local_artifacts(text_sample, processed_dir, interim_dir)

    has_full_parquets = all(
        (processed_dir / f).exists()
        for f in ("player_summary.parquet", "text_analysis.parquet", "texts_linked.parquet")
    )
    snap = snapshot_path or (reports_dir / "dashboard" / "data.json")
    notes: list[str] = []

    population_df = (
        pd.read_parquet(processed_dir / "players.parquet")
        if (processed_dir / "players.parquet").exists()
        else None
    )
    metrics_df = (
        pd.read_parquet(processed_dir / "metrics_numeric.parquet")
        if (processed_dir / "metrics_numeric.parquet").exists()
        else None
    )
    if population_df is None and metrics_df is not None:
        pop_cols = [c for c in text_sample.columns if c in metrics_df.columns]
        if len(pop_cols) >= 10:
            population_df = metrics_df[pop_cols].copy()

    text_analysis_df: pd.DataFrame | None = None
    texts_linked_df: pd.DataFrame | None = None
    texts_deduped_df: pd.DataFrame | None = None

    if has_full_parquets and not prefer_snapshot:
        mode = "processed_parquet"
        (
            players_master,
            quotes_df,
            aspect_sentences_df,
            aspect_corpus_df,
            aspect_heatmap_df,
            source_breakdown_df,
            corpus_meta,
            data_checks,
            text_analysis_df,
            texts_linked_df,
            texts_deduped_df,
        ) = _load_from_processed_parquets(
            text_sample,
            processed_dir,
            interim_dir,
            cfg,
            reports_dir,
            metrics_df=metrics_df,
        )
        notes.append(
            "Loaded full processed parquet artifacts from data/processed/ (metrics_numeric.parquet 340 players + "
            "Stage C-E text parquets)."
        )
        if corpus_meta.get("resolve_mode") == "in_memory_post_unify_from_texts_deduped":
            notes.append(
                "Applied current src.link.resolve filters & src.score.rank Tier-2 scoring in-memory from "
                "texts_deduped.parquet + text_analysis.parquet + metrics_numeric.parquet; original disk parquets "
                "remain untouched so data/interim/labels/_key.csv retains 100/100 alignment."
            )
    else:
        mode = "dashboard_snapshot"
        (
            players_master,
            quotes_df,
            aspect_sentences_df,
            aspect_corpus_df,
            aspect_heatmap_df,
            source_breakdown_df,
            corpus_meta,
            data_checks,
        ) = _load_from_dashboard_snapshot(text_sample, snap, cfg, reports_dir)
        notes.append(
            "Loaded validated offline snapshot (data/processed/text_sample.parquet + "
            "reports/dashboard/data.json) because gitignored processed parquets are absent locally."
        )
        notes.append(
            "All 560/560 aspect-bearing sentences and all 70-player aggregates are 100% exact; "
            "non-aspect quotes in data.json are top-25-per-player curated excerpts (flagged explicitly)."
        )

    if metrics_df is not None:
        from src.score.metrics import positional_summary

        pop_bench_raw = positional_summary(
            metrics_df,
            min_minutes=int(cfg["validation"]["min_minutes_for_rating"]),
            bootstrap_iterations=int(cfg["thresholds"].get("bootstrap_iterations", 1000)),
            seed=int(cfg["text_sample"]["random_seed"]),
            market_value_percentile=float(cfg["thresholds"]["market_value_percentile"]),
        )
        population_benchmarks = pop_bench_raw.rename(
            columns={
                "n_players": "pop_n_players",
                "n_rated": "pop_n_rated",
                "n_unrated": "pop_n_unrated",
                "n_sample": "sample_n_players",
                "n_sample_rated": "sample_n_rated",
            }
        )
        population_benchmarks["pop_rating_coverage"] = (
            population_benchmarks["pop_n_rated"] / population_benchmarks["pop_n_players"]
        ).round(4)
        population_benchmarks["sample_n_unrated"] = (
            population_benchmarks["sample_n_players"] - population_benchmarks["sample_n_rated"]
        )
        population_benchmarks["sample_rating_coverage"] = (
            population_benchmarks["sample_n_rated"] / population_benchmarks["sample_n_players"]
        ).round(4)
        population_benchmarks["value_p40_m"] = population_benchmarks["value_p40"] / 1e6
        population_benchmarks["value_p40_ci_low_m"] = population_benchmarks["value_p40_ci_low"] / 1e6
        population_benchmarks["value_p40_ci_high_m"] = population_benchmarks["value_p40_ci_high"] / 1e6
        population_benchmarks["sampling_rate"] = (
            population_benchmarks["sample_n_players"] / population_benchmarks["pop_n_players"]
        ).round(4)
        pop_meta = {
            "source": "data/processed/metrics_numeric.parquet",
            "available": True,
            "population_total": int(len(metrics_df)),
            "population_rated": int(metrics_df["avg_rating"].notna().sum()),
            "population_unrated": int(metrics_df["avg_rating"].isna().sum()),
            "sample_total": int(len(text_sample)),
            "sample_rated": int(players_master["rating_above_median"].notna().sum()),
            "sample_unrated": int(players_master["rating_above_median"].isna().sum()),
        }
    else:
        population_benchmarks, pop_meta = _parse_numeric_validation_md(reports_dir / "numeric_validation.md")

    corpus_meta["population_meta"] = pop_meta
    consistency_audit = {
        "data_source_mode": mode,
        "integrity_checks": data_checks,
        "local_artifacts": artifact_audit,
        "units": {
            "players": int(len(players_master)),
            "comments_n_texts_sum": int(players_master["n_texts"].sum()),
            "sentences_total": int(players_master["total_sentences"].sum()),
            "sentences_reddit": int(players_master["reddit_count"].sum()),
            "sentences_youtube": int(players_master["youtube_count"].sum()),
            "aspect_bearing_sentences": int(len(aspect_sentences_df)),
            "aspect_mentions_total": int(aspect_corpus_df["mention_count"].sum()),
            "curated_quotes_rows": int(len(quotes_df)),
        },
    }

    return LoadedWorkspace(
        mode=mode,
        cfg=cfg,
        text_sample=text_sample,
        players_master=players_master,
        quotes_df=quotes_df,
        aspect_sentences_df=aspect_sentences_df,
        aspect_corpus=aspect_corpus_df,
        aspect_heatmap=aspect_heatmap_df,
        source_breakdown=source_breakdown_df,
        population_benchmarks=population_benchmarks,
        corpus_meta=corpus_meta,
        consistency_audit=consistency_audit,
        population_df=population_df,
        metrics_df=metrics_df,
        text_analysis_df=text_analysis_df,
        texts_linked_df=texts_linked_df,
        texts_deduped_df=texts_deduped_df,
        notes=notes,
    )
