"""Tests for Stage F figures, dynamic CRISP-DM report, and dashboard payload."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.viz.report import (
    build_dashboard_payload,
    evidence_distribution,
    render_crispdm_report,
    scatter,
    shortlist_markdown,
)

CFG = {
    "population": {"position_groups": ["GK", "DEF", "MID", "FWD"]},
    "text_sample": {"random_seed": 20252026},
    "scoring": {"confidence_shrinkage_k": 10},
    "thresholds": {"text_quality_percentile": 75, "market_value_percentile": 40},
    "nlp": {"aspects": {"finishing": ["finish"], "passing": ["pass"]}},
}


def _sample_frames():
    summary = pd.DataFrame([
        {
            "player_id": "p1", "name_canonical": "Alpha", "club": "Arsenal", "position_group": "DEF",
            "season": "2025/26", "price_quartile": "Q1", "evidence_level": "bukti cukup",
            "dominant_sentiment": "positive", "top_aspects": "passing", "rating_above_median": False,
            "undervalued_flag": False, "hidden_gem_flag": False, "overhyped_flag": False,
            "n_texts": 40, "text_quality_score": 0.25, "buzz_percentile": np.nan,
            "market_value_eur": 5_000_000.0, "value_pos_percentile": 20.0, "rating_pos_zscore": -0.5,
        },
        {
            "player_id": "p2", "name_canonical": "Beta", "club": "Chelsea", "position_group": "GK",
            "season": "2025/26", "price_quartile": "Q4", "evidence_level": "bukti tidak cukup",
            "dominant_sentiment": "neutral", "top_aspects": "general", "rating_above_median": pd.NA,
            "undervalued_flag": False, "hidden_gem_flag": False, "overhyped_flag": False,
            "n_texts": 3, "text_quality_score": np.nan, "buzz_percentile": np.nan,
            "market_value_eur": 25_000_000.0, "value_pos_percentile": 80.0, "rating_pos_zscore": np.nan,
        },
    ])
    analysis = pd.DataFrame([
        {
            "text_id": "t1", "player_id": "p1", "source": "reddit_arctic", "source_group": "reddit",
            "unit_type": "sentence", "text_clean": "Alpha passed well", "matched_alias": "Alpha",
            "sentiment_label": "positive", "sentiment_score": 0.5, "aspect": "passing",
            "aspect_sentiment": 0.5, "is_aspect_bearing": True,
        }
    ])
    candidates = pd.DataFrame([
        {
            "name_canonical": "Alpha", "club": "Arsenal", "position_group": "DEF",
            "text_quality_score": 0.25, "score_ci_low": 0.15, "score_ci_high": 0.35,
            "market_value_eur": 5_000_000.0, "rating_pos_zscore": -0.5,
            "validasi_rating": "di bawah median", "top_aspects": "passing",
            "n_texts": 40, "evidence_level": "cukup",
        }
    ])
    return summary, analysis, candidates


def test_crispdm_report_uses_dynamic_counts_and_safe_claim_language():
    summary, analysis, candidates = _sample_frames()
    md = render_crispdm_report(summary, analysis, candidates, CFG)
    assert "Alpha" in md
    assert "membuktikan" not in md.lower()
    assert "terbukti" not in md.lower()
    assert "**1** kalimat unik" in md


def test_dashboard_payload_handles_null_buzz_and_excludes_thin_evidence():
    summary, analysis, _ = _sample_frames()
    payload = build_dashboard_payload(summary, analysis, CFG)
    assert payload["meta"]["sample_players"] == 2
    assert payload["players"][0]["buzz_percentile"] is None
    assert payload["players"][1]["text_quality_score"] is None


def test_figures_and_shortlist_write_outputs(tmp_path: Path):
    summary, analysis, candidates = _sample_frames()
    assert scatter(summary, tmp_path / "scatter.png") == 1
    assert (tmp_path / "scatter.png").exists()
    ev_path = evidence_distribution(summary, tmp_path / "ev.png", ["GK", "DEF", "MID", "FWD"])
    assert ev_path.exists()
    assert "Alpha" in shortlist_markdown(candidates)


def test_dashboard_assets_separate_comment_sentence_units_and_include_edaml_tab():
    from src.viz.dashboard_assets import DASHBOARD_HTML, DASHBOARD_JS

    assert 'id="panel-edaml"' in DASHBOARD_HTML
    assert "(&lt; 10 komentar)" in DASHBOARD_HTML
    assert "text_analysis</code> 14,3%" in DASHBOARD_HTML
    assert "komentar · kalimat:" in DASHBOARD_JS
    assert "eda_ml_summary.json" in DASHBOARD_JS
    assert "fallback-fig" in DASHBOARD_JS


def test_unified_crispdm_report_includes_eda_and_ml_sections() -> None:
    summary, analysis, candidates = _sample_frames()
    ml_comp = pd.DataFrame([
        {
            "model_label": "Logistic Regression (L2 + SelectKBest)",
            "oof_macro_f1": 0.78,
            "oof_macro_f1_ci_low": 0.65,
            "oof_macro_f1_ci_high": 0.89,
            "p_vs_dummy_stratified": 0.002,
            "oof_accuracy": 0.78,
            "overfit_gap_macro_f1": 0.11,
        }
    ])
    md = render_crispdm_report(
        summary,
        analysis,
        candidates,
        CFG,
        eda_summary={"most_informative_aspect": {"aspect": "passing", "spearman_rho": 0.507}},
        ml_comparison=ml_comp,
    )
    assert "Klasifikasi Supervised" in md
    assert "Logistic Regression (L2 + SelectKBest)" in md
    assert "[0.650, 0.890]" in md
    assert "membuktikan" not in md.lower()
    assert "terbukti" not in md.lower()
