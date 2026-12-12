# Ringkasan Pekerjaan, Perubahan, dan Panduan Setup (`feat/uas-eda-classification`)

Dokumen ini merangkum seluruh pekerjaan yang telah dilakukan untuk menyempurnakan proyek **Moneyball NLP (Premier League 2025/26)** agar memenuhi kriteria teknis UAS Data Mining 2026 (CRISP-DM, Data Understanding & EDA mendalam, serta eksperimen *supervised classification* yang valid dan bebas *data leakage*), beserta panduan setup untuk menjalankannya ulang.

> **Prinsip proyek yang dipertahankan:** *teks mengindikasikan kualitas, angka memvalidasi performa, harga menunjukkan peluang.* Seluruh ambang skoring Stage E di `config/config.yaml` dan sampel terkunci `data/processed/text_sample.parquet` tidak diubah.

---

## 1. Ringkasan Pekerjaan yang Dilakukan

Pekerjaan dikerjakan pada branch baru **`feat/uas-eda-classification`** (dibuat dari `main` commit `f519967`) dalam dua commit lokal (tidak di-push):

1. **Commit `85c2de0`** — Audit proyek, perbaikan bug kompatibilitas/dashboard, penambahan modul EDA (`src/eda/`), modul klasifikasi supervised (`src/ml/`), Tab 5 dashboard (`EDA & Klasifikasi`), serta automated tests (`tests/test_eda.py`, `tests/test_ml.py`, `tests/test_report.py`).
2. **Commit `dd40af5`** — Integrasi seluruh data lokal milik tim (`metrics_numeric.parquet` 340 pemain, korpus teks penuh 8.955 baris, dan 136/136 lembar label manual) untuk menaikkan EDA dan klasifikasi dari mode fallback `dashboard_snapshot` ke mode penuh **`processed_parquet`**.

### Rincian per Tahap CRISP-DM

