"""Leakage-free text feature engineering for supervised classification.

Target:
    ``rating_above_median`` (1 = FotMob rating strictly above positional median;
    0 = at or below positional median; missing ``<NA>`` rows are EXCLUDED and
    never imputed to 0/False).

Leakage controls:
  * Enforces an explicit forbidden-feature guard against target, numeric
    ratings, market value, price percentiles/quartiles, rule-based flags,
    player identities, and global-prior-shrunk ``text_quality_score``.
  * Explicitly separates missing aspect evidence (``asp_present_<asp> == 0``
    and ``asp_mean_<asp> == NaN``) from genuinely neutral aspect sentiment
    (``asp_present_<asp> == 1`` and ``asp_mean_<asp> == 0.0``).
  * Learned imputation/scaling happens strictly inside ``sklearn.pipeline.Pipeline``
    within each training fold, never globally before cross-validation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.eda.loader import LoadedWorkspace

DEFAULT_FORBIDDEN_FEATURES: frozenset[str] = frozenset(
    {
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
        "rating_pos_zscore",
        "rating_pos_percentile",
        "rating_pos_rank",
        "rating_above_median",
        "market_value_eur",
        "market_value_m",
        "value_pos_percentile",
        "value_percentile",
        "price_quartile",
        "undervalued_flag",
        "hidden_gem_flag",
        "overhyped_flag",
        "candidate_initial",
        "player_id",
        "fotmob_id",
        "name_canonical",
        "name_aliases",
        "club",
        "position",
        "position_group",
        "league",
        "season",
        "nationality",
        "birth_date",
        "minutes",
        "age_years",
        "market_value_date",
        "in_text_sample",
        "stratum",
        "text_quality_score",
        "text_quality_raw",
        "text_quality_percentile",
        "score_ci_low",
        "score_ci_high",
        "n_eff",
        "buzz_percentile",
        "buzz_censored",
        "evidence_level",
        "top_aspects",
        "matched_aspects",
        "dominant_sentiment",
        "mean_engagement",
    }
)

METADATA_COLUMNS: tuple[str, ...] = (
    "player_id",
    "name_canonical",
    "club",
    "position_group",
    "evidence_level",
    "price_quartile",
    "market_value_m",
    "avg_rating",
    "rating_pos_zscore",
    "text_quality_score",
    "top_aspects",
)

VOLUME_SOURCE_FEATURES: tuple[str, ...] = (
    "n_texts",
    "total_sentences",
    "youtube_share",
    "sentences_per_comment",
)

SENTIMENT_SUMMARY_FEATURES: tuple[str, ...] = (
    "dominant_sentiment_positive",
    "player_aspect_weighted_mean",
    "aspect_pos_ratio",
    "aspect_neu_ratio",
    "aspect_neg_ratio",
    "n_aspects_covered",
    "aspect_mention_rate",
    "aspect_avg_word_count",
)

TOP_COVERAGE_ASPECTS: tuple[str, ...] = (
    "finishing",
    "passing",
    "positioning",
    "mentality",
)


@dataclass(frozen=True)
class ClassificationDataset:
    """Prepared player-level classification bundle with explicit audit metadata."""

    full_frame: pd.DataFrame
    X: pd.DataFrame
    y: pd.Series
    meta: pd.DataFrame
    feature_columns: list[str]
    feature_sets: dict[str, list[str]]
    excluded_counts: dict[str, int]
    aspect_missing_vs_neutral_audit: dict[str, dict[str, int]]


def get_forbidden_features(cfg: dict[str, Any]) -> set[str]:
    """Union of default and config-specified forbidden predictor columns."""
    configured = set(cfg.get("classification", {}).get("forbidden_features", []))
    return set(DEFAULT_FORBIDDEN_FEATURES) | configured


def assert_no_forbidden_features(feature_columns: list[str], cfg: dict[str, Any]) -> None:
    """Fail loudly if any target, price, rating, identity, or leaky column enters X."""
    forbidden = get_forbidden_features(cfg)
    violations = sorted(set(feature_columns) & forbidden)
    if violations:
        raise ValueError(
            f"Data leakage / forbidden feature violation in classification X: {violations}"
        )


def build_classification_dataset(
    ws: LoadedWorkspace,
    *,
    min_texts: int | None = None,
) -> ClassificationDataset:
    """Construct the leakage-free player-level dataset for `rating_above_median` classification."""
    cfg = ws.cfg
    cls_cfg = cfg.get("classification", {})
    target_col = str(cls_cfg.get("target_column", "rating_above_median"))
    threshold_texts = int(
        min_texts if min_texts is not None else cls_cfg.get("min_texts", cfg["scoring"]["min_texts"])
    )
    aspects = list(cfg["nlp"]["aspects"].keys())

    df = ws.players_master.copy()
    n_total = len(df)
    has_rating = df[target_col].notna()
    has_min_texts = df["n_texts"].fillna(0) >= threshold_texts

    n_missing_rating = int((~has_rating).sum())
    n_below_min_texts = int((~has_min_texts).sum())
    n_both_excluded = int((~has_rating & ~has_min_texts).sum())

    eligible = df[has_rating & has_min_texts].copy().sort_values("player_id").reset_index(drop=True)
    if eligible.empty:
        raise ValueError("No eligible players found after filtering missing ratings and min_texts")

    # Assemble clean, non-redundant text-only features.
    # If full processed parquets provided exact all-sentence stats, include them cleanly too.
    sentiment_cols = list(SENTIMENT_SUMMARY_FEATURES)
    if ws.mode == "processed_parquet":
        for extra in (
            "all_sent_mean",
            "all_sent_std",
            "all_pos_ratio",
            "all_neu_ratio",
            "all_neg_ratio",
            "all_avg_word_count",
        ):
            if extra in eligible.columns:
                sentiment_cols.append(extra)

    aspect_present_cols = [f"asp_present_{asp}" for asp in aspects]
    aspect_mean_cols = [f"asp_mean_{asp}" for asp in aspects]
    aspect_share_cols = [f"asp_share_{asp}" for asp in aspects]

    all_text_features = (
        sentiment_cols
        + aspect_present_cols
        + aspect_mean_cols
        + aspect_share_cols
        + list(VOLUME_SOURCE_FEATURES)
    )
    pure_sentiment_aspect_features = (
        sentiment_cols + aspect_present_cols + aspect_mean_cols + aspect_share_cols
    )
    compact_features = (
        list(SENTIMENT_SUMMARY_FEATURES[:6])
        + [f"asp_present_{asp}" for asp in TOP_COVERAGE_ASPECTS if asp in aspects]
        + [f"asp_mean_{asp}" for asp in TOP_COVERAGE_ASPECTS if asp in aspects]
        + [f"asp_share_{asp}" for asp in TOP_COVERAGE_ASPECTS if asp in aspects]
        + ["n_texts", "youtube_share"]
    )

    feature_sets = {
        "all_text_features": all_text_features,
        "pure_sentiment_aspect": pure_sentiment_aspect_features,
        "compact_top_aspects": compact_features,
    }

    for set_name, cols in feature_sets.items():
        missing_cols = [c for c in cols if c not in eligible.columns]
        if missing_cols:
            raise ValueError(f"Feature set '{set_name}' missing columns: {missing_cols}")
        assert_no_forbidden_features(cols, cfg)

    X = eligible[all_text_features].apply(pd.to_numeric, errors="coerce").copy()
    y = eligible[target_col].astype(bool).astype(int)
    y.name = target_col

    meta_cols = [c for c in METADATA_COLUMNS if c in eligible.columns]
    meta = eligible[meta_cols].copy()

    # Audit explicit distinction between missing aspect evidence (NaN) vs neutral sentiment (0.0).
    aspect_audit: dict[str, dict[str, int]] = {}
    for asp in aspects:
        pres = eligible[f"asp_present_{asp}"].astype(int)
        means = eligible[f"asp_mean_{asp}"]
        n_no_evidence = int((pres == 0).sum())
        n_nan_when_absent = int(((pres == 0) & means.isna()).sum())
        n_neutral_zero_with_evidence = int(((pres == 1) & (means == 0.0)).sum())
        if n_no_evidence != n_nan_when_absent:
            raise ValueError(
                f"Aspect '{asp}' violates missing-vs-neutral contract: "
                f"{n_no_evidence} absent rows but {n_nan_when_absent} NaN means"
            )
        aspect_audit[asp] = {
            "observed_players": int((pres == 1).sum()),
            "no_evidence_players_nan": n_no_evidence,
            "neutral_zero_with_evidence": n_neutral_zero_with_evidence,
        }

    # Build clean exportable dataset (identifiers + text-only features + target).
    export_cols = ["player_id", "name_canonical", "club", "position_group", "evidence_level"] + all_text_features
    full_frame = eligible[export_cols].copy()
    full_frame[target_col] = y

    excluded_counts = {
        "total_locked_sample": n_total,
        "excluded_missing_rating_na": n_missing_rating,
        "excluded_below_min_texts": n_below_min_texts,
        "excluded_both_na_and_below_min_texts": n_both_excluded,
        "eligible_final_n": int(len(eligible)),
        "positive_above_median_n": int((y == 1).sum()),
        "negative_at_or_below_median_n": int((y == 0).sum()),
    }

    return ClassificationDataset(
        full_frame=full_frame,
        X=X,
        y=y,
        meta=meta,
        feature_columns=all_text_features,
        feature_sets=feature_sets,
        excluded_counts=excluded_counts,
        aspect_missing_vs_neutral_audit=aspect_audit,
    )
