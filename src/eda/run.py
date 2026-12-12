"""CLI entry point for reproducible CRISP-DM Data Understanding & EDA.

Usage (Windows / Linux / macOS):
    python -m src.eda.run
    make eda

Outputs structured CSV/JSON tables under ``reports/eda/`` and 8 high-DPI
visualizations under ``reports/figures/eda/``. Never creates or modifies
academic reports (DOCX, PDF, Markdown) and never overwrites ``data/raw/``
or the locked ``data/processed/text_sample.parquet``.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import ROOT, load_config
from src.eda.analyze import run_eda_analytics
from src.eda.loader import load_workspace
from src.eda.plots import generate_all_eda_plots

log = logging.getLogger("eda.run")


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


def run_eda_pipeline(
    *,
    output_dir: Path | None = None,
    figures_dir: Path | None = None,
    prefer_snapshot: bool = False,
) -> dict[str, Any]:
    """Execute complete EDA workflow and persist structured CSV, JSON, and PNG artifacts."""
    cfg = load_config()
    eda_cfg = cfg.get("eda", {})
    out_dir = output_dir or (ROOT / eda_cfg.get("output_dir", "reports/eda"))
    fig_dir = figures_dir or (ROOT / eda_cfg.get("figures_dir", "reports/figures/eda"))
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    ws = load_workspace(prefer_snapshot=prefer_snapshot)
    eda = run_eda_analytics(ws)

    csv_exports: dict[str, pd.DataFrame] = {
        "dataset_inventory.csv": eda["dataset_inventory"],
        "schema_profile.csv": eda["schema_profile"],
        "numeric_summary.csv": eda["numeric_summary"],
        "categorical_summary.csv": eda["categorical_summary"],
        "outliers.csv": eda["outliers"],
        "target_distribution.csv": eda["target_distribution"],
        "position_comparison.csv": eda["position_comparison"],
        "club_distribution.csv": eda["club_distribution"],
        "stratification_matrix.csv": eda["stratification_matrix"].reset_index(),
        "quartile_performance.csv": eda["quartile_performance"],
        "population_benchmarks.csv": eda["population_benchmarks"],
        "population_representativeness.csv": eda["population_representativeness"],
        "population_club_distribution.csv": eda["population_club_distribution"],
        "population_correlations.csv": eda["population_correlations"],
        "aspect_corpus.csv": eda["aspect_corpus"],
        "aspect_heatmap.csv": eda["aspect_heatmap"].reset_index(),
        "source_breakdown.csv": eda["source_breakdown"],
        "evidence_bias.csv": eda["evidence_bias"],
        "text_length_stats.csv": eda["text_length_stats"],
        "correlation_matrix_spearman.csv": eda["spearman_matrix"].reset_index().rename(columns={"index": "variable"}),
        "correlation_matrix_pearson.csv": eda["pearson_matrix"].reset_index().rename(columns={"index": "variable"}),
        "pairwise_correlations.csv": eda["pairwise_correlations"],
        "aspect_performance.csv": eda["aspect_performance"],
        "binary_target_tests.csv": eda["binary_target_tests"],
        "discrepancy_players.csv": eda["discrepancy_players"],
    }
    written_csvs: list[Path] = []
    for fname, frame in csv_exports.items():
        if frame is not None and not frame.empty:
            p = out_dir / fname
            frame.to_csv(p, index=False, encoding="utf-8")
            written_csvs.append(p)

    # Persist master player EDA table (excluding raw list columns for clean CSV compatibility)
    master_clean = eda["players_master"].drop(columns=["name_aliases", "matched_aspects"], errors="ignore")
    master_csv = out_dir / "players_eda_master.csv"
    master_clean.to_csv(master_csv, index=False, encoding="utf-8")
    written_csvs.append(master_csv)

    figures = generate_all_eda_plots(ws, eda, fig_dir)

    summary_payload = {
        **eda["insights"],
        "artifacts": {
            "tables_dir": str(out_dir.relative_to(ROOT)) if out_dir.is_relative_to(ROOT) else str(out_dir),
            "figures_dir": str(fig_dir.relative_to(ROOT)) if fig_dir.is_relative_to(ROOT) else str(fig_dir),
            "csv_files": [p.name for p in written_csvs],
            "figure_files": [p.name for p in figures],
        },
    }
    summary_path = out_dir / "eda_summary.json"
    summary_path.write_text(
        json.dumps(summary_payload, indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )

    log.info(
        "EDA complete (mode=%s): wrote %d CSV tables, %d PNG figures, and %s",
        ws.mode,
        len(written_csvs),
        len(figures),
        summary_path,
    )
    return {"workspace": ws, "eda": eda, "csvs": written_csvs, "figures": figures, "summary_path": summary_path}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CRISP-DM Data Understanding & Exploratory Data Analysis")
    parser.add_argument("--out", help="output directory for EDA CSV/JSON tables")
    parser.add_argument("--figures", help="output directory for EDA PNG figures")
    parser.add_argument("--prefer-snapshot", action="store_true", help="force offline dashboard snapshot mode")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(name)s: %(message)s")

    result = run_eda_pipeline(
        output_dir=Path(args.out) if args.out else None,
        figures_dir=Path(args.figures) if args.figures else None,
        prefer_snapshot=args.prefer_snapshot,
    )
    ins = result["eda"]["insights"]
    units = ins["consistency_audit"]["units"]
    corr = ins["key_correlations_eligible"]
    print(f"EDA mode: {ins['data_source_mode']}")
    print(
        f"Units: {units['players']} players | {units['comments_n_texts_sum']} comments | "
        f"{units['sentences_total']} sentences (Reddit={units['sentences_reddit']}, YouTube={units['sentences_youtube']}) | "
        f"{units['aspect_bearing_sentences']} aspect-bearing sentences ({units['aspect_mentions_total']} mentions)"
    )
    print(
        f"Correlations (eligible n=55): "
        f"MV vs Rating rho={corr['market_value_vs_rating'].get('spearman_rho'):+.3f} | "
        f"TQS vs Rating rho={corr['tqs_vs_rating'].get('spearman_rho'):+.3f} | "
        f"TQS vs MV rho={corr['tqs_vs_market_value'].get('spearman_rho'):+.3f} | "
        f"YouTube vs Rating rho={corr['youtube_count_vs_rating'].get('spearman_rho'):+.3f}"
    )
    print(f"Tables: {len(result['csvs'])} | Figures: {len(result['figures'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