| Tahap | Pekerjaan yang Dilakukan |
|---|---|
| **Audit Proyek & Bugfix** | Memperbaiki impor `plotly` di `src/viz/report.py` menjadi *lazy import* agar test suite berjalan tanpa paket `plotly`; memperbaiki `Makefile` agar kompatibel dengan Windows (`OS == Windows_NT`); memperbaiki bug label unit di dashboard (`n_texts` = komentar, bukan kalimat) dan menambahkan fallback PNG ketika `vendor/plotly.min.js` tidak ada. |
| **Penempatan Data Tim** | Memindahkan dan menyalin seluruh data mentah, interim, label manual, dan processed ke struktur kanonis di `data/` (seluruhnya ter-ignore oleh `.gitignore` kecuali `text_sample.parquet` yang diverifikasi identik SHA256). |
| **Business Understanding** | Mempertahankan pertanyaan riset utama Moneyball NLP dan menambahkan pertanyaan riset eksperimen klasifikasi pada `config/config.yaml`: *"Seberapa baik informasi sentimen dan aspek dari diskusi publik dapat mengklasifikasikan pemain yang memiliki rating performa di atas median kelompok posisinya?"* |
| **Data Understanding & EDA (`src/eda/`)** | Membangun pipeline EDA reproduksibel mencakup 4 pilar: **(A)** Dataset Profiling (inventaris 7 tabel, skema, missingness, duplikat, kardinalitas, outlier IQR & Z-score, distribusi kelas target), **(B)** Player & Market Value Analysis (populasi penuh 340 pemain & 288 ber-rating, uji keterwakilan sampel `n=70` vs `n=270` memakai Mann-Whitney U & 2-Sample KS, distribusi 20 klub & 4 posisi), **(C)** Text & NLP Analysis (distribusi volume komentar & kalimat, panjang teks 4.108 kalimat, perbandingan Reddit vs YouTube, cakupan 8 aspek, bias kuota, evaluasi VADER langsung dari 136/136 label manual), dan **(D)** Multivariate Analysis (korelasi Spearman/Pearson, aspek vs performa, kuadran kontras sentimen vs rating). |
| **Data Preparation & Feature Engineering (`src/ml/features.py`)** | Membangun dataset klasifikasi tingkat pemain (`rating_above_median`: 1 = di atas median posisi, 0 = pada/di bawah median, `<NA>` dikeluarkan tanpa imputasi). Menyusun **42 fitur berbasis teks murni** (distribusi sentimen seluruh kalimat, sentimen dominan, keberadaan/proporsi/rata-rata 8 aspek dengan pemisahan eksplisit antara *tidak ada bukti* `NaN` vs *sentimen netral* `0.0`, volume & rasio sumber). Memblokir tegas fitur bocor (*forbidden guard*): rating aktual, z-score, statistik per-90, harga pasar, persentil harga, `undervalued_flag`/`hidden_gem_flag`/`overhyped_flag`, identitas pemain, dan `text_quality_score` (karena memakai prior shrinkage lintas pemain). |
| **Supervised Classification & Evaluation (`src/ml/classify.py`)** | Melatih 5 model dengan pembagian **Outer Stratified 5-Fold CV identik** (seed dari `config/config.yaml`) dan **Inner Stratified 3-Fold CV** (*nested CV*) dalam `sklearn.pipeline.Pipeline` (`SimpleImputer` + `StandardScaler` fit di dalam training fold saja): `Dummy (Most Frequent)`, `Dummy (Stratified)`, `Logistic Regression (L2)`, `Linear SVM`, dan `Random Forest (Constrained)`. Menghitung Macro F1 (metrik utama), Weighted F1, Accuracy, Precision, Recall, F1 kelas positif, ROC-AUC, Mean ± SD antar-fold, Confusion Matrix, Classification Report, Feature Importance (koefisien terstandarisasi & permutation importance), Error Analysis (FP/FN), Feature Ablation (`all_text_features` vs `pure_sentiment_aspect` vs `compact_top_aspects`), dan Evidence Sensitivity (`n>=10` vs `n>=30`). Memisahkan tegas 5 jalur evaluasi agar tidak tercampur. |
| **Dashboard & Pengujian** | Menambahkan Tab 5 (`EDA & Klasifikasi`) di dashboard demo (`reports/dashboard/`), menyimpan pipeline terlatih ke `models/`, dan menambah 13 unit/integration tests baru. Hasil `make check`: **465 passed, 2 skipped, 0 failed**. |

---

## 2. Penempatan Data Tim di Folder `data/`

Seluruh file data yang diserahkan tim sudah ditempatkan di lokasi kanonisnya (tidak masuk commit Git sesuai `.gitignore` dan `docs/PRD.md` §13):

| Lokasi di Repo | Isi / Ukuran | Keterangan Verifikasi |
|---|---|---|
| `data/raw/1_raw_data.csv` | 8.955 baris × 17 kolom | Ekspor CSV korpus Stage B/C (6.994 Reddit + 1.961 YouTube, 70/70 sampel terkunci) |
| `data/raw/youtube/` | `channels.json`, `cache/` (633 file), 11 run | Diratakan dari folder ganda; run pra-relock 2026-11-12/13 |
| `data/interim/texts_youtube_full.jsonl` | 2.159 baris (50 pemain) | Run YouTube pra-relock (overlap 17/70 sampel terkunci) |
| `data/interim/labels/_key.csv` & `label_{A..D}.csv` | 100 item unik, 136/136 label terisi | 0 error format; mereproduksi presisi entity linking **98,0%** & akurasi VADER **52,0%** |
| `data/processed/text_sample.parquet` | 70 baris × 17 kolom | **Satu-satunya data yang dilacak Git**; dibiarkan utuh (identik SHA256) |
| `data/processed/metrics_numeric.parquet` | 340 baris × 32 kolom | Populasi penuh Premier League 2025/26 (288 ber-rating; 70/70 cocok dengan dashboard) |
| `data/processed/texts_deduped.parquet` | 8.955 baris × 17 kolom | Korpus pasca-relock 70/70 pemain (Reddit + YouTube) |
| `data/processed/texts_linked.parquet` | 8.944 baris × 21 kolom | Snapshot pra-unify di disk (dibiarkan utuh agar 100/100 `_key.csv` tetap cocok) |
| `data/processed/text_analysis.parquet` | 4.703 baris × 13 kolom | Skor VADER + aspek pra-unify di disk (100/100 cocok dengan `_key.csv`) |
| `data/processed/player_summary.parquet` & `.csv` | 70 baris × 41 kolom | Skema diagnostik pra-Tier-2 di disk |
| `data/processed/classification_dataset.parquet` & `.csv` | 55 baris × 55 kolom | Dataset final eksperimen klasifikasi (dihasilkan oleh `make classify`) |

