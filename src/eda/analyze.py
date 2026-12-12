"""Comprehensive CRISP-DM Data Understanding & Exploratory Data Analysis (EDA).

Computes reproducible statistical tables and structured JSON summaries covering:
  A. Dataset Profiling (schema, missingness, duplicates, cardinality, outliers, target balance)
  B. Player & Market Value Analysis (club/position, market value vs rating, representativeness)
  C. Text & NLP Analysis (volume, lengths, sentiment, 8 aspects, Reddit vs YouTube, VADER limits)
  D. Multivariate Analysis (correlations, aspect-performance links, contrast/discrepancy players)

All numeric claims trace strictly to loaded local datasets. Never invents data
or writes academic prose reports (outputs are structured CSV and JSON tables).
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.eda.loader import LoadedWorkspace

log = logging.getLogger("eda.analyze")


def _round_stat(value: Any, digits: int = 4) -> float:
    """Safely convert scalar or pandas nullable NA to rounded float / np.nan."""
    if pd.isna(value):
        return float("nan")
    return round(float(value), digits)

VARIABLE_INTERPRETATIONS: dict[str, tuple[str, str, str]] = {
    "player_id": ("identifier", "player", "Internal FotMob join key (`fotmob_<id>`); sole allowed join key"),
    "fotmob_id": ("identifier", "player", "FotMob numeric ID stored as string identifier"),
    "name_canonical": ("identifier", "player", "Canonical player name from FotMob"),
    "club": ("categorical", "player", "Premier League 2025/26 club from season stats teamId"),
    "position": ("categorical", "player", "Granular positional role from FotMob season stats"),
    "position_group": ("categorical", "player", "Positional tier (GK, DEF, MID, FWD)"),
    "season": ("categorical", "player", "Target league season (2025/26)"),
    "nationality": ("categorical", "player", "Player nationality from FotMob profile"),
    "birth_date": ("temporal", "player", "Player date of birth (YYYY-MM-DD)"),
    "age_years": ("numeric_context", "player", "Player age in years at season_end (2026-05-31)"),
    "minutes": ("numeric_validator", "player", "Total Premier League 2025/26 minutes played (>= 900)"),
    "market_value_eur": ("numeric_price", "player", "FotMob in-season market valuation in EUR"),
    "market_value_m": ("numeric_price", "player", "FotMob in-season market valuation in EUR millions"),
    "price_quartile": ("categorical", "player", "Within-position market value quartile (Q1 cheapest .. Q4 costliest)"),
    "value_pos_percentile": ("numeric_price", "player", "Within-position market value percentile over 340-player population"),
    "stratum": ("categorical", "player", "Sampling stratum (`position_group` x `price_quartile`)"),
    "evidence_level": ("categorical", "player", "Evidence tier from comment count: cukup (>=30), terbatas (10-29), tidak cukup (<10)"),
    "n_texts": ("numeric_text_volume", "comment", "Valid linked comments per player (unit = comment, NOT sentence)"),
    "reddit_count": ("numeric_text_volume", "sentence", "Valid linked sentences from Reddit (Arctic Shift)"),
    "youtube_count": ("numeric_text_volume", "sentence", "Valid linked sentences from YouTube (5 whitelist channels)"),
    "total_sentences": ("numeric_text_volume", "sentence", "Total valid sentences per player (`reddit_count + youtube_count`)"),
    "reddit_share": ("numeric_text_volume", "sentence", "Share of player sentences originating from Reddit"),
    "youtube_share": ("numeric_text_volume", "sentence", "Share of player sentences originating from YouTube"),
    "sentences_per_comment": ("numeric_text_volume", "comment/sentence", "Ratio of valid linked sentences to valid comments"),
    "dominant_sentiment": ("categorical_text", "player", "Majority VADER sentence sentiment class (positive/neutral/negative)"),
    "text_quality_score": ("numeric_text_score", "player", "Stage E shrunk weighted VADER score (-1..1); NaN if bukti tidak cukup"),
    "buzz_percentile": ("numeric_text_volume", "player", "Within-position buzz rank; intentionally NaN when >=50% sit at scrape quota"),
    "top_aspects": ("text", "player", "Top position-relevant aspects with >=3 sentences"),
    "n_aspects_covered": ("numeric_text_aspect", "player", "Count of distinct football aspects mentioned (0..8)"),
    "total_aspect_mentions": ("numeric_text_aspect", "sentence_aspect", "Total aspect keyword hits across player sentences"),
    "aspect_mention_rate": ("numeric_text_aspect", "sentence_aspect", "Average aspect hits per valid sentence"),
    "player_aspect_weighted_mean": ("numeric_text_aspect", "player", "Player-only weighted mean VADER score across aspect mentions (no cross-player prior)"),
    "aspect_sent_mean": ("numeric_text_aspect", "sentence", "Mean VADER score over all aspect-bearing sentences (untruncated)"),
    "aspect_pos_ratio": ("numeric_text_aspect", "sentence", "Share of positive aspect-bearing sentences"),
    "aspect_neu_ratio": ("numeric_text_aspect", "sentence", "Share of neutral aspect-bearing sentences"),
    "aspect_neg_ratio": ("numeric_text_aspect", "sentence", "Share of negative aspect-bearing sentences"),
    "aspect_avg_word_count": ("numeric_text_length", "sentence", "Mean word count of player aspect-bearing sentences"),
    "rating_pos_zscore": ("numeric_validator", "player", "FotMob season rating z-score within position group (340-player population)"),
    "rating_above_median": ("target_validator", "player", "Nullable boolean: FotMob rating strictly above positional median (<NA> if unrated)"),
    "undervalued_flag": ("rule_flag", "player", "Existing Stage E rule: cukup & TQS>=p75 & price<=p40 & rating_above_median"),
    "hidden_gem_flag": ("rule_flag", "player", "Existing Stage E rule: undervalued & buzz<=p40 (False when buzz censored)"),
    "overhyped_flag": ("rule_flag", "player", "Secondary avoid list: buzz>=p75 & rating below median (False when buzz censored)"),
    "avg_rating": ("numeric_validator", "player", "FotMob season average match rating (raw scale; validator only, forbidden in ML)"),
    "goals": ("numeric_validator", "player", "Premier League 2025/26 goals scored (validator only)"),
    "xg": ("numeric_validator", "player", "Expected goals xG (validator only)"),
    "xa": ("numeric_validator", "player", "Expected assists xA (validator only)"),
    "xg_per90": ("numeric_validator", "player", "Expected goals per 90 minutes (validator only)"),
    "xa_per90": ("numeric_validator", "player", "Expected assists per 90 minutes (validator only)"),
    "tackles_per90": ("numeric_validator", "player", "Tackles won per 90 minutes (validator only)"),
    "interceptions_per90": ("numeric_validator", "player", "Interceptions per 90 minutes (validator only)"),
    "accurate_pass_per90": ("numeric_validator", "player", "Accurate passes per 90 minutes (validator only)"),
    "saves_per90": ("numeric_validator", "player", "Goalkeeper saves per 90 minutes (validator only)"),
    "rating_pos_percentile": ("numeric_validator", "player", "Within-position FotMob rating percentile (validator only)"),
    "rating_pos_rank": ("numeric_validator", "player", "Within-position FotMob rating rank (validator only)"),
    "n_eff": ("numeric_text_score", "player", "Effective weighted sentence count in Stage E scoring"),
    "text_quality_raw": ("numeric_text_score", "player", "Unshrunk weighted VADER score prior to positional shrinkage"),
    "score_ci_low": ("numeric_text_score", "player", "Bootstrap 95% CI lower bound for text_quality_score"),
    "score_ci_high": ("numeric_text_score", "player", "Bootstrap 95% CI upper bound for text_quality_score"),
    "candidate_initial": ("rule_flag", "player", "Stage E text+price shortlist flag before rating validation"),
    "all_sent_mean": ("numeric_text_sentiment", "sentence", "Mean VADER compound across ALL valid linked sentences for player"),
    "all_sent_std": ("numeric_text_sentiment", "sentence", "Std dev of VADER compound across ALL valid linked sentences"),
    "all_sent_median": ("numeric_text_sentiment", "sentence", "Median VADER compound across ALL valid linked sentences"),
    "all_sent_iqr": ("numeric_text_sentiment", "sentence", "IQR of VADER compound across ALL valid linked sentences"),
    "all_pos_ratio": ("numeric_text_sentiment", "sentence", "Share of positive VADER sentences across ALL valid sentences"),
    "all_neu_ratio": ("numeric_text_sentiment", "sentence", "Share of neutral VADER sentences across ALL valid sentences"),
    "all_neg_ratio": ("numeric_text_sentiment", "sentence", "Share of negative VADER sentences across ALL valid sentences"),
    "all_pos_neg_balance": ("numeric_text_sentiment", "sentence", "Net sentiment balance (all_pos_ratio - all_neg_ratio)"),
    "all_avg_word_count": ("numeric_text_length", "sentence", "Mean word count across ALL valid linked sentences"),
    "all_avg_char_count": ("numeric_text_length", "sentence", "Mean character count across ALL valid linked sentences"),
    "reddit_sent_mean": ("numeric_text_sentiment", "sentence", "Mean VADER compound over player's Reddit sentences (NaN if 0)"),
    "youtube_sent_mean": ("numeric_text_sentiment", "sentence", "Mean VADER compound over player's YouTube sentences (NaN if 0)"),
    "mean_link_confidence": ("numeric_text_linking", "sentence", "Mean Stage C entity-linking confidence across player sentences"),
    "crowded_sentence_ratio": ("numeric_text_linking", "sentence", "Share of player sentences flagged as crowded (>=2 other entities)"),
    "lowercase_only_ratio": ("numeric_text_linking", "sentence", "Share of player sentences matched only in lowercase"),
    "mean_engagement": ("numeric_text_volume", "sentence", "Mean upvote/like score across player sentences (EDA only)"),
}


def profile_schema(df: pd.DataFrame) -> pd.DataFrame:
    """Profile columns: dtypes, missingness, cardinality, unit of analysis, and interpretation."""
    rows: list[dict[str, Any]] = []
    n = len(df)
    for col in df.columns:
        ser = df[col]
        if col == "name_aliases" or col == "matched_aspects":
            non_null = int(ser.notna().sum())
            n_unique = int(ser.astype(str).nunique(dropna=True))
            sample_vals = ", ".join(ser.dropna().astype(str).head(2).tolist())
        else:
            non_null = int(ser.notna().sum())
            n_unique = int(ser.nunique(dropna=True))
            sample_vals = ", ".join(ser.dropna().astype(str).unique()[:3].tolist())

        if col in VARIABLE_INTERPRETATIONS:
            role, unit, interp = VARIABLE_INTERPRETATIONS[col]
        elif col.startswith("asp_count_"):
            asp = col.removeprefix("asp_count_")
            role, unit, interp = "numeric_text_aspect", "sentence_aspect", f"Sentence mention count for aspect `{asp}`"
        elif col.startswith("asp_present_"):
            asp = col.removeprefix("asp_present_")
            role, unit, interp = "binary_text_aspect", "player", f"Presence indicator (1=observed, 0=no evidence) for aspect `{asp}`"
        elif col.startswith("asp_mean_"):
            asp = col.removeprefix("asp_mean_")
            role, unit, interp = "numeric_text_aspect", "player", f"Mean VADER sentiment for aspect `{asp}` (NaN when count==0)"
        elif col.startswith("asp_share_"):
            asp = col.removeprefix("asp_share_")
            role, unit, interp = "numeric_text_aspect", "sentence_aspect", f"Share of player sentences mentioning aspect `{asp}`"
        else:
            role, unit, interp = "derived", "player", f"Derived column `{col}`"

        missing = n - non_null
        rows.append(
            {
                "column": col,
                "dtype": str(ser.dtype),
                "role": role,
                "unit": unit,
                "non_null": non_null,
                "missing_count": missing,
                "missing_pct": round(missing / n * 100.0, 2) if n else 0.0,
                "n_unique": n_unique,
                "interpretation": interp,
                "sample_values": sample_vals[:120],
            }
        )
    return pd.DataFrame(rows)


def numeric_descriptive_stats(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Compute numeric descriptive statistics including IQR, skewness, and kurtosis."""
    rows: list[dict[str, Any]] = []
    for col in columns:
        if col not in df.columns:
            continue
        ser = pd.to_numeric(df[col], errors="coerce")
        valid = ser.dropna()
        n_valid = len(valid)
        n_missing = int(ser.isna().sum())
        if n_valid == 0:
            rows.append(
                {
                    "variable": col,
                    "n_valid": 0,
                    "n_missing": n_missing,
                    "mean": np.nan,
                    "std": np.nan,
                    "min": np.nan,
                    "q25": np.nan,
                    "median": np.nan,
                    "q75": np.nan,
                    "max": np.nan,
                    "iqr": np.nan,
                    "skewness": np.nan,
                    "kurtosis": np.nan,
                }
            )
            continue
        q25 = float(valid.quantile(0.25))
        q75 = float(valid.quantile(0.75))
        rows.append(
            {
                "variable": col,
                "n_valid": n_valid,
                "n_missing": n_missing,
                "mean": round(float(valid.mean()), 4),
                "std": round(float(valid.std(ddof=1)), 4) if n_valid > 1 else 0.0,
                "min": round(float(valid.min()), 4),
                "q25": round(q25, 4),
                "median": round(float(valid.median()), 4),
                "q75": round(q75, 4),
                "max": round(float(valid.max()), 4),
                "iqr": round(q75 - q25, 4),
                "skewness": round(float(valid.skew()), 4) if n_valid > 2 else np.nan,
                "kurtosis": round(float(valid.kurt()), 4) if n_valid > 3 else np.nan,
            }
        )
    return pd.DataFrame(rows)


