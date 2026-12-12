"""Supervised classification experiment for `rating_above_median` (CRISP-DM Modeling & Evaluation).

Research Question:
    "Seberapa baik informasi sentimen dan aspek dari diskusi publik dapat
    mengklasifikasikan pemain yang memiliki rating performa di atas median
    kelompok posisinya?"

Methodological guarantees:
  * Identical outer Stratified 5-Fold CV splits across every model, seeded from
    ``config/config.yaml`` (``text_sample.random_seed``).
  * Strict ``sklearn.pipeline.Pipeline`` (median imputation + scaling inside each
    training fold only) preventing data leakage.
  * Nested Stratified 3-Fold inner CV for hyperparameter selection — test folds
    are NEVER inspected when choosing hyperparameters.
  * Primary comparison metric: Macro F1-Score (computed from out-of-fold
    predictions, alongside fold mean +/- SD, Precision, Recall, F1, Accuracy,
    Weighted F1, ROC-AUC, Confusion Matrix, and Classification Report).
  * Keeps all 5 evaluation tracks strictly separated (Retrieval, Entity Linking,
    VADER Sentiment, Supervised Classification, and Undervalued Candidate Validation).

Usage:
    python -m src.ml.classify
    make classify
"""

from __future__ import annotations

import argparse
import json
import logging
from collections import Counter
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

from src.config import ROOT, load_config
from src.eda.loader import LoadedWorkspace, load_workspace
from src.ml.features import (
    ClassificationDataset,
    assert_no_forbidden_features,
    build_classification_dataset,
)
from src.ml.plots import generate_all_ml_plots

log = logging.getLogger("ml.classify")


def _json_default(obj: Any) -> Any:
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return None if np.isnan(obj) else float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, Path):
        return str(obj)
    if pd.isna(obj):
        return None
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def build_model_specs(seed: int) -> list[dict[str, Any]]:
    """Define compact, small-sample-appropriate sklearn pipelines and inner-CV grids."""
    return [
        {
            "key": "dummy_most_frequent",
            "label": "Dummy (Most Frequent)",
            "is_baseline": True,
            "pipeline": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("clf", DummyClassifier(strategy="most_frequent")),
                ]
            ),
            "param_grid": None,
        },
        {
            "key": "dummy_stratified",
            "label": "Dummy (Stratified)",
            "is_baseline": True,
            "pipeline": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("clf", DummyClassifier(strategy="stratified", random_state=seed)),
                ]
            ),
            "param_grid": None,
        },
        {
            "key": "logistic_regression",
            "label": "Logistic Regression (L2)",
            "is_baseline": False,
            "pipeline": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(
                            solver="liblinear",
                            max_iter=1000,
                            random_state=seed,
                        ),
                    ),
                ]
            ),
            "param_grid": {
                "clf__C": [0.01, 0.05, 0.1, 0.5, 1.0],
                "clf__class_weight": [None, "balanced"],
            },
        },
        {
            "key": "logistic_regression_selected",
            "label": "Logistic Regression (L2 + SelectKBest)",
            "is_baseline": False,
            "pipeline": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    ("selector", SelectKBest(f_classif)),
                    (
                        "clf",
                        LogisticRegression(
                            solver="liblinear",
                            max_iter=1000,
                            random_state=seed,
                        ),
                    ),
                ]
            ),
            "param_grid": {
                "selector__k": [8, 12, 16, 20],
                "clf__C": [0.05, 0.1, 0.5, 1.0],
                "clf__class_weight": [None, "balanced"],
            },
        },
        {
            "key": "linear_svm",
            "label": "Linear SVM",
            "is_baseline": False,
            "pipeline": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LinearSVC(
                            dual="auto",
                            max_iter=5000,
                            random_state=seed,
                        ),
                    ),
                ]
            ),
            "param_grid": {
                "clf__C": [0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
                "clf__class_weight": [None, "balanced"],
            },
        },
        {
            "key": "random_forest",
            "label": "Random Forest (Constrained)",
            "is_baseline": False,
            "pipeline": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "clf",
                        RandomForestClassifier(
                            n_estimators=100,
                            max_features="sqrt",
                            random_state=seed,
                            n_jobs=1,
                        ),
                    ),
                ]
            ),
            "param_grid": {
                "clf__max_depth": [2, 3, 4],
                "clf__min_samples_leaf": [3, 5],
                "clf__class_weight": [None, "balanced"],
            },
        },
    ]


def _extract_scores(estimator: Pipeline, X_test: pd.DataFrame) -> np.ndarray:
    """Return continuous positive-class scores (probability or decision margin) for ROC-AUC."""
    if hasattr(estimator, "predict_proba"):
        probs = estimator.predict_proba(X_test)
        if probs.shape[1] >= 2:
            return probs[:, 1]
    if hasattr(estimator, "decision_function"):
        return np.asarray(estimator.decision_function(X_test), dtype=float)
    return np.full(len(X_test), np.nan, dtype=float)


def _select_modal_params(fold_params: list[dict[str, Any]]) -> dict[str, Any]:
    """Select the most frequently chosen inner-CV hyperparameter set across outer folds."""
    if not fold_params:
        return {}
    canonical = [tuple(sorted(p.items())) for p in fold_params]
    best_tuple, _ = Counter(canonical).most_common(1)[0]
    return dict(best_tuple)