> **Catatan rekonsiliasi in-memory:** Pada mode `processed_parquet`, `src/eda/loader.py` menerapkan filter `src/link/resolve.py` dan skoring Tier-2 `src/score/rank.py` secara *in-memory* terhadap `texts_deduped.parquet` + `text_analysis.parquet` + `metrics_numeric.parquet`. Hasilnya: 4.334 komentar, 4.108 kalimat valid, dan 1 kandidat undervalued tervalidasi (`Rodrigo Bentancur`) — konsisten dengan dashboard sambil menjaga file parquet asli di disk tetap cocok 100/100 dengan `_key.csv`.

---

## 3. Daftar File yang Ditambahkan dan Diubah

### A. File Kode & Konfigurasi yang Diubah
- `config/config.yaml` — Menambahkan bagian `eda:` dan `classification:` (termasuk `research_question`, `target_column`, `min_texts`, parameter CV, dan `forbidden_features`). Seluruh 12 section lama tidak diubah.
- `Makefile` — Menambahkan deteksi Windows (`OS == Windows_NT`) untuk `PYTHON` dan `HAS_PYTEST`, serta target baru `eda`, `classify`, dan `uas-offline`.
- `.github/workflows/ci.yml` — Menambahkan `scikit-learn` ke daftar instalasi CI.
- `src/viz/report.py` — Memindahkan `import plotly.offline` ke dalam fungsi `write_dashboard()` (*lazy import*).
- `src/viz/dashboard_assets.py` — Memperbaiki label unit komentar vs kalimat, memperbaiki status gate & angka numeric cap, menambahkan fallback gambar statis, serta menambahkan **Tab 5 (`EDA & Klasifikasi`)**.
- `reports/dashboard/index.html`, `reports/dashboard/styles.css`, `reports/dashboard/app.js` — Disinkronkan dari `src/viz/dashboard_assets.py`.
- `tests/test_report.py` — Menambahkan test verifikasi Tab 5 dan integritas label unit dashboard.

### B. Modul Source Code Baru
- `src/eda/__init__.py`
- `src/eda/loader.py` — Loader tervalidasi dua mode (`processed_parquet` & `dashboard_snapshot`), evaluasi manual langsung dari `data/interim/labels/`, dan audit konsistensi `player_id`.
- `src/eda/analyze.py` — Analitik 4 pilar EDA (termasuk uji keterwakilan 340 populasi, korelasi multivariat, analisis 8 aspek, dan kuadran kontras).
- `src/eda/plots.py` — Generator 9 grafik EDA high-DPI (160 DPI).
- `src/eda/run.py` — CLI entry point `python -m src.eda.run`.
- `src/ml/__init__.py`
- `src/ml/features.py` — Feature engineering teks murni dengan guard anti-leakage dan audit `missing aspect` vs `neutral 0.0`.
- `src/ml/classify.py` — Pipeline Nested Stratified 5-Fold CV, evaluasi 5 model, ablasi, sensitivitas, 5 jalur evaluasi terpisah, serialisasi model, dan CLI `python -m src.ml.classify`.
- `src/ml/plots.py` — Generator 4 grafik evaluasi model klasifikasi.
- `tests/test_eda.py` — 7 automated tests untuk modul EDA (termasuk uji populasi 340 pemain & label manual).
- `tests/test_ml.py` — 6 automated tests untuk anti-leakage, nested CV, sinkronisasi metrik `sklearn`, joblib round-trip, dan pemisahan 5 jalur evaluasi.

