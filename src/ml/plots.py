"""Publication-quality visualizations for supervised classification evaluation."""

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

PALETTE = {
    "navy": "#1E3A5F",
    "teal": "#0F766E",
    "emerald": "#059669",
    "amber": "#D97706",
    "crimson": "#DC2626",
    "slate": "#475569",
    "muted": "#94A3B8",
    "purple": "#6D28D9",
}


def _apply_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "axes.grid": True,
            "grid.color": "#E2E8F0",
            "grid.linewidth": 0.7,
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


def plot_01_model_comparison(comparison_df: pd.DataFrame, out_dir: Path) -> Path:
    """Compare OOF Macro-F1, Precision, Recall, F1 (pos) and Train-vs-Val overfitting gap."""
    _apply_style()
    df = comparison_df.copy()
    names = df["model_label"].tolist()
    x = np.arange(len(names))

    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Panel 1: OOF Macro-F1 (primary), Precision (pos), Recall (pos), F1 (pos)
    ax = axes[0]
    w = 0.20
    metrics = [
        ("oof_macro_f1", "Macro F1 (Primary)", PALETTE["navy"]),
        ("oof_precision_pos", "Precision (Pos)", PALETTE["teal"]),
        ("oof_recall_pos", "Recall (Pos)", PALETTE["amber"]),
        ("oof_f1_pos", "F1-Score (Pos)", PALETTE["emerald"]),
    ]
    for i, (col, lbl, color) in enumerate(metrics):
        vals = df[col].to_numpy(dtype=float)
        offset = (i - 1.5) * w
        bars = ax.bar(x + offset, vals, width=w, color=color, alpha=0.9, label=lbl)
        if col == "oof_macro_f1":
            for bar, v in zip(bars, vals):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    v + 0.018,
                    f"{v:.2f}",
                    ha="center",
                    va="bottom",
                    fontsize=7.6,
                    fontweight="bold",
                )
    # Baseline reference line (best dummy)
    dummy_best = float(df.loc[df["is_baseline"], "oof_macro_f1"].max()) if df["is_baseline"].any() else 0.0
    ax.axhline(dummy_best, color=PALETTE["crimson"], linestyle="--", linewidth=1.2, label=f"Best Baseline Macro-F1 ({dummy_best:.3f})")
    ax.set_xticks(x, names, rotation=16, ha="right")
    ax.set_ylim(0, 1.06)
    ax.set_ylabel("Out-of-Fold Score (Stratified 5-Fold Nested CV)")
    ax.set_title("Model Performance Comparison (OOF Predictions)")
    ax.legend(loc="upper right", ncol=2, fontsize=7.6, frameon=True)
    ax.grid(axis="x", visible=False)

    # Panel 2: Train vs Validation Fold Mean Macro-F1 (±1 SD) — Overfitting diagnostic
    ax = axes[1]
    w2 = 0.34
    tr_m = df["train_macro_f1_mean"].to_numpy(dtype=float)
    tr_s = df["train_macro_f1_std"].to_numpy(dtype=float)
    va_m = df["fold_macro_f1_mean"].to_numpy(dtype=float)
    va_s = df["fold_macro_f1_std"].to_numpy(dtype=float)
    ax.bar(x - w2 / 2, tr_m, width=w2, yerr=tr_s, capsize=3, color=PALETTE["slate"], alpha=0.75, label="Train Fold Macro-F1 (±SD)")
    ax.bar(x + w2 / 2, va_m, width=w2, yerr=va_s, capsize=3, color=PALETTE["navy"], alpha=0.92, label="Val Fold Macro-F1 (±SD)")
    for i, (tm, vm) in enumerate(zip(tr_m, va_m)):
        gap = tm - vm
        ax.text(i, max(tm + tr_s[i], vm + va_s[i]) + 0.03, f"Δ={gap:+.2f}", ha="center", fontsize=7.8, fontweight="bold", color=PALETTE["crimson"] if gap > 0.15 else PALETTE["slate"])
    ax.set_xticks(x, names, rotation=16, ha="right")
    ax.set_ylim(0, 1.18)
    ax.set_ylabel("Macro F1-Score")
    ax.set_title("Overfitting Check: Train vs Outer Validation Folds")
    ax.legend(loc="upper left", fontsize=7.8, frameon=True)
    ax.grid(axis="x", visible=False)

    fig.suptitle("Supervised Classification on rating_above_median — Nested 5-Fold CV Benchmark", y=1.03)
    fig.tight_layout()
    return _save(fig, out_dir / "01_model_comparison_and_overfitting.png")