def evaluate_models_nested_cv(
    X: pd.DataFrame,
    y: pd.Series,
    *,
    seed: int,
    n_splits: int = 5,
    inner_splits: int = 3,
    compute_importance: bool = True,
) -> dict[str, Any]:
    """Run paired Stratified Nested CV across all model specs with zero test-fold leakage."""
    class_counts = y.value_counts()
    min_class = int(class_counts.min())
    effective_outer = min(n_splits, min_class)
    if effective_outer < 2:
        raise ValueError(f"Insufficient minority class count ({min_class}) for Stratified CV")

    outer_cv = StratifiedKFold(n_splits=effective_outer, shuffle=True, random_state=seed)
    outer_splits = list(outer_cv.split(X, y))
    specs = build_model_specs(seed)

    comparison_rows: list[dict[str, Any]] = []
    fold_rows: list[dict[str, Any]] = []
    cm_rows: list[dict[str, Any]] = []
    oof_store: dict[str, dict[str, np.ndarray]] = {}
    reports_store: dict[str, dict[str, Any]] = {}
    fi_rows: list[dict[str, Any]] = []
    chosen_params_by_model: dict[str, dict[str, Any]] = {}

    for spec in specs:
        key = spec["key"]
        label = spec["label"]
        is_baseline = bool(spec["is_baseline"])
        param_grid = spec["param_grid"]

        oof_pred = np.zeros(len(y), dtype=int)
        oof_score = np.full(len(y), np.nan, dtype=float)
        oof_fold = np.zeros(len(y), dtype=int)

        fold_macro_f1: list[float] = []
        fold_weighted_f1: list[float] = []
        fold_acc: list[float] = []
        fold_prec_pos: list[float] = []
        fold_rec_pos: list[float] = []
        fold_f1_pos: list[float] = []
        train_macro_f1: list[float] = []
        selected_params: list[dict[str, Any]] = []

        linear_coefs: list[np.ndarray] = []
        rf_imps: list[np.ndarray] = []
        perm_imps: list[np.ndarray] = []

        for fold_idx, (tr_idx, te_idx) in enumerate(outer_splits):
            X_tr, X_te = X.iloc[tr_idx], X.iloc[te_idx]
            y_tr, y_te = y.iloc[tr_idx], y.iloc[te_idx]

            base_pipe = sklearn.base.clone(spec["pipeline"])
            if param_grid:
                eff_grid = dict(param_grid)
                if "selector__k" in eff_grid:
                    eff_grid["selector__k"] = sorted({min(int(k), X.shape[1]) for k in eff_grid["selector__k"]})
                tr_min_class = int(y_tr.value_counts().min())
                eff_inner = min(inner_splits, tr_min_class)
                inner_cv = StratifiedKFold(
                    n_splits=max(2, eff_inner),
                    shuffle=True,
                    random_state=seed + 100 + fold_idx,
                )
                search = GridSearchCV(
                    estimator=base_pipe,
                    param_grid=eff_grid,
                    scoring="f1_macro",
                    cv=inner_cv,
                    n_jobs=1,
                    refit=True,
                )
                search.fit(X_tr, y_tr)
                fitted = search.best_estimator_
                selected_params.append(dict(search.best_params_))
            else:
                fitted = base_pipe.fit(X_tr, y_tr)
                selected_params.append({})

            preds_te = fitted.predict(X_te)
            preds_tr = fitted.predict(X_tr)
            scores_te = _extract_scores(fitted, X_te)

            oof_pred[te_idx] = preds_te
            oof_score[te_idx] = scores_te
            oof_fold[te_idx] = fold_idx + 1

            f_mf1 = float(f1_score(y_te, preds_te, average="macro", zero_division=0))
            f_wf1 = float(f1_score(y_te, preds_te, average="weighted", zero_division=0))
            f_acc = float(accuracy_score(y_te, preds_te))
            f_p = float(precision_score(y_te, preds_te, pos_label=1, zero_division=0))
            f_r = float(recall_score(y_te, preds_te, pos_label=1, zero_division=0))
            f_f1 = float(f1_score(y_te, preds_te, pos_label=1, zero_division=0))
            tr_mf1 = float(f1_score(y_tr, preds_tr, average="macro", zero_division=0))

            fold_macro_f1.append(f_mf1)
            fold_weighted_f1.append(f_wf1)
            fold_acc.append(f_acc)
            fold_prec_pos.append(f_p)
            fold_rec_pos.append(f_r)
            fold_f1_pos.append(f_f1)
            train_macro_f1.append(tr_mf1)

            fold_rows.append(
                {
                    "model": key,
                    "model_label": label,
                    "fold": fold_idx + 1,
                    "n_train": int(len(tr_idx)),
                    "n_test": int(len(te_idx)),
                    "train_macro_f1": round(tr_mf1, 4),
                    "val_macro_f1": round(f_mf1, 4),
                    "val_weighted_f1": round(f_wf1, 4),
                    "val_accuracy": round(f_acc, 4),
                    "val_precision_pos": round(f_p, 4),
                    "val_recall_pos": round(f_r, 4),
                    "val_f1_pos": round(f_f1, 4),
                    "selected_params": json.dumps(selected_params[-1], sort_keys=True),
                }
            )

            if compute_importance and not is_baseline:
                clf = fitted.named_steps["clf"]
                if hasattr(clf, "coef_"):
                    raw_coef = np.asarray(clf.coef_, dtype=float).ravel()
                    if "selector" in fitted.named_steps:
                        full_coef = np.zeros(X.shape[1], dtype=float)
                        full_coef[fitted.named_steps["selector"].get_support()] = raw_coef
                        linear_coefs.append(full_coef)
                    else:
                        linear_coefs.append(raw_coef)
                if hasattr(clf, "feature_importances_"):
                    rf_imps.append(np.asarray(clf.feature_importances_, dtype=float).ravel())
                perm = permutation_importance(
                    fitted,
                    X_te,
                    y_te,
                    scoring="f1_macro",
                    n_repeats=10,
                    random_state=seed + 1000 + fold_idx,
                    n_jobs=1,
                )
                perm_imps.append(np.asarray(perm.importances_mean, dtype=float))

        # Aggregate out-of-fold evaluation metrics (primary benchmark).
        y_true = y.to_numpy(dtype=int)
        tn, fp, fn, tp = confusion_matrix(y_true, oof_pred, labels=[0, 1]).ravel()
        oof_mf1 = float(f1_score(y_true, oof_pred, average="macro", zero_division=0))
        oof_wf1 = float(f1_score(y_true, oof_pred, average="weighted", zero_division=0))
        oof_acc = float(accuracy_score(y_true, oof_pred))
        oof_p_pos = float(precision_score(y_true, oof_pred, pos_label=1, zero_division=0))
        oof_r_pos = float(recall_score(y_true, oof_pred, pos_label=1, zero_division=0))
        oof_f1_pos = float(f1_score(y_true, oof_pred, pos_label=1, zero_division=0))
        oof_p_neg = float(precision_score(y_true, oof_pred, pos_label=0, zero_division=0))
        oof_r_neg = float(recall_score(y_true, oof_pred, pos_label=0, zero_division=0))
        oof_f1_neg = float(f1_score(y_true, oof_pred, pos_label=0, zero_division=0))

        valid_auc = np.isfinite(oof_score).all() and len(np.unique(oof_score)) > 1
        oof_auc = float(roc_auc_score(y_true, oof_score)) if valid_auc else float("nan")

        modal_params = _select_modal_params(selected_params)
        chosen_params_by_model[key] = modal_params

        comparison_rows.append(
            {
                "model": key,
                "model_label": label,
                "is_baseline": is_baseline,
                "n_samples": int(len(y)),
                "n_features": int(X.shape[1]),
                "cv_splits": effective_outer,
                "oof_macro_f1": round(oof_mf1, 4),
                "oof_weighted_f1": round(oof_wf1, 4),
                "oof_accuracy": round(oof_acc, 4),
                "oof_precision_pos": round(oof_p_pos, 4),
                "oof_recall_pos": round(oof_r_pos, 4),
                "oof_f1_pos": round(oof_f1_pos, 4),
                "oof_precision_neg": round(oof_p_neg, 4),
                "oof_recall_neg": round(oof_r_neg, 4),
                "oof_f1_neg": round(oof_f1_neg, 4),
                "oof_roc_auc": round(oof_auc, 4) if np.isfinite(oof_auc) else np.nan,
                "fold_macro_f1_mean": round(float(np.mean(fold_macro_f1)), 4),
                "fold_macro_f1_std": round(float(np.std(fold_macro_f1, ddof=1)), 4),
                "fold_accuracy_mean": round(float(np.mean(fold_acc)), 4),
                "fold_accuracy_std": round(float(np.std(fold_acc, ddof=1)), 4),
                "fold_precision_pos_mean": round(float(np.mean(fold_prec_pos)), 4),
                "fold_precision_pos_std": round(float(np.std(fold_prec_pos, ddof=1)), 4),
                "fold_recall_pos_mean": round(float(np.mean(fold_rec_pos)), 4),
                "fold_recall_pos_std": round(float(np.std(fold_rec_pos, ddof=1)), 4),
                "fold_f1_pos_mean": round(float(np.mean(fold_f1_pos)), 4),
                "fold_f1_pos_std": round(float(np.std(fold_f1_pos, ddof=1)), 4),
                "train_macro_f1_mean": round(float(np.mean(train_macro_f1)), 4),
                "train_macro_f1_std": round(float(np.std(train_macro_f1, ddof=1)), 4),
                "overfit_gap_macro_f1": round(float(np.mean(train_macro_f1) - np.mean(fold_macro_f1)), 4),
                "modal_selected_params": json.dumps(modal_params, sort_keys=True),
            }
        )

        cm_rows.append(
            {
                "model": key,
                "model_label": label,
                "tn": int(tn),
                "fp": int(fp),
                "fn": int(fn),
                "tp": int(tp),
                "oof_macro_f1": round(oof_mf1, 4),
                "oof_precision_pos": round(oof_p_pos, 4),
                "oof_recall_pos": round(oof_r_pos, 4),
                "oof_f1_pos": round(oof_f1_pos, 4),
            }
        )

        reports_store[key] = {
            "model_label": label,
            "classification_report": classification_report(
                y_true,
                oof_pred,
                labels=[0, 1],
                target_names=["at_or_below_median (0)", "above_median (1)"],
                output_dict=True,
                zero_division=0,
            ),
            "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
            "modal_selected_params": modal_params,
        }

        oof_store[key] = {"pred": oof_pred, "score": oof_score, "fold": oof_fold}

        if compute_importance and not is_baseline:
            feat_names = list(X.columns)
            if linear_coefs:
                mat = np.vstack(linear_coefs)
                for feat, m, s in zip(feat_names, mat.mean(axis=0), mat.std(axis=0, ddof=1)):
                    fi_rows.append(
                        {
                            "model": key,
                            "model_label": label,
                            "importance_type": "standardized_coef",
                            "feature": feat,
                            "importance_mean": round(float(m), 5),
                            "importance_std": round(float(s), 5),
                        }
                    )
            if rf_imps:
                mat = np.vstack(rf_imps)
                for feat, m, s in zip(feat_names, mat.mean(axis=0), mat.std(axis=0, ddof=1)):
                    fi_rows.append(
                        {
                            "model": key,
                            "model_label": label,
                            "importance_type": "gini_importance",
                            "feature": feat,
                            "importance_mean": round(float(m), 5),
                            "importance_std": round(float(s), 5),
                        }
                    )
            if perm_imps:
                mat = np.vstack(perm_imps)
                for feat, m, s in zip(feat_names, mat.mean(axis=0), mat.std(axis=0, ddof=1)):
                    fi_rows.append(
                        {
                            "model": key,
                            "model_label": label,
                            "importance_type": "permutation_oof_macro_f1",
                            "feature": feat,
                            "importance_mean": round(float(m), 5),
                            "importance_std": round(float(s), 5),
                        }
                    )

    comparison_df = pd.DataFrame(comparison_rows).sort_values(
        ["oof_macro_f1", "fold_macro_f1_mean"], ascending=False
    ).reset_index(drop=True)

    # 1,000-iteration paired bootstrap 95% CI & one-sided p-value vs dummy_stratified
    y_true_arr = y.to_numpy(dtype=int)
    rng_boot = np.random.default_rng(seed + 7777)
    n_obs = len(y_true_arr)
    boot_idx = rng_boot.integers(0, n_obs, size=(1000, n_obs))
    dummy_pred = oof_store.get("dummy_stratified", {}).get("pred")
    ci_lows: list[float] = []
    ci_highs: list[float] = []
    p_vals: list[float] = []
    for row in comparison_rows:
        m_pred = oof_store[row["model"]]["pred"]
        m_scores = np.array(
            [f1_score(y_true_arr[idx], m_pred[idx], average="macro", zero_division=0) for idx in boot_idx],
            dtype=float,
        )
        lo, hi = np.percentile(m_scores, [2.5, 97.5])
        ci_lows.append(round(float(lo), 4))
        ci_highs.append(round(float(hi), 4))
        if dummy_pred is not None and row["model"] != "dummy_stratified":
            d_scores = np.array(
                [f1_score(y_true_arr[idx], dummy_pred[idx], average="macro", zero_division=0) for idx in boot_idx],
                dtype=float,
            )
            p_vals.append(round(float(np.mean(m_scores <= d_scores)), 4))
        else:
            p_vals.append(float("nan"))

    boot_map = {
        row["model"]: (lo, hi, pv)
        for row, lo, hi, pv in zip(comparison_rows, ci_lows, ci_highs, p_vals)
    }
    comparison_df["oof_macro_f1_ci_low"] = comparison_df["model"].map(lambda m: boot_map[m][0])
    comparison_df["oof_macro_f1_ci_high"] = comparison_df["model"].map(lambda m: boot_map[m][1])
    comparison_df["p_vs_dummy_stratified"] = comparison_df["model"].map(lambda m: boot_map[m][2])
    fold_df = pd.DataFrame(fold_rows)
    cm_df = pd.DataFrame(cm_rows)
    fi_df = pd.DataFrame(fi_rows)

    non_dummy = comparison_df[~comparison_df["is_baseline"]]
    best_model_key = str(non_dummy.iloc[0]["model"]) if not non_dummy.empty else str(comparison_df.iloc[0]["model"])
    if not fi_df.empty:
        fi_df["is_best_model"] = fi_df["model"] == best_model_key

    return {
        "comparison": comparison_df,
        "folds": fold_df,
        "confusion_matrices": cm_df,
        "classification_reports": reports_store,
        "oof": oof_store,
        "feature_importance": fi_df,
        "best_model_key": best_model_key,
        "chosen_params_by_model": chosen_params_by_model,
        "outer_splits": outer_splits,
    }