### C. Artefak Output yang Dihasilkan
- **Tabel EDA (`reports/eda/`):** 26 file CSV (`dataset_inventory.csv`, `schema_profile.csv`, `numeric_summary.csv`, `categorical_summary.csv`, `outliers.csv`, `target_distribution.csv`, `position_comparison.csv`, `club_distribution.csv`, `stratification_matrix.csv`, `quartile_performance.csv`, `population_benchmarks.csv`, `population_representativeness.csv`, `population_club_distribution.csv`, `population_correlations.csv`, `aspect_corpus.csv`, `aspect_heatmap.csv`, `source_breakdown.csv`, `evidence_bias.csv`, `text_length_stats.csv`, `correlation_matrix_spearman.csv`, `correlation_matrix_pearson.csv`, `pairwise_correlations.csv`, `aspect_performance.csv`, `binary_target_tests.csv`, `discrepancy_players.csv`, `players_eda_master.csv`) + `eda_summary.json`.
- **Visualisasi EDA (`reports/figures/eda/`):** `01_profiling_missingness_and_target.png` s.d. `09_population_vs_sample_and_rating.png`.
- **Tabel Evaluasi Klasifikasi (`reports/classification/`):** `classification_dataset.csv`, `model_comparison.csv`, `fold_metrics.csv`, `confusion_matrices.csv`, `oof_predictions.csv`, `feature_importance.csv`, `error_analysis.csv`, `sensitivity_ablation.csv`, `classification_reports.json`, `evaluation_tracks_summary.json`.
- **Visualisasi Klasifikasi (`reports/figures/classification/`):** `01_model_comparison_and_overfitting.png`, `02_confusion_matrices.png`, `03_feature_importance.png`, `04_ablation_and_sensitivity.png`.
- **Integrasi Dashboard:** `reports/dashboard/eda_ml_summary.json`.
- **Model Terlatih Lokal (`models/`, gitignored):** `classification_best_pipeline.joblib`, `classification_all_pipelines.joblib`, `model_metadata.json`.

---

## 4. Ringkasan Hasil Eksperimen Aktual

Seluruh angka di bawah berasal langsung dari eksekusi mode `processed_parquet`:

- **Populasi & Keterwakilan Sampel (`reports/eda/population_representativeness.csv`):** Populasi 340 pemain (288 ber-rating) vs sampel terkunci 70 pemain. Seluruh 5 variabel kontinu lolos uji Mann-Whitney U dan 2-Sample KS ($\alpha = 0{,}05$): `market_value_m` ($p_\text{MW}=0{,}254$, $p_\text{KS}=0{,}537$), `minutes` ($p_\text{MW}=0{,}217$, $p_\text{KS}=0{,}357$), `avg_rating` ($p_\text{MW}=0{,}489$, $p_\text{KS}=0{,}816$), `rating_pos_zscore` ($p_\text{MW}=0{,}521$, $p_\text{KS}=0{,}202$), dan `age_years` ($p_\text{MW}=0{,}633$, $p_\text{KS}=0{,}506$).
- **Korelasi Utama (`reports/eda/population_correlations.csv`, `pairwise_correlations.csv`):**
  - Populasi ber-rating ($n=288$): Harga pasar vs rating FotMob $\rho = +0{,}394$ ($p < 0{,}0001$); usia vs harga pasar $\rho = -0{,}489$ ($p < 0{,}0001$), namun usia vs rating hanya $\rho = +0{,}062$ ($p = 0{,}295$).
  - Sampel eligible ($n=55$): `text_quality_score` vs rating z-score $\rho = +0{,}251$ ($p = 0{,}065$); `text_quality_score` vs harga $\rho = +0{,}059$ ($p = 0{,}668$); volume YouTube vs rating $\rho = +0{,}490$ ($p = 0{,}0001$); aspek paling informatif adalah `passing` ($n=38$, $\rho = +0{,}507$, $p = 0{,}0012$, MW $p = 0{,}0003$).