def plot_02_confusion_matrices(cm_df: pd.DataFrame, out_dir: Path) -> Path:
    """Plot confusion matrix grid for all evaluated models."""
    _apply_style()
    n_models = len(cm_df)
    ncols = 3 if n_models > 4 else 2
    nrows = int(np.ceil(n_models / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.8 * ncols, 4.2 * nrows))
    axes_flat = np.atleast_1d(axes).ravel()

    for idx, row in enumerate(cm_df.itertuples()):
        ax = axes_flat[idx]
        mat = np.array([[row.tn, row.fp], [row.fn, row.tp]], dtype=float)
        im = ax.imshow(mat, cmap="Blues", vmin=0, vmax=max(20.0, float(mat.max())), aspect="auto")
        ax.set_xticks([0, 1], ["Pred: <=Med (0)", "Pred: >Med (1)"])
        ax.set_yticks([0, 1], ["True: <=Med (0)", "True: >Med (1)"])
        ax.set_title(
            f"{row.model_label}\nMacro-F1={row.oof_macro_f1:.3f} | P={row.oof_precision_pos:.2f} R={row.oof_recall_pos:.2f} F1={row.oof_f1_pos:.2f}",
            fontsize=9.5,
        )
        ax.grid(False)
        for i in range(2):
            row_sum = mat[i].sum()
            for j in range(2):
                v = int(mat[i, j])
                pct = v / row_sum * 100.0 if row_sum else 0.0
                ax.text(
                    j,
                    i,
                    f"{v}\n({pct:.1f}%)",
                    ha="center",
                    va="center",
                    fontsize=10.5,
                    fontweight="bold",
                    color="white" if v >= mat.max() * 0.55 else "#0F172A",
                )
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    for extra_ax in axes_flat[n_models:]:
        extra_ax.axis("off")

    fig.suptitle("Out-of-Fold Confusion Matrices per Model (Stratified 5-Fold Nested CV)", y=1.02)
    fig.tight_layout()
    return _save(fig, out_dir / "02_confusion_matrices.png")


def plot_03_feature_importance(fi_df: pd.DataFrame, out_dir: Path) -> Path:
    """Plot signed standardized linear weights and held-out validation permutation importance."""
    _apply_style()
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.2))

    # Panel 1: Top 12 Logistic Regression signed coefficients (mean ± SD across 5 outer folds)
    ax = axes[0]
    lr = fi_df[fi_df["model"] == "logistic_regression"].copy()
    if not lr.empty:
        lr = lr.reindex(lr["importance_mean"].abs().sort_values(ascending=False).index).head(12)
        lr = lr.iloc[::-1]
        y = np.arange(len(lr))
        vals = lr["importance_mean"].to_numpy(dtype=float)
        stds = lr["importance_std"].to_numpy(dtype=float)
        cols = [PALETTE["emerald"] if v >= 0 else PALETTE["crimson"] for v in vals]
        ax.barh(y, vals, xerr=stds, capsize=3, color=cols, alpha=0.88, edgecolor="#334155", linewidth=0.5)
        ax.axvline(0.0, color="#334155", linewidth=1.0)
        ax.set_yticks(y, lr["feature"])
        ax.set_xlabel("Standardized Coefficient (Mean ± SD across 5 Outer Folds)")
        ax.set_title("Logistic Regression Weights (+ = Above Median, - = <= Median)")
        ax.grid(axis="y", visible=False)

    # Panel 2: Top 12 OOF Permutation Importance across best non-dummy model (or averaged)
    ax = axes[1]
    perm = fi_df[fi_df["importance_type"] == "permutation_oof_macro_f1"].copy()
    if not perm.empty:
        # Use best model's permutation importance if marked, else aggregate mean across non-dummy models
        best_rows = perm[perm["is_best_model"]]
        src = best_rows if not best_rows.empty else perm.groupby("feature", as_index=False)[["importance_mean", "importance_std"]].mean()
        title_model = str(best_rows["model_label"].iloc[0]) if not best_rows.empty else "Models Average"
        top_p = src.sort_values("importance_mean", ascending=False).head(12).iloc[::-1]
        y = np.arange(len(top_p))
        vals = top_p["importance_mean"].to_numpy(dtype=float)
        stds = top_p["importance_std"].to_numpy(dtype=float)
        cols = [PALETTE["navy"] if v > 0 else PALETTE["muted"] for v in vals]
        ax.barh(y, vals, xerr=stds, capsize=3, color=cols, alpha=0.88, edgecolor="#334155", linewidth=0.5)
        ax.axvline(0.0, color="#334155", linewidth=1.0)
        ax.set_yticks(y, top_p["feature"])
        ax.set_xlabel("Held-Out Macro-F1 Drop When Permuted (Mean ± SD)")
        ax.set_title(f"Validation Permutation Importance ({title_model})")
        ax.grid(axis="y", visible=False)

    fig.suptitle("Feature Interpretation: Linear Directionality and Held-Out Permutation Importance", y=1.02)
    fig.tight_layout()
    return _save(fig, out_dir / "03_feature_importance.png")


