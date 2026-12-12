"""Automated tests for leakage-free supervised classification (src/ml/)."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score

from src.eda.loader import load_workspace
from src.ml.classify import (
    build_five_track_evaluation_summary,
    build_model_specs,
    build_oof_and_error_tables,
    evaluate_models_nested_cv,
    fit_reusable_pipelines,
)
from src.ml.features import (
    assert_no_forbidden_features,
    build_classification_dataset,
    get_forbidden_features,
)


def test_classification_dataset_cohort_and_no_na_imputation() -> None:
    ws = load_workspace(prefer_snapshot=True)
    ds = build_classification_dataset(ws, min_texts=10)

    assert ds.excluded_counts["total_locked_sample"] == 70
    assert ds.excluded_counts["excluded_missing_rating_na"] == 10
    assert ds.excluded_counts["excluded_below_min_texts"] == 6
    assert ds.excluded_counts["eligible_final_n"] == 55
    assert ds.excluded_counts["positive_above_median_n"] == 23
    assert ds.excluded_counts["negative_at_or_below_median_n"] == 32
    assert len(ds.X) == len(ds.y) == 55
    assert set(ds.y.unique()) == {0, 1}
    assert (ds.full_frame["n_texts"] >= 10).all()
    assert ds.full_frame["player_id"].is_unique


def test_forbidden_features_and_tqs_leakage_guard() -> None:
    ws = load_workspace(prefer_snapshot=True)
    ds = build_classification_dataset(ws, min_texts=10)
    forbidden = get_forbidden_features(ws.cfg)

    for fset_name, cols in ds.feature_sets.items():
        assert not (set(cols) & forbidden), f"{fset_name} contains forbidden feature"
        assert "text_quality_score" not in cols
        assert "rating_pos_zscore" not in cols
        assert "market_value_eur" not in cols
        assert "undervalued_flag" not in cols

    for leaky_col in (
        "rating_pos_zscore",
        "rating_above_median",
        "market_value_eur",
        "value_pos_percentile",
        "undervalued_flag",
        "hidden_gem_flag",
        "overhyped_flag",
        "player_id",
        "text_quality_score",
    ):
        with pytest.raises(ValueError, match="forbidden feature"):
            assert_no_forbidden_features(["n_texts", leaky_col], ws.cfg)


def test_missing_aspect_evidence_distinct_from_neutral_sentiment() -> None:
    ws = load_workspace(prefer_snapshot=True)
    ds = build_classification_dataset(ws, min_texts=10)

    total_neutral_with_evidence = 0
    for asp, stats in ds.aspect_missing_vs_neutral_audit.items():
        pres = ds.X[f"asp_present_{asp}"]
        means = ds.X[f"asp_mean_{asp}"]
        # Every absent aspect MUST be NaN (never silently zeroed).
        assert means[pres == 0].isna().all()
        # Every present aspect MUST be finite (including real 0.0 neutral observations).
        assert means[pres == 1].notna().all()
        total_neutral_with_evidence += stats["neutral_zero_with_evidence"]

    # Real dataset empirically contains genuine neutral (0.0) aspect observations with evidence.
    assert total_neutral_with_evidence > 0


def test_nested_cv_shared_folds_valid_metrics_and_pipeline_isolation() -> None:
    ws = load_workspace(prefer_snapshot=True)
    ds = build_classification_dataset(ws, min_texts=10)
    seed = int(ws.cfg["text_sample"]["random_seed"])

    # Every model pipeline must hold its own imputer inside sklearn.pipeline.Pipeline.
    for spec in build_model_specs(seed):
        assert "imputer" in spec["pipeline"].named_steps
        if spec["key"] in {"logistic_regression", "logistic_regression_selected", "linear_svm"}:
            assert "scaler" in spec["pipeline"].named_steps
        if spec["key"] == "logistic_regression_selected":
            assert "selector" in spec["pipeline"].named_steps

    res = evaluate_models_nested_cv(
        ds.X,
        ds.y,
        seed=seed,
        n_splits=5,
        inner_splits=3,
        compute_importance=False,
    )

    # All models must share the EXACT same outer fold assignments.
    fold_arrays = [pack["fold"] for pack in res["oof"].values()]
    for arr in fold_arrays[1:]:
        assert np.array_equal(fold_arrays[0], arr)

    # Metrics must reconcile exactly with sklearn.metrics on OOF predictions.
    y_true = ds.y.to_numpy(dtype=int)
    for row in res["comparison"].itertuples():
        oof_pred = res["oof"][row.model]["pred"]
        assert row.oof_macro_f1 == pytest.approx(
            f1_score(y_true, oof_pred, average="macro", zero_division=0), abs=1e-4
        )
        assert row.oof_accuracy == pytest.approx(accuracy_score(y_true, oof_pred), abs=1e-4)
        assert row.oof_precision_pos == pytest.approx(
            precision_score(y_true, oof_pred, pos_label=1, zero_division=0), abs=1e-4
        )
        assert row.oof_recall_pos == pytest.approx(
            recall_score(y_true, oof_pred, pos_label=1, zero_division=0), abs=1e-4
        )
        assert row.oof_f1_pos == pytest.approx(
            f1_score(y_true, oof_pred, pos_label=1, zero_division=0), abs=1e-4
        )

    for cm_row in res["confusion_matrices"].itertuples():
        assert cm_row.tn + cm_row.fp + cm_row.fn + cm_row.tp == len(y_true)
        tn, fp, fn, tp = confusion_matrix(y_true, res["oof"][cm_row.model]["pred"], labels=[0, 1]).ravel()
        assert (cm_row.tn, cm_row.fp, cm_row.fn, cm_row.tp) == (tn, fp, fn, tp)

    oof_df, errors_df = build_oof_and_error_tables(ds, res)
    assert len(oof_df) == len(y_true)
    best_cm = res["confusion_matrices"][res["confusion_matrices"]["model"] == res["best_model_key"]].iloc[0]
    assert len(errors_df) == int(best_cm["fp"] + best_cm["fn"])


def test_reusable_pipeline_joblib_roundtrip_and_five_tracks(tmp_path: Path) -> None:
    ws = load_workspace(prefer_snapshot=True)
    ds = build_classification_dataset(ws, min_texts=10)
    seed = int(ws.cfg["text_sample"]["random_seed"])

    res = evaluate_models_nested_cv(
        ds.X,
        ds.y,
        seed=seed,
        n_splits=5,
        inner_splits=3,
        compute_importance=False,
    )
    pipes = fit_reusable_pipelines(ds, res["chosen_params_by_model"], seed=seed)
    best = pipes[res["best_model_key"]]

    out_path = tmp_path / "best_pipe.joblib"
    joblib.dump(best, out_path)
    reloaded = joblib.load(out_path)
    assert np.array_equal(best.predict(ds.X), reloaded.predict(ds.X))

    empty_abl = res["comparison"].assign(
        experiment_type="feature_ablation",
        feature_set="pure_sentiment_aspect",
        cohort_label="test",
    )
    tracks = build_five_track_evaluation_summary(ws, ds, res, empty_abl)
    assert set(tracks.keys()) >= {
        "track_1_retrieval_relevance",
        "track_2_entity_linking",
        "track_3_vader_sentiment",
        "track_4_supervised_classification",
        "track_5_undervalued_candidate_validation",
    }
    assert tracks["track_1_retrieval_relevance"]["human_labels_completed"] == 0
    assert tracks["track_2_entity_linking"]["precision"] == pytest.approx(0.98)
    assert tracks["track_3_vader_sentiment"]["accuracy"] == pytest.approx(0.52)
    assert tracks["track_4_supervised_classification"]["text_quality_score_excluded_for_leakage_safety"] is True


def test_processed_parquet_features_and_numeric_validator_guard() -> None:
    """When full processed parquets are present, verify full-sentence features and strict validator ban."""
    from src.config import ROOT

    if not (ROOT / "data/processed/metrics_numeric.parquet").exists() or not (
        ROOT / "data/processed/text_analysis.parquet"
    ).exists():
        pytest.skip("Optional gitignored team processed parquets absent on clean clone")

    ws = load_workspace(prefer_snapshot=False)
    ds = build_classification_dataset(ws, min_texts=10)
    assert ds.excluded_counts["eligible_final_n"] == 55
    assert ds.excluded_counts["positive_above_median_n"] == 23
    assert ds.excluded_counts["negative_at_or_below_median_n"] == 32
    for expected in ("all_sent_mean", "all_sent_std", "all_pos_ratio", "all_neg_ratio", "all_avg_word_count"):
        assert expected in ds.feature_columns

    for forbidden_validator in ("avg_rating", "goals", "xg_per90", "xa_per90", "tackles_per90", "saves_per90", "n_eff"):
        assert forbidden_validator not in ds.feature_columns
        with pytest.raises(ValueError, match="forbidden feature"):
            assert_no_forbidden_features(["all_sent_mean", forbidden_validator], ws.cfg)


def test_bootstrap_ci_and_selectkbest_small_feature_clipping() -> None:
    ws = load_workspace(prefer_snapshot=True)
    ds = build_classification_dataset(ws, min_texts=10)
    seed = int(ws.cfg["text_sample"]["random_seed"])
    small_cols = ds.feature_sets["compact_top_aspects"][:10]

    res = evaluate_models_nested_cv(
        ds.X[small_cols],
        ds.y,
        seed=seed,
        n_splits=5,
        inner_splits=3,
        compute_importance=False,
    )
    comp = res["comparison"]
    assert "logistic_regression_selected" in set(comp["model"])
    for row in comp.itertuples():
        assert row.oof_macro_f1_ci_low <= row.oof_macro_f1 <= row.oof_macro_f1_ci_high
        if not row.is_baseline:
            assert 0.0 <= row.p_vs_dummy_stratified <= 1.0