- **Klasifikasi Supervised (`reports/classification/model_comparison.csv`, $n=55$: 23 positif / 32 negatif, 42 fitur):**

| Model | OOF Macro-F1 | Precision (+) | Recall (+) | F1 (+) | Accuracy | Fold Mean ± SD | Overfit Δ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression (L2) | **0,7585** | 0,7083 | 0,7391 | 0,7234 | 0,7636 | 0,7521 ± 0,0558 | +0,1537 |
| Linear SVM | **0,7585** | 0,7083 | 0,7391 | 0,7234 | 0,7636 | 0,7521 ± 0,0558 | +0,1677 |
| Random Forest (Constrained) | 0,6970 | 0,6667 | 0,6087 | 0,6364 | 0,7091 | 0,6950 ± 0,1246 | +0,2247 |
| Dummy (Stratified) | 0,3969 | 0,2667 | 0,1739 | 0,2105 | 0,4545 | 0,3976 ± 0,1831 | -0,0056 |
| Dummy (Most Frequent) | 0,3678 | 0,0000 | 0,0000 | 0,0000 | 0,5818 | 0,3673 ± 0,0197 | +0,0005 |

- **Ablasi & Sensitivitas (`reports/classification/sensitivity_ablation.csv`):**
  - `pure_sentiment_aspect` (38 fitur, tanpa volume/YouTube): Macro-F1 turun ke **0,5768** (Linear SVM) / **0,5728** (LR) — masih di atas baseline (+0,180), sekaligus menunjukkan pengaruh kuat fitur volume/atensi media (~0,18 Macro-F1).
  - `compact_top_aspects` (20 fitur): LR naik ke **0,8308** dan Linear SVM ke **0,7932** berkat pengurangan dimensi pada sampel kecil.
  - Sensitivitas bukti cukup (`n_texts >= 30`, $n=48$): RF **0,7000**, LR **0,6643**, Linear SVM **0,6381** vs Dummy Stratified **0,5556**.

---

## 5. Panduan Setup & Cara Menjalankan

### A. Prasyarat Lingkungan

- **Python:** 3.10+ (terverifikasi berjalan mulus di **Python 3.13.7** pada Windows).
- **Dependensi yang benar-benar dibutuhkan untuk jalur offline UAS (`make check`, `make eda`, `make classify`, `make uas-offline`):**
  `pandas>=2.2,<3.0`, `pyarrow`, `numpy`, `scipy`, `scikit-learn>=1.5`, `matplotlib>=3.9`, `joblib`, `PyYAML>=6.0`, `requests>=2.32`, `python-dotenv>=1.0`, `pytest>=8.2`.
- **Catatan versi `pandas`:** `requirements.txt` memaku `pandas>=2.2,<3.0` (lingkungan terverifikasi di mesin ini memakai `pandas 2.2.3`, `scikit-learn 1.6.0`, `pyarrow 26.0.1`, `scipy 1.17.1`, `matplotlib 3.10.9`).
- **Dependensi opsional (hanya jika ingin menjalankan ulang tahap NLP VADER / regenerate HTML dashboard dari `make viz`):**
  `vaderSentiment>=3.3.2` (untuk `make nlp`), `plotly>=5.22` (untuk `make viz`). Keduanya **tidak wajib** untuk menjalankan `make check`, `make eda`, `make classify`, maupun membuka dashboard yang sudah jadi.

### B. Instalasi di Mesin Baru