def categorical_descriptive_stats(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Frequency and proportion breakdown for categorical and flag variables."""
    rows: list[dict[str, Any]] = []
    n = len(df)
    for col in columns:
        if col not in df.columns:
            continue
        counts = df[col].map(lambda v: "<NA>" if pd.isna(v) else str(v)).value_counts(dropna=False)
        for val, cnt in counts.items():
            rows.append(
                {
                    "variable": col,
                    "category": str(val),
                    "count": int(cnt),
                    "pct": round(int(cnt) / n * 100.0, 2) if n else 0.0,
                }
            )
    return pd.DataFrame(rows)


def detect_outliers(
    df: pd.DataFrame,
    columns: list[str],
    *,
    iqr_factor: float = 1.5,
    z_threshold: float = 2.5,
) -> pd.DataFrame:
    """Detect IQR and Z-score outliers with explicit player names for auditability."""
    rows: list[dict[str, Any]] = []
    for col in columns:
        if col not in df.columns:
            continue
        ser = pd.to_numeric(df[col], errors="coerce")
        valid = ser.dropna()
        if len(valid) < 4:
            continue
        q1, q3 = float(valid.quantile(0.25)), float(valid.quantile(0.75))
        iqr = q3 - q1
        low, high = q1 - iqr_factor * iqr, q3 + iqr_factor * iqr
        iqr_mask = (ser < low) | (ser > high)

        std = float(valid.std(ddof=0))
        if std > 0:
            z_scores = (ser - float(valid.mean())) / std
            z_mask = z_scores.abs() > z_threshold
        else:
            z_mask = pd.Series(False, index=df.index)

        iqr_names = df.loc[iqr_mask.fillna(False), "name_canonical"].astype(str).tolist()
        z_names = df.loc[z_mask.fillna(False), "name_canonical"].astype(str).tolist()
        rows.append(
            {
                "variable": col,
                "n_valid": int(len(valid)),
                "iqr_lower_fence": round(low, 4),
                "iqr_upper_fence": round(high, 4),
                "n_iqr_outliers": len(iqr_names),
                "iqr_outlier_players": "; ".join(iqr_names[:10]),
                "n_zscore_outliers": len(z_names),
                "zscore_outlier_players": "; ".join(z_names[:10]),
            }
        )
    return pd.DataFrame(rows)


def target_class_distribution(df: pd.DataFrame, min_texts: int = 10, sufficient_texts: int = 30) -> pd.DataFrame:
    """Analyze class distribution and imbalance of `rating_above_median` across cohorts."""
    cohorts = [
        ("all_sample_players", df),
        ("all_rated_players", df[df["rating_above_median"].notna()]),
        (
            f"classification_eligible_n>={min_texts}",
            df[df["rating_above_median"].notna() & (df["n_texts"].fillna(0) >= min_texts)],
        ),
        (
            f"sensitivity_sufficient_n>={sufficient_texts}",
            df[df["rating_above_median"].notna() & (df["n_texts"].fillna(0) >= sufficient_texts)],
        ),
    ]
    rows: list[dict[str, Any]] = []
    for label, sub in cohorts:
        n_total = len(sub)
        n_pos = int((sub["rating_above_median"] == True).sum())  # noqa: E712
        n_neg = int((sub["rating_above_median"] == False).sum())  # noqa: E712
        n_na = int(sub["rating_above_median"].isna().sum())
        n_rated = n_pos + n_neg
        ratio = round(max(n_pos, n_neg) / min(n_pos, n_neg), 3) if min(n_pos, n_neg) > 0 else np.nan
        rows.append(
            {
                "cohort": label,
                "n_total": n_total,
                "n_positive_above_median": n_pos,
                "n_negative_at_or_below_median": n_neg,
                "n_missing_na": n_na,
                "positive_pct_of_rated": round(n_pos / n_rated * 100.0, 2) if n_rated else np.nan,
                "negative_pct_of_rated": round(n_neg / n_rated * 100.0, 2) if n_rated else np.nan,
                "imbalance_ratio_maj_to_min": ratio,
            }
        )
    return pd.DataFrame(rows)


def position_comparison(df: pd.DataFrame, positions: list[str]) -> pd.DataFrame:
    """Compare market value, minutes, age, text volume, sentiment, and rating across positions."""
    rows: list[dict[str, Any]] = []
    for pos in positions:
        sub = df[df["position_group"] == pos]
        rated = sub[sub["rating_above_median"].notna()]
        scored = sub[sub["text_quality_score"].notna()]
        rows.append(
            {
                "position_group": pos,
                "n_players": int(len(sub)),
                "n_rated": int(len(rated)),
                "n_unrated": int(len(sub) - len(rated)),
                "above_median_count": int((rated["rating_above_median"] == True).sum()),  # noqa: E712
                "above_median_rate_pct": _round_stat(rated["rating_above_median"].astype(bool).mean() * 100.0, 2)
                if len(rated)
                else np.nan,
                "market_value_median_m": _round_stat(sub["market_value_m"].median(), 2),
                "market_value_mean_m": _round_stat(sub["market_value_m"].mean(), 2),
                "minutes_median": _round_stat(sub["minutes"].median(), 1),
                "age_mean": _round_stat(sub["age_years"].mean(), 2) if "age_years" in sub else np.nan,
                "comments_median": _round_stat(sub["n_texts"].median(), 1),
                "sentences_median": _round_stat(sub["total_sentences"].median(), 1),
                "youtube_share_mean": _round_stat(sub["youtube_share"].mean(), 4),
                "tqs_mean": _round_stat(scored["text_quality_score"].mean(), 4) if len(scored) else np.nan,
                "tqs_median": _round_stat(scored["text_quality_score"].median(), 4) if len(scored) else np.nan,
                "rating_z_mean": _round_stat(rated["rating_pos_zscore"].mean(), 4) if len(rated) else np.nan,
                "n_aspects_covered_mean": _round_stat(sub["n_aspects_covered"].mean(), 2),
            }
        )
    return pd.DataFrame(rows)


def club_distribution(df: pd.DataFrame, expected_clubs: list[str]) -> pd.DataFrame:
    """Club coverage across all 20 Premier League clubs, explicitly surfacing zero-player clubs."""
    rows: list[dict[str, Any]] = []
    for club in expected_clubs:
        sub = df[df["club"] == club]
        rated = sub[sub["rating_above_median"].notna()]
        scored = sub[sub["text_quality_score"].notna()]
        rows.append(
            {
                "club": club,
                "n_sample_players": int(len(sub)),
                "n_rated": int(len(rated)),
                "above_median_count": int((rated["rating_above_median"] == True).sum()),  # noqa: E712
                "mean_market_value_m": _round_stat(sub["market_value_m"].mean(), 2) if len(sub) else np.nan,
                "mean_tqs": _round_stat(scored["text_quality_score"].mean(), 4) if len(scored) else np.nan,
                "mean_comments": _round_stat(sub["n_texts"].mean(), 1) if len(sub) else np.nan,
            }
        )
    return pd.DataFrame(rows).sort_values(["n_sample_players", "club"], ascending=[False, True]).reset_index(drop=True)


def evidence_bias_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Compare player characteristics across evidence sufficiency tiers."""
    order = ["bukti cukup", "bukti terbatas", "bukti tidak cukup"]
    rows: list[dict[str, Any]] = []
    for lvl in order:
        sub = df[df["evidence_level"] == lvl]
        rated = sub[sub["rating_above_median"].notna()]
        rows.append(
            {
                "evidence_level": lvl,
                "n_players": int(len(sub)),
                "share_pct": round(len(sub) / len(df) * 100.0, 2) if len(df) else 0.0,
                "n_rated": int(len(rated)),
                "above_median_rate_pct": round(float(rated["rating_above_median"].astype(bool).mean() * 100.0), 2)
                if len(rated)
                else np.nan,
                "market_value_median_m": _round_stat(sub["market_value_m"].median(), 2) if len(sub) else np.nan,
                "market_value_mean_m": _round_stat(sub["market_value_m"].mean(), 2) if len(sub) else np.nan,
                "comments_median": _round_stat(sub["n_texts"].median(), 1) if len(sub) else np.nan,
                "sentences_median": _round_stat(sub["total_sentences"].median(), 1) if len(sub) else np.nan,
                "reddit_sentences_mean": _round_stat(sub["reddit_count"].mean(), 1) if len(sub) else np.nan,
                "youtube_sentences_mean": _round_stat(sub["youtube_count"].mean(), 1) if len(sub) else np.nan,
                "rating_z_mean": _round_stat(rated["rating_pos_zscore"].mean(), 4) if len(rated) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def build_dataset_inventory(ws: LoadedWorkspace) -> pd.DataFrame:
    """Profile dimensions, unit of analysis, missingness, duplicates, and player_id overlap across all tables."""
    locked_ids = set(ws.text_sample["player_id"].astype(str))
    pop_ids = set(ws.metrics_df["player_id"].astype(str)) if ws.metrics_df is not None else set()
    entries: list[tuple[str, str, pd.DataFrame | None, list[str]]] = [
        ("metrics_numeric.parquet", "player (full PL population)", ws.metrics_df, ["player_id"]),
        ("text_sample.parquet (locked)", "player (stratified sample)", ws.text_sample, ["player_id"]),
        ("texts_deduped.parquet / 1_raw_data.csv", "comment + sentence (Stage B/C)", ws.texts_deduped_df, ["text_id"]),
        ("texts_linked (post-unify resolved)", "comment + sentence (Stage C)", ws.texts_linked_df, ["text_id"]),
        ("text_analysis (post-unify resolved)", "sentence x aspect (Stage D)", ws.text_analysis_df, ["text_id", "aspect"]),
        ("sentences_unique (quotes_df)", "sentence (unique)", ws.quotes_df, ["text_id"] if "text_id" in ws.quotes_df.columns else ["player_id", "text_clean"]),
        ("players_master (EDA table)", "player (enriched sample)", ws.players_master, ["player_id"]),
    ]
    rows: list[dict[str, Any]] = []
    for name, unit, frame, key_cols in entries:
        if frame is None or frame.empty:
            continue
        total_cells = frame.shape[0] * frame.shape[1]
        miss_cells = int(frame.isna().sum().sum())
        valid_keys = [c for c in key_cols if c in frame.columns]
        dup_keys = int(frame.duplicated(valid_keys).sum()) if valid_keys else 0
        pids = set(frame["player_id"].dropna().astype(str)) if "player_id" in frame.columns else set()
        rows.append(
            {
                "dataset": name,
                "unit_of_analysis": unit,
                "n_rows": int(frame.shape[0]),
                "n_cols": int(frame.shape[1]),
                "missing_cells_pct": round(miss_cells / total_cells * 100.0, 2) if total_cells else 0.0,
                "duplicate_key_rows": dup_keys,
                "unique_player_ids": len(pids),
                "overlap_with_locked_70": len(pids & locked_ids),
                "overlap_with_pop_340": len(pids & pop_ids) if pop_ids else np.nan,
            }
        )
    return pd.DataFrame(rows)


def population_representativeness_analysis(
    metrics_df: pd.DataFrame | None,
    text_sample: pd.DataFrame,
    clubs: list[str],
    positions: list[str],
    season_end: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Full 340-player population EDA: sample representativeness tests, 20-club table, and population correlations."""
    if metrics_df is None or metrics_df.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), {}

    pop = metrics_df.copy()
    pop["market_value_eur"] = pd.to_numeric(pop["market_value_eur"], errors="coerce")
    pop["market_value_m"] = pop["market_value_eur"] / 1e6
    pop["minutes"] = pd.to_numeric(pop["minutes"], errors="coerce")
    pop["avg_rating"] = pd.to_numeric(pop.get("avg_rating"), errors="coerce")
    pop["rating_pos_zscore"] = pd.to_numeric(pop.get("rating_pos_zscore"), errors="coerce")
    if "birth_date" in pop.columns:
        end_ts = pd.Timestamp(season_end)
        pop["age_years"] = (end_ts - pd.to_datetime(pop["birth_date"], errors="coerce")).dt.days / 365.25

    locked_ids = set(text_sample["player_id"].astype(str))
    pop["in_locked"] = pop["player_id"].astype(str).isin(locked_ids)

    # 1. Sample (n=70) vs Non-sample (n=270) distribution tests
    rep_rows: list[dict[str, Any]] = []
    for col in ("market_value_m", "minutes", "avg_rating", "rating_pos_zscore", "age_years"):
        if col not in pop.columns:
            continue
        samp_v = pd.to_numeric(pop.loc[pop["in_locked"], col], errors="coerce").dropna()
        rest_v = pd.to_numeric(pop.loc[~pop["in_locked"], col], errors="coerce").dropna()
        all_v = pd.to_numeric(pop[col], errors="coerce").dropna()
        if len(samp_v) < 3 or len(rest_v) < 3:
            continue
        mw_u, mw_p = stats.mannwhitneyu(samp_v, rest_v, alternative="two-sided")
        ks_d, ks_p = stats.ks_2samp(samp_v, rest_v)
        rep_rows.append(
            {
                "variable": col,
                "sample_n": int(len(samp_v)),
                "population_n": int(len(all_v)),
                "non_sample_n": int(len(rest_v)),
                "sample_mean": round(float(samp_v.mean()), 4),
                "sample_median": round(float(samp_v.median()), 4),
                "pop_mean": round(float(all_v.mean()), 4),
                "pop_median": round(float(all_v.median()), 4),
                "mannwhitney_u": round(float(mw_u), 2),
                "mannwhitney_p": round(float(mw_p), 4),
                "ks_stat": round(float(ks_d), 4),
                "ks_p": round(float(ks_p), 4),
                "representative_at_05": bool(mw_p >= 0.05 and ks_p >= 0.05),
            }
        )
    rep_df = pd.DataFrame(rep_rows)

    # Chi-square test on position_group proportions (sample vs 340-player population)
    pop_pos_counts = pop["position_group"].value_counts().reindex(positions, fill_value=0)
    samp_pos_counts = pop.loc[pop["in_locked"], "position_group"].value_counts().reindex(positions, fill_value=0)
    expected_pos = pop_pos_counts / pop_pos_counts.sum() * samp_pos_counts.sum()
    if (expected_pos > 0).all():
        chi2_stat, chi2_p = stats.chisquare(f_obs=samp_pos_counts, f_exp=expected_pos)
        pos_chi2 = {
            "chi2_stat": round(float(chi2_stat), 4),
            "p_value": round(float(chi2_p), 4),
            "note": "Stratified sampling deliberately over-samples GK (33%) to fill all 4x4 strata cells.",
        }
    else:
        pos_chi2 = {}

    # 2. Population club distribution (all 20 clubs)
    club_rows: list[dict[str, Any]] = []
    for club in clubs:
        sub = pop[pop["club"] == club]
        rated = sub[sub["avg_rating"].notna()]
        samp_sub = sub[sub["in_locked"]]
        club_rows.append(
            {
                "club": club,
                "n_pop_players": int(len(sub)),
                "n_pop_rated": int(len(rated)),
                "n_sample_players": int(len(samp_sub)),
                "sample_share_pct": round(len(samp_sub) / len(sub) * 100.0, 2) if len(sub) else 0.0,
                "pop_mv_median_m": _round_stat(sub["market_value_m"].median(), 2),
                "pop_mv_mean_m": _round_stat(sub["market_value_m"].mean(), 2),
                "pop_rating_mean": _round_stat(rated["avg_rating"].mean(), 3) if len(rated) else np.nan,
                "pop_above_median_pct": round(float((rated["rating_above_median"] == True).mean() * 100.0), 2)  # noqa: E712
                if len(rated)
                else np.nan,
            }
        )
    pop_club_df = pd.DataFrame(club_rows).sort_values(["n_pop_players", "club"], ascending=[False, True]).reset_index(drop=True)

    # 3. Population-wide numeric correlations (n=288 rated) & per-position Market Value vs Rating
    rated_pop = pop[pop["avg_rating"].notna()].copy()
    pop_pairs = [
        ("market_value_m", "avg_rating"),
        ("market_value_m", "rating_pos_zscore"),
        ("value_pos_percentile", "rating_pos_zscore"),
        ("minutes", "avg_rating"),
        ("minutes", "market_value_m"),
        ("age_years", "market_value_m"),
        ("age_years", "avg_rating"),
        ("xg_per90", "avg_rating"),
        ("xa_per90", "avg_rating"),
        ("tackles_per90", "avg_rating"),
        ("interceptions_per90", "avg_rating"),
        ("accurate_pass_per90", "avg_rating"),
        ("saves_per90", "avg_rating"),
    ]
    pop_corr_all = pairwise_correlations(rated_pop, pop_pairs, f"population_rated_n={len(rated_pop)}")
    pos_corr_frames = [pop_corr_all]
    for pos in positions:
        sub_p = rated_pop[rated_pop["position_group"] == pos]
        pos_corr_frames.append(
            pairwise_correlations(sub_p, [("market_value_m", "avg_rating"), ("minutes", "avg_rating")], f"population_{pos}_n={len(sub_p)}")
        )
    pop_corr_df = pd.concat(pos_corr_frames, ignore_index=True)

    mv_rt_row = pop_corr_all[(pop_corr_all["var_x"] == "market_value_m") & (pop_corr_all["var_y"] == "avg_rating")]
    mv_z_row = pop_corr_all[(pop_corr_all["var_x"] == "market_value_m") & (pop_corr_all["var_y"] == "rating_pos_zscore")]
    pop_insights = {
        "population_total": int(len(pop)),
        "population_rated": int(len(rated_pop)),
        "population_unrated": int(len(pop) - len(rated_pop)),
        "population_above_median_n": int((rated_pop["rating_above_median"] == True).sum()),  # noqa: E712
        "population_at_or_below_median_n": int((rated_pop["rating_above_median"] == False).sum()),  # noqa: E712
        "position_chi2_test": pos_chi2,
        "pop_mv_vs_avg_rating": {
            "n": int(mv_rt_row.iloc[0]["n"]),
            "spearman_rho": float(mv_rt_row.iloc[0]["spearman_rho"]),
            "p_value": float(mv_rt_row.iloc[0]["spearman_p"]),
        }
        if not mv_rt_row.empty
        else {},
        "pop_mv_vs_rating_z": {
            "n": int(mv_z_row.iloc[0]["n"]),
            "spearman_rho": float(mv_z_row.iloc[0]["spearman_rho"]),
            "p_value": float(mv_z_row.iloc[0]["spearman_p"]),
        }
        if not mv_z_row.empty
        else {},
        "representativeness_tests": rep_df.to_dict("records"),
    }
    return rep_df, pop_club_df, pop_corr_df, pop_insights


def quote_length_and_source_stats(
    quotes_df: pd.DataFrame,
    aspect_sentences_df: pd.DataFrame,
    *,
    is_full_corpus: bool = False,
) -> pd.DataFrame:
    """Text length and sentiment summary by source for untruncated aspect sentences and all/curated sentences."""
    rows: list[dict[str, Any]] = []
    main_scope = "all_valid_sentences_100pct_complete" if is_full_corpus else "curated_quotes_top25_per_player"
    for scope_name, frame in [
        ("aspect_bearing_100pct_complete", aspect_sentences_df),
        (main_scope, quotes_df),
    ]:
        if frame.empty:
            continue
        for src in ("ALL", "Reddit", "YouTube"):
            sub = frame if src == "ALL" else frame[frame["source_label"] == src]
            if sub.empty:
                continue
            rows.append(
                {
                    "scope": scope_name,
                    "source": src,
                    "n_sentences": int(len(sub)),
                    "word_mean": round(float(sub["word_count"].mean()), 2),
                    "word_median": round(float(sub["word_count"].median()), 1),
                    "word_std": round(float(sub["word_count"].std(ddof=1)), 2) if len(sub) > 1 else 0.0,
                    "word_min": int(sub["word_count"].min()),
                    "word_max": int(sub["word_count"].max()),
                    "char_mean": round(float(sub["char_count"].mean()), 1),
                    "char_median": round(float(sub["char_count"].median()), 1),
                    "sentiment_mean": round(float(sub["sentiment_score"].mean()), 4),
                    "sentiment_median": round(float(sub["sentiment_score"].median()), 4),
                    "pos_pct": round(float((sub["sentiment_label"] == "positive").mean() * 100.0), 2),
                    "neu_pct": round(float((sub["sentiment_label"] == "neutral").mean() * 100.0), 2),
                    "neg_pct": round(float((sub["sentiment_label"] == "negative").mean() * 100.0), 2),
                }
            )
    return pd.DataFrame(rows)


def pairwise_correlations(df: pd.DataFrame, pairs: list[tuple[str, str]], cohort_label: str) -> pd.DataFrame:
    """Compute Spearman and Pearson correlation with p-values for specified variable pairs."""
    rows: list[dict[str, Any]] = []
    for var_x, var_y in pairs:
        if var_x not in df.columns or var_y not in df.columns:
            continue
        sub = df[[var_x, var_y]].apply(pd.to_numeric, errors="coerce").dropna()
        n = len(sub)
        if n < 3 or sub[var_x].nunique() < 2 or sub[var_y].nunique() < 2:
            rows.append(
                {
                    "cohort": cohort_label,
                    "var_x": var_x,
                    "var_y": var_y,
                    "n": n,
                    "spearman_rho": np.nan,
                    "spearman_p": np.nan,
                    "pearson_r": np.nan,
                    "pearson_p": np.nan,
                }
            )
            continue
        sr, sp = stats.spearmanr(sub[var_x], sub[var_y])
        pr, pp = stats.pearsonr(sub[var_x], sub[var_y])
        rows.append(
            {
                "cohort": cohort_label,
                "var_x": var_x,
                "var_y": var_y,
                "n": n,
                "spearman_rho": round(float(sr), 4),
                "spearman_p": round(float(sp), 4),
                "pearson_r": round(float(pr), 4),
                "pearson_p": round(float(pp), 4),
            }
        )
    return pd.DataFrame(rows)


def aspect_performance_analysis(df: pd.DataFrame, aspects: list[str]) -> pd.DataFrame:
    """Quantify each of the 8 football aspects against actual performance (`rating_pos_zscore` & binary target)."""
    elig = df[df["rating_above_median"].notna() & (df["n_texts"].fillna(0) >= 10)].copy()
    rows: list[dict[str, Any]] = []
    for asp in aspects:
        mean_col = f"asp_mean_{asp}"
        share_col = f"asp_share_{asp}"
        sub = elig[[mean_col, "rating_pos_zscore", "rating_above_median"]].dropna()
        n_obs = len(sub)
        if n_obs >= 3 and sub[mean_col].nunique() > 1:
            sr, sp = stats.spearmanr(sub[mean_col], sub["rating_pos_zscore"])
            pr, pp = stats.pearsonr(sub[mean_col], sub["rating_pos_zscore"])
        else:
            sr, sp, pr, pp = np.nan, np.nan, np.nan, np.nan

        pos_vals = sub.loc[sub["rating_above_median"] == True, mean_col]  # noqa: E712
        neg_vals = sub.loc[sub["rating_above_median"] == False, mean_col]  # noqa: E712
        if len(pos_vals) >= 2 and len(neg_vals) >= 2:
            _, mw_p = stats.mannwhitneyu(pos_vals, neg_vals, alternative="two-sided")
            mw_p = float(mw_p)
        else:
            mw_p = np.nan

        # Also correlation of aspect share (frequency) with rating z-score across all 55 eligible.
        sh_sub = elig[[share_col, "rating_pos_zscore"]].dropna()
        if len(sh_sub) >= 3 and sh_sub[share_col].nunique() > 1:
            sh_rho, sh_p = stats.spearmanr(sh_sub[share_col], sh_sub["rating_pos_zscore"])
        else:
            sh_rho, sh_p = np.nan, np.nan

        rows.append(
            {
                "aspect": asp,
                "eligible_players_observed": n_obs,
                "eligible_coverage_pct": round(n_obs / len(elig) * 100.0, 2) if len(elig) else 0.0,
                "exact_zero_mean_observed": int((sub[mean_col] == 0.0).sum()),
                "mean_sent_above_median": round(float(pos_vals.mean()), 4) if len(pos_vals) else np.nan,
                "mean_sent_below_or_eq_median": round(float(neg_vals.mean()), 4) if len(neg_vals) else np.nan,
                "mean_diff_above_minus_below": round(float(pos_vals.mean() - neg_vals.mean()), 4)
                if len(pos_vals) and len(neg_vals)
                else np.nan,
                "spearman_mean_vs_rating_z": round(float(sr), 4) if pd.notna(sr) else np.nan,
                "spearman_p": round(float(sp), 4) if pd.notna(sp) else np.nan,
                "pearson_mean_vs_rating_z": round(float(pr), 4) if pd.notna(pr) else np.nan,
                "mannwhitney_p": round(float(mw_p), 4) if pd.notna(mw_p) else np.nan,
                "spearman_share_vs_rating_z": round(float(sh_rho), 4) if pd.notna(sh_rho) else np.nan,
                "spearman_share_p": round(float(sh_p), 4) if pd.notna(sh_p) else np.nan,
            }
        )
    return pd.DataFrame(rows).sort_values("spearman_mean_vs_rating_z", ascending=False).reset_index(drop=True)


def identify_discrepancy_players(df: pd.DataFrame, min_texts: int = 10) -> pd.DataFrame:
    """Classify rated eligible players into sentiment-vs-performance quadrants and rank discrepancies."""
    elig = df[
        df["rating_above_median"].notna()
        & (df["n_texts"].fillna(0) >= min_texts)
        & df["text_quality_score"].notna()
    ].copy()
    if elig.empty:
        return pd.DataFrame()

    tqs_med = float(elig["text_quality_score"].median())
    tqs_std = float(elig["text_quality_score"].std(ddof=0)) or 1.0
    elig["tqs_z_within_sample"] = (elig["text_quality_score"] - float(elig["text_quality_score"].mean())) / tqs_std
    elig["discrepancy_tqs_z_minus_rating_z"] = elig["tqs_z_within_sample"] - elig["rating_pos_zscore"]

    high_tqs = elig["text_quality_score"] >= tqs_med
    above_med = elig["rating_above_median"].astype(bool)
    elig["quadrant"] = np.select(
        [
            high_tqs & above_med,
            high_tqs & (~above_med),
            (~high_tqs) & above_med,
            (~high_tqs) & (~above_med),
        ],
        [
            "Aligned High (High Text, Above Median)",
            "Contrast: High Sentiment / Low Rating",
            "Contrast: Low Sentiment / High Rating",
            "Aligned Low (Low Text, Below/Eq Median)",
        ],
        default="Unknown",
    )

    cols = [
        "player_id",
        "name_canonical",
        "club",
        "position_group",
        "price_quartile",
        "market_value_m",
        "value_pos_percentile",
        "evidence_level",
        "n_texts",
        "reddit_count",
        "youtube_count",
        "text_quality_score",
        "rating_pos_zscore",
        "rating_above_median",
        "undervalued_flag",
        "tqs_z_within_sample",
        "discrepancy_tqs_z_minus_rating_z",
        "quadrant",
        "top_aspects",
    ]
    return (
        elig[cols]
        .sort_values("discrepancy_tqs_z_minus_rating_z", ascending=False)
        .reset_index(drop=True)
    )


def run_eda_analytics(ws: LoadedWorkspace) -> dict[str, Any]:
    """Execute all four EDA pillars and return structured tables plus machine-readable insights."""
    df = ws.players_master.copy()
    cfg = ws.cfg
    eda_cfg = cfg.get("eda", {})
    cls_cfg = cfg.get("classification", {})
    aspects = list(cfg["nlp"]["aspects"].keys())
    positions = list(cfg["population"]["position_groups"])
    clubs = list(cfg["league"]["clubs"])
    min_texts = int(cls_cfg.get("min_texts", cfg["scoring"]["min_texts"]))
    suff_texts = int(cls_cfg.get("sensitivity_min_texts", int(cfg["scoring"]["limited_texts_max"]) + 1))

    # Pillar A — Dataset Profiling
    dataset_inv_df = build_dataset_inventory(ws)
    schema_df = profile_schema(df)
    key_numeric_cols = [
        "market_value_m",
        "value_pos_percentile",
        "minutes",
        "age_years",
        "avg_rating",
        "n_texts",
        "reddit_count",
        "youtube_count",
        "total_sentences",
        "reddit_share",
        "youtube_share",
        "sentences_per_comment",
        "all_sent_mean",
        "all_sent_std",
        "all_pos_ratio",
        "all_neg_ratio",
        "all_pos_neg_balance",
        "all_avg_word_count",
        "mean_link_confidence",
        "text_quality_score",
        "player_aspect_weighted_mean",
        "aspect_sent_mean",
        "n_aspects_covered",
        "total_aspect_mentions",
        "aspect_mention_rate",
        "rating_pos_zscore",
    ]
    num_stats_df = numeric_descriptive_stats(df, key_numeric_cols)
    cat_cols = [
        "position_group",
        "price_quartile",
        "evidence_level",
        "dominant_sentiment",
        "rating_above_median",
        "undervalued_flag",
        "hidden_gem_flag",
        "overhyped_flag",
    ]
    cat_stats_df = categorical_descriptive_stats(df, cat_cols)
    outliers_df = detect_outliers(
        df,
        [
            "market_value_m",
            "minutes",
            "age_years",
            "n_texts",
            "total_sentences",
            "youtube_count",
            "text_quality_score",
            "rating_pos_zscore",
            "aspect_mention_rate",
        ],
        iqr_factor=float(eda_cfg.get("outlier_iqr_factor", 1.5)),
        z_threshold=float(eda_cfg.get("outlier_zscore_threshold", 2.5)),
    )
    target_dist_df = target_class_distribution(df, min_texts=min_texts, sufficient_texts=suff_texts)

    duplicate_checks = {
        "players_master_duplicate_player_id": int(df["player_id"].duplicated().sum()),
        "players_master_duplicate_fotmob_id": int(df["fotmob_id"].duplicated().sum()),
        "players_master_duplicate_name_canonical": int(df["name_canonical"].duplicated().sum()),
        "quotes_duplicate_player_text": int(ws.quotes_df.duplicated(["player_id", "text_clean"]).sum())
        if not ws.quotes_df.empty
        else 0,
        "aspect_sentences_duplicate_player_text": int(
            ws.aspect_sentences_df.duplicated(["player_id", "text_clean"]).sum()
        )
        if not ws.aspect_sentences_df.empty
        else 0,
    }

    # Pillar B — Player & Market Value Analysis (+ Full 340-player population representativeness)
    pos_comp_df = position_comparison(df, positions)
    club_dist_df = club_distribution(df, clubs)
    pop_rep_df, pop_club_df, pop_corr_df, pop_insights = population_representativeness_analysis(
        ws.metrics_df,
        ws.text_sample,
        clubs,
        positions,
        str(cfg["league"]["season_end"]),
    )
    strat_matrix_df = (
        df.groupby(["position_group", "price_quartile"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=positions, columns=["Q1", "Q2", "Q3", "Q4"], fill_value=0)
    )
    quartile_perf_rows = []
    rated_df = df[df["rating_above_median"].notna()]
    for q in ("Q1", "Q2", "Q3", "Q4"):
        sub = df[df["price_quartile"] == q]
        sub_r = rated_df[rated_df["price_quartile"] == q]
        sub_s = sub[sub["text_quality_score"].notna()]
        quartile_perf_rows.append(
            {
                "price_quartile": q,
                "n_sample": int(len(sub)),
                "n_rated": int(len(sub_r)),
                "above_median_count": int((sub_r["rating_above_median"] == True).sum()),  # noqa: E712
                "above_median_rate_pct": round(float(sub_r["rating_above_median"].astype(bool).mean() * 100.0), 2)
                if len(sub_r)
                else np.nan,
                "market_value_median_m": _round_stat(sub["market_value_m"].median(), 2),
                "rating_z_mean": _round_stat(sub_r["rating_pos_zscore"].mean(), 4) if len(sub_r) else np.nan,
                "tqs_mean": _round_stat(sub_s["text_quality_score"].mean(), 4) if len(sub_s) else np.nan,
                "comments_median": _round_stat(sub["n_texts"].median(), 1),
                "youtube_sentences_mean": _round_stat(sub["youtube_count"].mean(), 1),
            }
        )
    quartile_perf_df = pd.DataFrame(quartile_perf_rows)

    # Kruskal-Wallis tests across position groups
    pos_tests: dict[str, dict[str, float]] = {}
    for col in ("market_value_m", "minutes", "n_texts", "text_quality_score", "rating_pos_zscore"):
        groups = [df.loc[df["position_group"] == p, col].dropna().to_numpy(dtype=float) for p in positions]
        groups = [g for g in groups if len(g) >= 2]
        if len(groups) >= 2:
            stat_v, p_v = stats.kruskal(*groups)
            pos_tests[col] = {"kruskal_h": round(float(stat_v), 4), "p_value": round(float(p_v), 4)}

    # Pillar C — Text & NLP Analysis
    evidence_bias_df = evidence_bias_summary(df)
    is_full_corpus = not bool(ws.corpus_meta.get("quotes_non_aspect_truncated", True))
    text_length_df = quote_length_and_source_stats(
        ws.quotes_df, ws.aspect_sentences_df, is_full_corpus=is_full_corpus
    )

    # Quota censoring statistics
    reddit_quota = int(cfg["text_sources"]["reddit"]["max_texts_per_player"])
    yt_quota = int(cfg["text_sources"]["youtube"]["max_texts_per_player"])
    quota_stats = {
        "reddit_comment_quota": reddit_quota,
        "youtube_comment_quota": yt_quota,
        "players_at_or_above_60_comments": int((df["n_texts"] >= reddit_quota).sum()),
        "players_at_or_above_60_comments_pct": round(float((df["n_texts"] >= reddit_quota).mean() * 100.0), 2),
        "players_at_exact_60_comments": int((df["n_texts"] == reddit_quota).sum()),
        "players_at_100_combined_cap": int((df["n_texts"] >= reddit_quota + yt_quota).sum()),
        "players_with_zero_reddit_sentences": int((df["reddit_count"] == 0).sum()),
        "players_with_zero_youtube_sentences": int((df["youtube_count"] == 0).sum()),
    }

    # Reddit vs YouTube sentence length AND sentiment Mann-Whitney U tests
    source_length_test: dict[str, Any] = {}
    source_sentiment_test: dict[str, Any] = {}
    if not ws.quotes_df.empty:
        r_len = ws.quotes_df.loc[ws.quotes_df["source_label"] == "Reddit", "word_count"].to_numpy()
        y_len = ws.quotes_df.loc[ws.quotes_df["source_label"] == "YouTube", "word_count"].to_numpy()
        if len(r_len) >= 2 and len(y_len) >= 2:
            u_stat, u_p = stats.mannwhitneyu(r_len, y_len, alternative="two-sided")
            source_length_test = {
                "scope": "all_sentences" if is_full_corpus else "curated_quotes",
                "reddit_n": int(len(r_len)),
                "youtube_n": int(len(y_len)),
                "reddit_word_median": float(np.median(r_len)),
                "youtube_word_median": float(np.median(y_len)),
                "mannwhitney_u": round(float(u_stat), 2),
                "p_value": round(float(u_p), 5),
            }
        r_snt = ws.quotes_df.loc[ws.quotes_df["source_label"] == "Reddit", "sentiment_score"].dropna().to_numpy()
        y_snt = ws.quotes_df.loc[ws.quotes_df["source_label"] == "YouTube", "sentiment_score"].dropna().to_numpy()
        if len(r_snt) >= 2 and len(y_snt) >= 2:
            us_stat, us_p = stats.mannwhitneyu(r_snt, y_snt, alternative="two-sided")
            source_sentiment_test = {
                "scope": "all_sentences" if is_full_corpus else "curated_quotes",
                "reddit_mean": round(float(np.mean(r_snt)), 4),
                "youtube_mean": round(float(np.mean(y_snt)), 4),
                "reddit_median": round(float(np.median(r_snt)), 4),
                "youtube_median": round(float(np.median(y_snt)), 4),
                "mannwhitney_u": round(float(us_stat), 2),
                "p_value": round(float(us_p), 5),
            }

    # Pillar D — Multivariate Analysis
    elig_df = df[df["rating_above_median"].notna() & (df["n_texts"].fillna(0) >= min_texts)].copy()
    corr_vars = [
        "market_value_m",
        "value_pos_percentile",
        "minutes",
        "age_years",
        "avg_rating",
        "n_texts",
        "reddit_count",
        "youtube_count",
        "total_sentences",
        "youtube_share",
        "all_sent_mean",
        "all_pos_neg_balance",
        "all_avg_word_count",
        "mean_link_confidence",
        "n_aspects_covered",
        "aspect_mention_rate",
        "player_aspect_weighted_mean",
        "aspect_sent_mean",
        "text_quality_score",
        "rating_pos_zscore",
    ]
    corr_frame = elig_df[[c for c in corr_vars if c in elig_df.columns]].apply(pd.to_numeric, errors="coerce")
    spearman_matrix_df = corr_frame.corr(method="spearman").round(4)
    pearson_matrix_df = corr_frame.corr(method="pearson").round(4)

    key_pairs = [
        ("market_value_m", "rating_pos_zscore"),
        ("market_value_m", "avg_rating"),
        ("value_pos_percentile", "rating_pos_zscore"),
        ("minutes", "rating_pos_zscore"),
        ("age_years", "market_value_m"),
        ("n_texts", "market_value_m"),
        ("total_sentences", "market_value_m"),
        ("reddit_count", "market_value_m"),
        ("youtube_count", "market_value_m"),
        ("youtube_share", "market_value_m"),
        ("text_quality_score", "rating_pos_zscore"),
        ("text_quality_score", "avg_rating"),
        ("text_quality_score", "market_value_m"),
        ("all_sent_mean", "rating_pos_zscore"),
        ("all_pos_neg_balance", "rating_pos_zscore"),
        ("all_avg_word_count", "rating_pos_zscore"),
        ("mean_link_confidence", "rating_pos_zscore"),
        ("player_aspect_weighted_mean", "rating_pos_zscore"),
        ("aspect_sent_mean", "rating_pos_zscore"),
        ("n_aspects_covered", "rating_pos_zscore"),
        ("aspect_mention_rate", "rating_pos_zscore"),
        ("n_texts", "rating_pos_zscore"),
        ("youtube_count", "rating_pos_zscore"),
        ("youtube_share", "rating_pos_zscore"),
        ("reddit_count", "rating_pos_zscore"),
    ]
    pairwise_elig = pairwise_correlations(elig_df, key_pairs, f"eligible_rated_n={len(elig_df)}")
    pairwise_all = pairwise_correlations(
        df,
        [
            ("n_texts", "market_value_m"),
            ("youtube_count", "market_value_m"),
            ("reddit_count", "market_value_m"),
            ("text_quality_score", "market_value_m"),
            ("market_value_m", "rating_pos_zscore"),
        ],
        f"all_sample_n={len(df)}",
    )
    pairwise_df = pd.concat([pairwise_elig, pairwise_all], ignore_index=True)

    aspect_perf_df = aspect_performance_analysis(df, aspects)
    discrepancy_df = identify_discrepancy_players(df, min_texts=min_texts)

    # Group difference on binary target `rating_above_median` (Mann-Whitney U)
    binary_group_tests: list[dict[str, Any]] = []
    for col in [
        "text_quality_score",
        "all_sent_mean",
        "all_pos_ratio",
        "all_neg_ratio",
        "all_pos_neg_balance",
        "all_avg_word_count",
        "mean_link_confidence",
        "player_aspect_weighted_mean",
        "aspect_sent_mean",
        "aspect_pos_ratio",
        "aspect_neg_ratio",
        "n_texts",
        "total_sentences",
        "youtube_count",
        "youtube_share",
        "reddit_count",
        "n_aspects_covered",
        "aspect_mention_rate",
        "market_value_m",
        "minutes",
    ]:
        if col not in elig_df.columns:
            continue
        a = pd.to_numeric(elig_df.loc[elig_df["rating_above_median"] == True, col], errors="coerce").dropna()  # noqa: E712
        b = pd.to_numeric(elig_df.loc[elig_df["rating_above_median"] == False, col], errors="coerce").dropna()  # noqa: E712
        if len(a) >= 2 and len(b) >= 2:
            u_stat, p_val = stats.mannwhitneyu(a, b, alternative="two-sided")
            binary_group_tests.append(
                {
                    "variable": col,
                    "n_above": int(len(a)),
                    "n_below_or_eq": int(len(b)),
                    "mean_above": round(float(a.mean()), 4),
                    "median_above": round(float(a.median()), 4),
                    "mean_below_or_eq": round(float(b.mean()), 4),
                    "median_below_or_eq": round(float(b.median()), 4),
                    "diff_mean": round(float(a.mean() - b.mean()), 4),
                    "mannwhitney_u": round(float(u_stat), 2),
                    "p_value": round(float(p_val), 4),
                }
            )
    binary_tests_df = (
        pd.DataFrame(binary_group_tests).sort_values("p_value").reset_index(drop=True)
        if binary_group_tests
        else pd.DataFrame(
            columns=[
                "variable",
                "n_above",
                "n_below_or_eq",
                "mean_above",
                "median_above",
                "mean_below_or_eq",
                "median_below_or_eq",
                "diff_mean",
                "mannwhitney_u",
                "p_value",
            ]
        )
    )

    # Existing undervalued shortlist summary (preserving exact Stage E rules without changing thresholds)
    candidates_df = df[
        (df["evidence_level"] == "bukti cukup")
        & (df["value_pos_percentile"] <= float(cfg["thresholds"]["market_value_percentile"]))
    ].copy()
    cukup = df[df["evidence_level"] == "bukti cukup"].copy()
    cukup["_tqs_pctl"] = cukup.groupby("position_group")["text_quality_score"].rank(pct=True) * 100.0
    initial_cands = cukup[
        (cukup["_tqs_pctl"] >= float(cfg["thresholds"]["text_quality_percentile"]))
        & (cukup["value_pos_percentile"] <= float(cfg["thresholds"]["market_value_percentile"]))
    ].sort_values("text_quality_score", ascending=False)

    # Structured insights dictionary (strictly traced to actual numbers, safe claim language)
    missing_clubs = club_dist_df.loc[club_dist_df["n_sample_players"] == 0, "club"].tolist()
    top_aspect_row = aspect_perf_df.iloc[0].to_dict() if not aspect_perf_df.empty else {}

    def _lookup_rho(vx: str, vy: str) -> dict[str, Any]:
        m = pairwise_elig[(pairwise_elig["var_x"] == vx) & (pairwise_elig["var_y"] == vy)]
        if m.empty:
            return {}
        r = m.iloc[0]
        return {"n": int(r["n"]), "spearman_rho": float(r["spearman_rho"]), "p_value": float(r["spearman_p"])}

    insights = {
        "data_source_mode": ws.mode,
        "consistency_audit": ws.consistency_audit,
        "duplicate_checks": duplicate_checks,
        "quota_censoring": quota_stats,
        "position_kruskal_tests": pos_tests,
        "source_length_test": source_length_test,
        "source_sentiment_test": source_sentiment_test,
        "population_analysis": pop_insights,
        "missing_clubs_in_sample": missing_clubs,
        "key_correlations_eligible": {
            "market_value_vs_rating": _lookup_rho("market_value_m", "rating_pos_zscore"),
            "tqs_vs_rating": _lookup_rho("text_quality_score", "rating_pos_zscore"),
            "all_sent_mean_vs_rating": _lookup_rho("all_sent_mean", "rating_pos_zscore"),
            "tqs_vs_market_value": _lookup_rho("text_quality_score", "market_value_m"),
            "n_texts_vs_market_value": _lookup_rho("n_texts", "market_value_m"),
            "youtube_count_vs_market_value": _lookup_rho("youtube_count", "market_value_m"),
            "reddit_count_vs_market_value": _lookup_rho("reddit_count", "market_value_m"),
            "youtube_count_vs_rating": _lookup_rho("youtube_count", "rating_pos_zscore"),
            "aspect_weighted_mean_vs_rating": _lookup_rho("player_aspect_weighted_mean", "rating_pos_zscore"),
        },
        "most_informative_aspect": top_aspect_row,
        "initial_text_price_candidates": [
            {
                "player_id": str(r["player_id"]),
                "name_canonical": str(r["name_canonical"]),
                "club": str(r["club"]),
                "position_group": str(r["position_group"]),
                "text_quality_score": round(float(r["text_quality_score"]), 4),
                "market_value_m": round(float(r["market_value_m"]), 2),
                "rating_pos_zscore": None if pd.isna(r["rating_pos_zscore"]) else round(float(r["rating_pos_zscore"]), 3),
                "rating_above_median": None if pd.isna(r["rating_above_median"]) else bool(r["rating_above_median"]),
                "undervalued_flag": bool(r["undervalued_flag"]),
            }
            for _, r in initial_cands.iterrows()
        ],
        "top_high_sentiment_low_rating": discrepancy_df[
            discrepancy_df["quadrant"] == "Contrast: High Sentiment / Low Rating"
        ][["name_canonical", "club", "position_group", "text_quality_score", "rating_pos_zscore", "market_value_m"]]
        .head(5)
        .to_dict("records"),
        "top_low_sentiment_high_rating": discrepancy_df[
            discrepancy_df["quadrant"] == "Contrast: Low Sentiment / High Rating"
        ]
        .sort_values("discrepancy_tqs_z_minus_rating_z", ascending=True)[
            ["name_canonical", "club", "position_group", "text_quality_score", "rating_pos_zscore", "market_value_m"]
        ]
        .head(5)
        .to_dict("records"),
        "quadrant_counts": discrepancy_df["quadrant"].value_counts().to_dict(),
        "manual_eval_summary": ws.corpus_meta.get("manual_eval", {}),
        "retrieval_relevance_status": ws.corpus_meta.get("retrieval_relevance", {}),
        "nlp_corpus_summary": ws.corpus_meta.get("nlp_corpus", {}),
        "linking_funnel": ws.corpus_meta.get("linking_funnel", {}),
        "dedupe_inputs": ws.corpus_meta.get("dedupe_inputs", {}),
        "notes": ws.notes,
    }

    return {
        "players_master": df,
        "dataset_inventory": dataset_inv_df,
        "schema_profile": schema_df,
        "numeric_summary": num_stats_df,
        "categorical_summary": cat_stats_df,
        "outliers": outliers_df,
        "target_distribution": target_dist_df,
        "position_comparison": pos_comp_df,
        "club_distribution": club_dist_df,
        "stratification_matrix": strat_matrix_df,
        "quartile_performance": quartile_perf_df,
        "population_benchmarks": ws.population_benchmarks,
        "population_representativeness": pop_rep_df,
        "population_club_distribution": pop_club_df,
        "population_correlations": pop_corr_df,
        "aspect_corpus": ws.aspect_corpus,
        "aspect_heatmap": ws.aspect_heatmap,
        "source_breakdown": ws.source_breakdown,
        "evidence_bias": evidence_bias_df,
        "text_length_stats": text_length_df,
        "spearman_matrix": spearman_matrix_df,
        "pearson_matrix": pearson_matrix_df,
        "pairwise_correlations": pairwise_df,
        "aspect_performance": aspect_perf_df,
        "binary_target_tests": binary_tests_df,
        "discrepancy_players": discrepancy_df,
        "insights": insights,
    }