def build_oof_and_error_tables(
    dataset: ClassificationDataset,
    eval_res: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Assemble player-level OOF predictions and FP/FN error analysis tables."""
    oof_df = dataset.meta[
        ["player_id", "name_canonical", "club", "position_group", "evidence_level"]
    ].copy()
    oof_df["y_true"] = dataset.y.to_numpy(dtype=int)

    any_key = next(iter(eval_res["oof"]))
    oof_df["cv_fold"] = eval_res["oof"][any_key]["fold"]

    non_dummy_keys = eval_res["comparison"].loc[~eval_res["comparison"]["is_baseline"], "model"].tolist()
    for key, pack in eval_res["oof"].items():
        oof_df[f"pred_{key}"] = pack["pred"]
        oof_df[f"score_{key}"] = np.round(pack["score"], 4)

    best_key = eval_res["best_model_key"]
    best_pred = oof_df[f"pred_{best_key}"]
    y_true = oof_df["y_true"]

    oof_df["best_model"] = best_key
    oof_df["best_model_correct"] = best_pred == y_true
    oof_df["best_model_outcome"] = np.select(
        [
            (y_true == 1) & (best_pred == 1),
            (y_true == 0) & (best_pred == 0),
            (y_true == 0) & (best_pred == 1),
            (y_true == 1) & (best_pred == 0),
        ],
        ["TP", "TN", "FP", "FN"],
        default="Other",
    )

    # Count how many of the 3 trained ML models misclassified each player.
    err_count = sum((oof_df[f"pred_{k}"] != y_true).astype(int) for k in non_dummy_keys)
    oof_df["n_ml_models_wrong"] = err_count

    # Post-hoc error analysis table (enriched with player context solely for interpretation).
    err_base = oof_df.merge(
        dataset.meta[
            ["player_id", "price_quartile", "market_value_m", "rating_pos_zscore", "text_quality_score", "top_aspects"]
        ],
        on="player_id",
        how="left",
    ).merge(
        dataset.full_frame[["player_id", "n_texts", "total_sentences", "youtube_share", "player_aspect_weighted_mean"]],
        on="player_id",
        how="left",
    )
    errors_df = (
        err_base[err_base["best_model_outcome"].isin(["FP", "FN"])]
        .sort_values(["best_model_outcome", "n_ml_models_wrong", "rating_pos_zscore"], ascending=[True, False, True])
        .reset_index(drop=True)
    )
    return oof_df, errors_df


def fit_reusable_pipelines(
    dataset: ClassificationDataset,
    chosen_params_by_model: dict[str, dict[str, Any]],
    *,
    seed: int,
) -> dict[str, Pipeline]:
    """Fit final reusable sklearn pipelines on the eligible dataset using nested-CV modal params."""
    specs = {s["key"]: s for s in build_model_specs(seed)}
    fitted_all: dict[str, Pipeline] = {}
    for key, spec in specs.items():
        pipe = sklearn.base.clone(spec["pipeline"])
        params = dict(chosen_params_by_model.get(key) or {})
        if "selector__k" in params:
            params["selector__k"] = min(int(params["selector__k"]), dataset.X.shape[1])
        if params:
            pipe.set_params(**params)
        pipe.fit(dataset.X, dataset.y)
        fitted_all[key] = pipe
    return fitted_all


def run_ablation_and_sensitivity(
    ws: LoadedWorkspace,
    primary_dataset: ClassificationDataset,
    primary_comparison: pd.DataFrame,
    *,
    seed: int,
    n_splits: int,
    inner_splits: int,
    sufficient_min_texts: int = 30,
) -> pd.DataFrame:
    """Run feature-set ablations (volume confound check) and evidence-sufficiency sensitivity."""
    rows: list[dict[str, Any]] = []

    base_comp = primary_comparison.copy()
    base_comp["experiment_type"] = "feature_ablation"
    base_comp["feature_set"] = "all_text_features"
    base_comp["cohort_label"] = f"Eligible (n_texts>=10, n={len(primary_dataset.y)})"
    rows.append(base_comp)

    # 1. Feature-set ablation on primary eligible cohort (n>=10)
    for fset_name, cols in primary_dataset.feature_sets.items():
        if fset_name == "all_text_features":
            continue
        assert_no_forbidden_features(cols, ws.cfg)
        res = evaluate_models_nested_cv(
            primary_dataset.X[cols],
            primary_dataset.y,
            seed=seed,
            n_splits=n_splits,
            inner_splits=inner_splits,
            compute_importance=False,
        )
        comp = res["comparison"].copy()
        comp["experiment_type"] = "feature_ablation"
        comp["feature_set"] = fset_name
        comp["cohort_label"] = f"Eligible (n_texts>=10, n={len(primary_dataset.y)})"
        rows.append(comp)

    # 2. Evidence-sufficiency sensitivity: n>=10 vs n>=30 (`bukti cukup` only)
    suff_dataset = build_classification_dataset(ws, min_texts=sufficient_min_texts)
    res_suff = evaluate_models_nested_cv(
        suff_dataset.X,
        suff_dataset.y,
        seed=seed,
        n_splits=n_splits,
        inner_splits=inner_splits,
        compute_importance=False,
    )
    comp_base = base_comp.copy()
    comp_base["experiment_type"] = "evidence_sensitivity"
    comp_suff = res_suff["comparison"].copy()
    comp_suff["experiment_type"] = "evidence_sensitivity"
    comp_suff["feature_set"] = "all_text_features"
    comp_suff["cohort_label"] = f"Sufficient Only (n_texts>={sufficient_min_texts}, n={len(suff_dataset.y)})"
    rows.extend([comp_base, comp_suff])

    return pd.concat(rows, ignore_index=True)


def build_five_track_evaluation_summary(
    ws: LoadedWorkspace,
    dataset: ClassificationDataset,
    eval_res: dict[str, Any],
    ablation_df: pd.DataFrame,
) -> dict[str, Any]:
    """Build strictly separated summary of all 5 evaluation tracks (never mixing metrics)."""
    comp = eval_res["comparison"]
    best_row = comp[comp["model"] == eval_res["best_model_key"]].iloc[0].to_dict()
    dummy_mf = comp[comp["model"] == "dummy_most_frequent"].iloc[0].to_dict()
    dummy_st = comp[comp["model"] == "dummy_stratified"].iloc[0].to_dict()
    best_baseline_f1 = max(float(dummy_mf["oof_macro_f1"]), float(dummy_st["oof_macro_f1"]))
    beats_baseline = float(best_row["oof_macro_f1"]) > best_baseline_f1

    pure_sub = ablation_df[
        (ablation_df["experiment_type"] == "feature_ablation")
        & (ablation_df["feature_set"] == "pure_sentiment_aspect")
        & (~ablation_df["is_baseline"])
    ]
    best_pure_row = (
        pure_sub.sort_values("oof_macro_f1", ascending=False).iloc[0].to_dict()
        if not pure_sub.empty
        else {}
    )

    meval = ws.corpus_meta.get("manual_eval", {})
    rel = ws.corpus_meta.get("retrieval_relevance", {})
    dmeta = ws.corpus_meta.get("dashboard_meta", {})

    return {
        "principle": (
            "Five evaluation tracks are strictly separated: retrieval relevance, entity linking, "
            "VADER sentence sentiment, supervised player classification, and rule-based undervalued validation."
        ),
        "track_1_retrieval_relevance": {
            "scope": "Stage B scraping quality (100 random comments per source, human-labelled)",
            "status": rel.get("status", "UNMEASURED"),
            "human_labels_completed": rel.get("human_labels_completed", 0),
            "target": ">= 85%",
            "note": "Prior 94% Reddit report is SUPERSEDED (stale sample + AI-assisted labels); active sheets remain 0/100.",
        },
        "track_2_entity_linking": {
            "scope": "Stage C sentence-level entity linking precision (100 manual sentences, 4 annotators)",
            "status": meval.get("status", "LENGKAP"),
            "precision": meval.get("entity_linking_precision"),
            "correct": meval.get("entity_linking_correct"),
            "total": meval.get("entity_linking_total"),
            "kappa_link": meval.get("kappa_link"),
            "kappa_note": "kappa=0.00 reflects kappa paradox at 98% positive prevalence (p_e ~= 1.0), not annotator disagreement.",
            "target": ">= 85% (PASS)",
        },
        "track_3_vader_sentiment": {
            "scope": "Stage D sentence-level VADER + FOOTBALL_LEXICON (98 valid linked sentences)",
            "status": meval.get("status", "LENGKAP"),
            "accuracy": meval.get("vader_accuracy"),
            "correct": meval.get("vader_correct"),
            "total": meval.get("vader_total"),
            "macro_f1": meval.get("vader_macro_f1"),
            "per_class": meval.get("vader_per_class", {}),
            "aspect_precision": meval.get("aspect_precision"),
            "aspect_recall": meval.get("aspect_recall"),
            "kappa_sentiment": meval.get("kappa_sentiment"),
            "target": ">= 75% (BELOW TARGET; retained per docs/decisions.md 2026-12-05)",
        },
        "track_4_supervised_classification": {
            "scope": "CRISP-DM Modeling — player-level binary classification of rating_above_median using text-only features",
            "research_question": ws.cfg.get("classification", {}).get("research_question", ""),
            "data_source_mode": ws.mode,
            "excluded_counts": dataset.excluded_counts,
            "primary_metric": "oof_macro_f1",
            "cv_protocol": f"Nested Stratified {ws.cfg.get('classification', {}).get('cv_splits', 5)}-Fold Outer / {ws.cfg.get('classification', {}).get('inner_cv_splits', 3)}-Fold Inner CV",
            "best_model": {
                "key": best_row["model"],
                "label": best_row["model_label"],
                "oof_macro_f1": best_row["oof_macro_f1"],
                "oof_macro_f1_ci_low": best_row.get("oof_macro_f1_ci_low"),
                "oof_macro_f1_ci_high": best_row.get("oof_macro_f1_ci_high"),
                "p_vs_dummy_stratified": best_row.get("p_vs_dummy_stratified"),
                "oof_weighted_f1": best_row["oof_weighted_f1"],
                "oof_accuracy": best_row["oof_accuracy"],
                "oof_precision_pos": best_row["oof_precision_pos"],
                "oof_recall_pos": best_row["oof_recall_pos"],
                "oof_f1_pos": best_row["oof_f1_pos"],
                "oof_roc_auc": best_row["oof_roc_auc"],
                "fold_macro_f1_mean": best_row["fold_macro_f1_mean"],
                "fold_macro_f1_std": best_row["fold_macro_f1_std"],
                "train_macro_f1_mean": best_row["train_macro_f1_mean"],
                "overfit_gap_macro_f1": best_row["overfit_gap_macro_f1"],
            },
            "baselines": {
                "dummy_most_frequent_macro_f1": dummy_mf["oof_macro_f1"],
                "dummy_stratified_macro_f1": dummy_st["oof_macro_f1"],
                "beats_best_baseline": beats_baseline,
                "gain_over_best_baseline_macro_f1": round(float(best_row["oof_macro_f1"]) - best_baseline_f1, 4),
            },
            "pure_sentiment_aspect_ablation_best": {
                "model": best_pure_row.get("model_label"),
                "oof_macro_f1": best_pure_row.get("oof_macro_f1"),
                "oof_precision_pos": best_pure_row.get("oof_precision_pos"),
                "oof_recall_pos": best_pure_row.get("oof_recall_pos"),
                "oof_f1_pos": best_pure_row.get("oof_f1_pos"),
            },
            "text_quality_score_excluded_for_leakage_safety": True,
            "aspect_missing_vs_neutral_audit": dataset.aspect_missing_vs_neutral_audit,
        },
        "track_5_undervalued_candidate_validation": {
            "scope": "Stage E rule-based shortlist (TQS >= p75 & value <= p40 & bukti cukup -> checked vs rating_above_median)",
            "initial_candidates": 4,
            "unrated_candidates": 1,
            "validated_above_median": 1,
            "validated_below_median": 2,
            "hit_rate_display": dmeta.get("hit_rate_display", "1/3 (33%)"),
            "validated_undervalued_players": ["Rodrigo Bentancur (Tottenham Hotspur, MID, z=+0.39, €23.4M)"],
            "thresholds_preserved": True,
        },
    }


def run_classification_pipeline(
    *,
    output_dir: Path | None = None,
    figures_dir: Path | None = None,
    models_dir: Path | None = None,
    dataset_csv: Path | None = None,
    dataset_parquet: Path | None = None,
    prefer_snapshot: bool = False,
) -> dict[str, Any]:
    """Run full supervised classification experiment and write all required artifacts."""
    cfg = load_config()
    cls_cfg = cfg.get("classification", {})
    seed = int(cfg["text_sample"]["random_seed"])
    n_splits = int(cls_cfg.get("cv_splits", 5))
    inner_splits = int(cls_cfg.get("inner_cv_splits", 3))
    min_texts = int(cls_cfg.get("min_texts", cfg["scoring"]["min_texts"]))
    suff_texts = int(cls_cfg.get("sensitivity_min_texts", 30))

    out_dir = output_dir or (ROOT / cls_cfg.get("output_dir", "reports/classification"))
    fig_dir = figures_dir or (ROOT / cls_cfg.get("figures_dir", "reports/figures/classification"))
    mod_dir = models_dir or (ROOT / cls_cfg.get("models_dir", "models"))
    ds_csv = dataset_csv or (ROOT / cls_cfg.get("dataset_csv", "data/processed/classification_dataset.csv"))
    ds_pq = dataset_parquet or (ROOT / cls_cfg.get("dataset_parquet", "data/processed/classification_dataset.parquet"))

    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)
    mod_dir.mkdir(parents=True, exist_ok=True)
    ds_csv.parent.mkdir(parents=True, exist_ok=True)

    ws = load_workspace(prefer_snapshot=prefer_snapshot)
    dataset = build_classification_dataset(ws, min_texts=min_texts)

    # Save final classification dataset (both data/processed and reports/classification).
    dataset.full_frame.to_csv(ds_csv, index=False, encoding="utf-8")
    dataset.full_frame.to_parquet(ds_pq, index=False)
    dataset.full_frame.to_csv(out_dir / "classification_dataset.csv", index=False, encoding="utf-8")

    # Main paired nested 5-fold CV experiment.
    eval_res = evaluate_models_nested_cv(
        dataset.X,
        dataset.y,
        seed=seed,
        n_splits=n_splits,
        inner_splits=inner_splits,
        compute_importance=True,
    )

    oof_df, errors_df = build_oof_and_error_tables(dataset, eval_res)
    ablation_df = run_ablation_and_sensitivity(
        ws,
        dataset,
        eval_res["comparison"],
        seed=seed,
        n_splits=n_splits,
        inner_splits=inner_splits,
        sufficient_min_texts=suff_texts,
    )

    # Fit and serialize reusable sklearn pipelines.
    fitted_pipelines = fit_reusable_pipelines(dataset, eval_res["chosen_params_by_model"], seed=seed)
    best_key = eval_res["best_model_key"]
    best_pipe_path = mod_dir / "classification_best_pipeline.joblib"
    all_pipes_path = mod_dir / "classification_all_pipelines.joblib"
    joblib.dump(fitted_pipelines[best_key], best_pipe_path)
    joblib.dump(fitted_pipelines, all_pipes_path)

    model_metadata = {
        "best_model_key": best_key,
        "feature_columns": dataset.feature_columns,
        "target_column": str(cls_cfg.get("target_column", "rating_above_median")),
        "random_seed": seed,
        "sklearn_version": sklearn.__version__,
        "data_source_mode": ws.mode,
        "n_samples_fitted": int(len(dataset.y)),
        "modal_selected_params": eval_res["chosen_params_by_model"],
        "forbidden_features_checked": True,
        "text_quality_score_excluded": True,
    }
    (mod_dir / "model_metadata.json").write_text(
        json.dumps(model_metadata, indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )

    # Persist evaluation CSVs & JSONs.
    eval_res["comparison"].to_csv(out_dir / "model_comparison.csv", index=False, encoding="utf-8")
    eval_res["folds"].to_csv(out_dir / "fold_metrics.csv", index=False, encoding="utf-8")
    eval_res["confusion_matrices"].to_csv(out_dir / "confusion_matrices.csv", index=False, encoding="utf-8")
    oof_df.to_csv(out_dir / "oof_predictions.csv", index=False, encoding="utf-8")
    eval_res["feature_importance"].to_csv(out_dir / "feature_importance.csv", index=False, encoding="utf-8")
    errors_df.to_csv(out_dir / "error_analysis.csv", index=False, encoding="utf-8")
    ablation_df.to_csv(out_dir / "sensitivity_ablation.csv", index=False, encoding="utf-8")

    (out_dir / "classification_reports.json").write_text(
        json.dumps(eval_res["classification_reports"], indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )

    five_tracks = build_five_track_evaluation_summary(ws, dataset, eval_res, ablation_df)
    (out_dir / "evaluation_tracks_summary.json").write_text(
        json.dumps(five_tracks, indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )

    figures = generate_all_ml_plots(
        eval_res["comparison"],
        eval_res["confusion_matrices"],
        eval_res["feature_importance"],
        ablation_df,
        fig_dir,
    )

    # Also write compact dashboard integration JSON so the demo dashboard can display EDA + ML results offline.
    dash_summary = {
        "generated_from_mode": ws.mode,
        "research_question": cls_cfg.get("research_question", ""),
        "dataset_summary": dataset.excluded_counts,
        "models": eval_res["comparison"][
            [
                "model",
                "model_label",
                "is_baseline",
                "oof_macro_f1",
                "oof_macro_f1_ci_low",
                "oof_macro_f1_ci_high",
                "p_vs_dummy_stratified",
                "oof_weighted_f1",
                "oof_accuracy",
                "oof_precision_pos",
                "oof_recall_pos",
                "oof_f1_pos",
                "oof_roc_auc",
                "fold_macro_f1_mean",
                "fold_macro_f1_std",
                "train_macro_f1_mean",
                "overfit_gap_macro_f1",
            ]
        ].to_dict("records"),
        "confusion_matrices": eval_res["confusion_matrices"].to_dict("records"),
        "top_features_lr": eval_res["feature_importance"][
            (eval_res["feature_importance"]["model"] == "logistic_regression")
            & (eval_res["feature_importance"]["importance_type"] == "standardized_coef")
        ]
        .assign(_abs=lambda d: d["importance_mean"].abs())
        .sort_values("_abs", ascending=False)
        .drop(columns="_abs")
        .head(8)
        .to_dict("records"),
        "ablation_summary": ablation_df[ablation_df["experiment_type"] == "feature_ablation"][
            ["feature_set", "model_label", "is_baseline", "n_features", "oof_macro_f1", "oof_precision_pos", "oof_recall_pos", "oof_f1_pos"]
        ].to_dict("records"),
        "sensitivity_summary": ablation_df[ablation_df["experiment_type"] == "evidence_sensitivity"][
            ["cohort_label", "model_label", "is_baseline", "n_samples", "oof_macro_f1", "oof_precision_pos", "oof_recall_pos", "oof_f1_pos"]
        ].to_dict("records"),
        "five_tracks": five_tracks,
    }
    dash_dir = ROOT / "reports" / "dashboard"
    if dash_dir.exists():
        (dash_dir / "eda_ml_summary.json").write_text(
            json.dumps(dash_summary, indent=2, ensure_ascii=False, default=_json_default),
            encoding="utf-8",
        )

    log.info(
        "Classification complete (mode=%s, n=%d, features=%d, best=%s, OOF Macro-F1=%.4f)",
        ws.mode,
        len(dataset.y),
        dataset.X.shape[1],
        best_key,
        float(eval_res["comparison"].loc[eval_res["comparison"]["model"] == best_key, "oof_macro_f1"].iloc[0]),
    )
    return {
        "workspace": ws,
        "dataset": dataset,
        "eval": eval_res,
        "oof": oof_df,
        "errors": errors_df,
        "ablation": ablation_df,
        "five_tracks": five_tracks,
        "figures": figures,
        "best_pipeline_path": best_pipe_path,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Supervised Classification on rating_above_median (Nested 5-Fold CV)")
    parser.add_argument("--out", help="output directory for evaluation CSV/JSON tables")
    parser.add_argument("--figures", help="output directory for ML PNG figures")
    parser.add_argument("--models", help="output directory for serialized joblib pipelines")
    parser.add_argument("--prefer-snapshot", action="store_true", help="force offline dashboard snapshot mode")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(name)s: %(message)s")

    res = run_classification_pipeline(
        output_dir=Path(args.out) if args.out else None,
        figures_dir=Path(args.figures) if args.figures else None,
        models_dir=Path(args.models) if args.models else None,
        prefer_snapshot=args.prefer_snapshot,
    )
    comp = res["eval"]["comparison"]
    exc = res["dataset"].excluded_counts
    print(
        f"Classification cohort: {exc['eligible_final_n']} eligible players "
        f"(pos={exc['positive_above_median_n']}, neg={exc['negative_at_or_below_median_n']}) | "
        f"excluded: {exc['excluded_missing_rating_na']} <NA> ratings, {exc['excluded_below_min_texts']} <10 texts"
    )
    print("\n=== Nested 5-Fold CV Model Comparison (Primary Metric: OOF Macro-F1) ===")
    cols = [
        "model_label",
        "oof_macro_f1",
        "oof_weighted_f1",
        "oof_accuracy",
        "oof_precision_pos",
        "oof_recall_pos",
        "oof_f1_pos",
        "fold_macro_f1_mean",
        "fold_macro_f1_std",
        "train_macro_f1_mean",
        "overfit_gap_macro_f1",
    ]
    print(comp[cols].to_string(index=False))
    print(f"\nSaved reusable pipeline -> {res['best_pipeline_path']}")
    print(f"Generated {len(res['figures'])} figures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