**Windows (PowerShell):**
```powershell
# 1. Masuk ke root repo dan pindah ke branch kerja
cd "D:\Kuliah\Semester 5\Datmin\moneyball-nlp"
git checkout feat/uas-eda-classification

# 2. (Opsional, disarankan) Buat virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependensi inti untuk jalur offline UAS (EDA + ML + Tests)
pip install "pandas>=2.2,<3.0" pyarrow numpy scipy "scikit-learn>=1.5" "matplotlib>=3.9" joblib "PyYAML>=6.0" "requests>=2.32" "python-dotenv>=1.0" "pytest>=8.2"

# Atau install seluruh requirements.txt jika ingin menjalankan juga make nlp / make viz:
# pip install -r requirements.txt
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### C. Mode Data yang Didukung

1. **Mode Penuh (`processed_parquet` — otomatis aktif jika file lokal ada):**
   Membutuhkan file hasil tim di `data/processed/` (`metrics_numeric.parquet`, `texts_deduped.parquet`, `texts_linked.parquet`, `text_analysis.parquet`, `player_summary.parquet`) dan label manual di `data/interim/labels/` (`_key.csv`, `label_A.csv`..`label_D.csv`).
2. **Mode Fallback Clone Bersih (`dashboard_snapshot` — otomatis aktif bila folder `data/` belum terisi):**
   Hanya membutuhkan file yang dilacak Git (`data/processed/text_sample.parquet` + `reports/dashboard/data.json`). Dapat juga dipaksa secara eksplisit lewat flag `--prefer-snapshot`.

### D. Perintah Menjalankan Program

```powershell
# 1. Validasi config/config.yaml + jalankan seluruh 465 automated tests
make check
# (Tanpa GNU Make di Windows:)
python -m src.validate_config
python -m pytest tests/ -q

# 2. Jalankan EDA penuh (menghasilkan 26 CSV, 9 PNG, dan reports/eda/eda_summary.json)
make eda
# atau:
python -m src.eda.run

# 3. Jalankan Klasifikasi Supervised Nested 5-Fold CV (CSV, 4 PNG, dataset, dan models/*.joblib)
make classify
# atau:
python -m src.ml.classify

# 4. Jalankan seluruh alur UAS offline sekaligus (config + eda + classify)
make uas-offline

# 5. (Opsional) Paksa mode snapshot (tanpa membaca processed parquets)
python -m src.eda.run --prefer-snapshot
python -m src.ml.classify --prefer-snapshot
```

### E. Cara Membuka Demo Dashboard Lokal

Dashboard bersifat statis (*client-side*) sehingga cukup dijalankan dengan server HTTP lokal agar browser mengizinkan `fetch("data.json")` dan `fetch("eda_ml_summary.json")`:

```powershell
python -m http.server 8000
```

Lalu buka di browser: **`http://localhost:8000/reports/dashboard/`** (Tab 1–4 menampilkan Moneyball Screener, Peta Visual, Overhyped, Metodologi; **Tab 5 `EDA & Klasifikasi`** menampilkan hasil eksperimen klasifikasi, ablasi, 5 jalur evaluasi terpisah, dan galeri grafik high-DPI).

### F. Cara Memuat Ulang Pipeline Model Terlatih (`.joblib`)

```python
import joblib
import json
import pandas as pd

pipe = joblib.load("models/classification_best_pipeline.joblib")
meta = json.loads(open("models/model_metadata.json", encoding="utf-8").read())
df = pd.read_parquet("data/processed/classification_dataset.parquet")

preds = pipe.predict(df[meta["feature_columns"]])
probs = pipe.predict_proba(df[meta["feature_columns"]])[:, 1]
```

> **Catatan keamanan:** Jangan pernah menyimpan `YOUTUBE_API_KEY` atau kredensial lain ke dalam kode, commit, atau dokumen. Kredensial hanya diletakkan di `.env` (sudah masuk `.gitignore`) dan **tidak diperlukan** untuk menjalankan `make uas-offline` maupun `make check`.
