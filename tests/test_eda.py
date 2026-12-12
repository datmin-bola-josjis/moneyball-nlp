"""Automated tests for CRISP-DM Data Understanding & EDA (src/eda/)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.eda.analyze import detect_outliers, run_eda_analytics, target_class_distribution
from src.eda.loader import load_workspace
from src.eda.run import run_eda_pipeline


def test_load_workspace_offline_snapshot_integrity() -> None:
    ws = load_workspace(prefer_snapshot=True)
    assert ws.mode == "dashboard_snapshot"
    assert len(ws.players_master) == 70
    assert ws.players_master["player_id"].is_unique

    checks = ws.consistency_audit["integrity_checks"]
    assert checks["player_id_set_identical"] is True
    assert all(checks["column_exact_matches"].values())
    assert checks["aspect_totals_reconciled"] is True
    assert checks["sentence_totals_reconciled"] is True
    assert checks["aspect_sentences_100pct_complete"] is True


def test_units_comment_vs_sentence_remain_distinct() -> None:
    ws = load_workspace(prefer_snapshot=True)
    units = ws.consistency_audit["units"]
    assert units["players"] == 70
    assert units["comments_n_texts_sum"] == 4334
    assert units["sentences_total"] == 4132
    assert units["sentences_reddit"] + units["sentences_youtube"] == units["sentences_total"]
    assert units["aspect_bearing_sentences"] == 560
    assert units["aspect_mentions_total"] == 657
    assert units["comments_n_texts_sum"] != units["sentences_total"]


def test_missing_ratings_are_never_imputed_to_false() -> None:
    ws = load_workspace(prefer_snapshot=True)
    df = ws.players_master
    assert int(df["rating_above_median"].isna().sum()) == 10
    assert int(df["rating_pos_zscore"].isna().sum()) == 10
    assert (df["rating_above_median"].isna() == df["rating_pos_zscore"].isna()).all()


def test_target_distribution_and_outliers_logic() -> None:
    ws = load_workspace(prefer_snapshot=True)
    dist = target_class_distribution(ws.players_master, min_texts=10, sufficient_texts=30)
    elig_row = dist[dist["cohort"] == "classification_eligible_n>=10"].iloc[0]
    assert int(elig_row["n_total"]) == 55
    assert int(elig_row["n_positive_above_median"]) == 23
    assert int(elig_row["n_negative_at_or_below_median"]) == 32
    assert int(elig_row["n_missing_na"]) == 0

    outliers = detect_outliers(ws.players_master, ["market_value_m", "rating_pos_zscore"])
    assert len(outliers) == 2
    assert (outliers["n_valid"] > 0).all()


def test_eda_pipeline_writes_tables_json_and_figures(tmp_path: Path) -> None:
    res = run_eda_pipeline(
        output_dir=tmp_path / "eda",
        figures_dir=tmp_path / "figures",
        prefer_snapshot=True,
    )
    assert len(res["csvs"]) >= 20
    expected_figs = 9 if res["workspace"].metrics_df is not None else 8
    assert len(res["figures"]) == expected_figs
    for p in res["figures"]:
        assert p.exists() and p.stat().st_size > 1000

    summary = json.loads(res["summary_path"].read_text(encoding="utf-8"))
    assert "Bournemouth" in summary["missing_clubs_in_sample"]
    assert summary["most_informative_aspect"]["aspect"] == "passing"
    assert sum(summary["quadrant_counts"].values()) == 55


def test_load_workspace_processed_parquet_mode(tmp_path: Path) -> None:
    """Verify loader seamlessly switches to processed_parquet mode when Stage C-E files exist."""
    proc = tmp_path / "processed"
    proc.mkdir()

    sample = pd.DataFrame(
        [
            {
                "player_id": "fotmob_1",
                "fotmob_id": 1,
                "name_canonical": "Player One",
                "name_aliases": ["Player One"],
                "position": "Central Midfielder",
                "position_group": "MID",
                "club": "Arsenal",
                "league": "Premier League",
                "season": "2025/26",
                "nationality": "England",
                "birth_date": "2000-01-01",
                "minutes": 2000,
                "market_value_eur": 20_000_000.0,
                "market_value_date": "2026-05-01",
                "in_text_sample": True,
                "price_quartile": "Q2",
                "stratum": "MID_Q2",
            },
            {
                "player_id": "fotmob_2",
                "fotmob_id": 2,
                "name_canonical": "Player Two",
                "name_aliases": ["Player Two"],
                "position": "Center Back",
                "position_group": "DEF",
                "club": "Chelsea",
                "league": "Premier League",
                "season": "2025/26",
                "nationality": "France",
                "birth_date": "1998-05-01",
                "minutes": 1800,
                "market_value_eur": 35_000_000.0,
                "market_value_date": "2026-05-01",
                "in_text_sample": True,
                "price_quartile": "Q3",
                "stratum": "DEF_Q3",
            },
        ]
    )
    sample.to_parquet(proc / "text_sample.parquet", index=False)

    summary = pd.DataFrame(
        [
            {
                "player_id": "fotmob_1",
                "name_canonical": "Player One",
                "club": "Arsenal",
                "position_group": "MID",
                "season": "2025/26",
                "price_quartile": "Q2",
                "evidence_level": "bukti cukup",
                "dominant_sentiment": "positive",
                "top_aspects": "passing(+0.50, n=2)",
                "rating_above_median": pd.NA,
                "undervalued_flag": False,
                "hidden_gem_flag": False,
                "overhyped_flag": False,
                "n_texts": 35,
                "text_quality_score": 0.35,
                "buzz_percentile": np.nan,
                "market_value_eur": 20_000_000.0,
                "value_pos_percentile": 35.0,
                "rating_pos_zscore": np.nan,
            },
            {
                "player_id": "fotmob_2",
                "name_canonical": "Player Two",
                "club": "Chelsea",
                "position_group": "DEF",
                "season": "2025/26",
                "price_quartile": "Q3",
                "evidence_level": "bukti terbatas",
                "dominant_sentiment": "neutral",
                "top_aspects": "general",
                "rating_above_median": True,
                "undervalued_flag": False,
                "hidden_gem_flag": False,
                "overhyped_flag": False,
                "n_texts": 15,
                "text_quality_score": 0.10,
                "buzz_percentile": np.nan,
                "market_value_eur": 35_000_000.0,
                "value_pos_percentile": 60.0,
                "rating_pos_zscore": 0.75,
            },
        ]
    )
    summary["rating_above_median"] = summary["rating_above_median"].astype("boolean")
    summary.to_parquet(proc / "player_summary.parquet", index=False)

    analysis = pd.DataFrame(
        [
            {
                "text_id": "t1",
                "player_id": "fotmob_1",
                "source": "reddit_arctic",
                "source_group": "reddit",
                "unit_type": "sentence",
                "text_clean": "Great passing vision throughout the match",
                "matched_alias": "Player One",
                "sentiment_label": "positive",
                "sentiment_score": 0.6,
                "aspect": "passing",
                "aspect_sentiment": 0.6,
                "is_aspect_bearing": True,
            },
            {
                "text_id": "t2",
                "player_id": "fotmob_2",
                "source": "youtube",
                "source_group": "youtube",
                "unit_type": "sentence",
                "text_clean": "Solid performance from him in defence",
                "matched_alias": "Player Two",
                "sentiment_label": "neutral",
                "sentiment_score": 0.0,
                "aspect": None,
                "aspect_sentiment": np.nan,
                "is_aspect_bearing": False,
            },
        ]
    )
    analysis.to_parquet(proc / "text_analysis.parquet", index=False)
    analysis[["text_id", "player_id", "source", "unit_type", "text_clean"]].to_parquet(
        proc / "texts_linked.parquet", index=False
    )

    ws = load_workspace(processed_dir=proc, interim_dir=tmp_path, reports_dir=tmp_path)
    assert ws.mode == "processed_parquet"
    assert len(ws.players_master) == 2
    assert pd.isna(ws.players_master.loc[ws.players_master["player_id"] == "fotmob_1", "rating_above_median"].iloc[0])
    assert "all_sent_mean" in ws.players_master.columns
    eda = run_eda_analytics(ws)
    assert not eda["schema_profile"].empty


def test_processed_parquet_full_population_and_live_labels() -> None:
    """When full team parquets are present locally, verify 340-player EDA and live 136/136 eval."""
    from src.config import ROOT

    needed = [
        ROOT / "data/processed/metrics_numeric.parquet",
        ROOT / "data/processed/texts_deduped.parquet",
        ROOT / "data/processed/texts_linked.parquet",
        ROOT / "data/processed/text_analysis.parquet",
        ROOT / "data/processed/player_summary.parquet",
    ]
    if not all(p.exists() for p in needed):
        pytest.skip("Optional gitignored team processed parquets absent on clean clone")

    ws = load_workspace(prefer_snapshot=False)
    assert ws.mode == "processed_parquet"
    assert ws.metrics_df is not None and len(ws.metrics_df) == 340
    assert ws.population_df is not None and len(ws.population_df) == 340
    assert ws.consistency_audit["units"]["comments_n_texts_sum"] == 4334
    assert ws.players_master.loc[ws.players_master["undervalued_flag"], "name_canonical"].tolist() == [
        "Rodrigo Bentancur"
    ]
    assert ws.corpus_meta["manual_eval"]["entity_linking_precision"] == pytest.approx(0.98, abs=1e-4)
    assert ws.corpus_meta["manual_eval"]["vader_accuracy"] == pytest.approx(0.5204, abs=1e-3)

    eda = run_eda_analytics(ws)
    assert not eda["dataset_inventory"].empty
    assert not eda["population_representativeness"].empty
    assert eda["population_representativeness"]["representative_at_05"].all()
    assert not eda["population_correlations"].empty