def plot_04_ablation_and_sensitivity(ablation_df: pd.DataFrame, out_dir: Path) -> Path:
    """Plot feature-set ablation (volume confound check) and evidence-sufficiency sensitivity."""
    _apply_style()
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.0))

    # Panel 1: Feature-set ablation on n>=10 (n=55)
    ax = axes[0]
    abl = ablation_df[(ablation_df["experiment_type"] == "feature_ablation") & (~ablation_df["is_baseline"])].copy()
    if not abl.empty:
        models = abl["model_label"].unique().tolist()
        fsets = ["all_text_features", "pure_sentiment_aspect", "compact_top_aspects"]
        nf_map = {
            fs: int(abl.loc[abl["feature_set"] == fs, "n_features"].iloc[0])
            for fs in fsets
            if not abl.loc[abl["feature_set"] == fs].empty
        }
        fset_labels = {
            "all_text_features": f"All Text + Volume/YT ({nf_map.get('all_text_features', '?')}f)",
            "pure_sentiment_aspect": f"Pure Sentiment + Aspects Only ({nf_map.get('pure_sentiment_aspect', '?')}f)",
            "compact_top_aspects": f"Compact Top Aspects + Vol ({nf_map.get('compact_top_aspects', '?')}f)",
        }
        colors = [PALETTE["navy"], PALETTE["emerald"], PALETTE["amber"]]
        x = np.arange(len(models))
        w = 0.25
        for idx, (fs, col) in enumerate(zip(fsets, colors)):
            sub = abl[abl["feature_set"] == fs].set_index("model_label").reindex(models)
            vals = sub["oof_macro_f1"].to_numpy(dtype=float)
            bars = ax.bar(x + (idx - 1) * w, vals, width=w, color=col, alpha=0.9, label=fset_labels.get(fs, fs))
            for bar, v in zip(bars, vals):
                if not np.isnan(v):
                    ax.text(bar.get_x() + bar.get_width() / 2, v + 0.015, f"{v:.2f}", ha="center", fontsize=7.5, fontweight="bold")
        dummy_ref = ablation_df[
            (ablation_df["experiment_type"] == "feature_ablation")
            & (ablation_df["feature_set"] == "all_text_features")
            & (ablation_df["is_baseline"])
        ]["oof_macro_f1"].max()
        if pd.notna(dummy_ref):
            ax.axhline(float(dummy_ref), color=PALETTE["crimson"], linestyle="--", linewidth=1.2, label=f"Best Dummy ({dummy_ref:.2f})")
        ax.set_xticks(x, models, rotation=12, ha="right")
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("OOF Macro F1-Score")
        ax.set_title("Ablation: Sentiment/Aspects vs Media-Volume Confound")
        ax.legend(loc="upper right", fontsize=7.5, frameon=True)
        ax.grid(axis="x", visible=False)

    # Panel 2: Evidence sufficiency sensitivity (n>=10 vs n>=30)
    ax = axes[1]
    sens = ablation_df[ablation_df["experiment_type"] == "evidence_sensitivity"].copy()
    if not sens.empty:
        models = sens["model_label"].unique().tolist()
        cohorts = sens["cohort_label"].unique().tolist()
        colors = [PALETTE["teal"], PALETTE["purple"]]
        x = np.arange(len(models))
        w = 0.34
        for idx, (coh, col) in enumerate(zip(cohorts, colors)):
            sub = sens[sens["cohort_label"] == coh].set_index("model_label").reindex(models)
            vals = sub["oof_macro_f1"].to_numpy(dtype=float)
            bars = ax.bar(x + (idx - 0.5) * w, vals, width=w, color=col, alpha=0.9, label=coh)
            for bar, v in zip(bars, vals):
                if not np.isnan(v):
                    ax.text(bar.get_x() + bar.get_width() / 2, v + 0.015, f"{v:.2f}", ha="center", fontsize=7.5, fontweight="bold")
        ax.set_xticks(x, models, rotation=15, ha="right")
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("OOF Macro F1-Score")
        ax.set_title("Sensitivity: Evidence Sufficiency (n>=10 vs n>=30)")
        ax.legend(loc="upper right", fontsize=7.8, frameon=True)
        ax.grid(axis="x", visible=False)

    fig.suptitle("Robustness Checks — Feature Ablation and Evidence-Sufficiency Sensitivity", y=1.03)
    fig.tight_layout()
    return _save(fig, out_dir / "04_ablation_and_sensitivity.png")


def generate_all_ml_plots(
    comparison_df: pd.DataFrame,
    cm_df: pd.DataFrame,
    fi_df: pd.DataFrame,
    ablation_df: pd.DataFrame,
    out_dir: Path,
) -> list[Path]:
    """Generate all 4 supervised classification evaluation figures."""
    return [
        plot_01_model_comparison(comparison_df, out_dir),
        plot_02_confusion_matrices(cm_df, out_dir),
        plot_03_feature_importance(fi_df, out_dir),
        plot_04_ablation_and_sensitivity(ablation_df, out_dir),
    ]
