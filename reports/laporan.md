# Laporan Analisis CRISP-DM: Pencarian Pemain Undervalued (Premier League 2025/26)

> **Status evaluasi manusia:** Evaluasi entity linking & sentimen (`reports/evaluasi_pemodelan.md`) telah selesai **136/136** label; lembar relevansi retrieval (`review_relevance.csv` Reddit & `review_relevance_youtube.csv`) masih menunggu pelabelan manual. Seluruh temuan bersifat indikatif dan dapat direproduksi lewat `make link nlp score viz`.

## 1. Latar Belakang dan Pertanyaan Riset

Klub dengan anggaran terbatas membutuhkan cara menyaring pemain berharga terjangkau sebelum berinvestasi lebih jauh. Pertanyaan riset utama: **apakah sinyal kualitas dari teks (sentimen per aspek) dapat mengindikasikan pemain berharga murah yang performanya konsisten di angka?** Teks menentukan skor kualitas, sedangkan data numerik FotMob berperan sebagai harga (`market_value_eur`) dan validator performa (`rating_pos_zscore` / `rating_above_median`).

## 2. Pemahaman Data dan Pengumpulan

- **Populasi numerik (`players.parquet`, `metrics_numeric.parquet`):** 340 pemain Premier League 2025/26 (20 klub, menit main ≥ 900) dari FotMob. Sebanyak 288 pemain memiliki rating di `rating.json` dan 52 pemain bernilai `<NA>`.
- **Sampel teks terkunci (`text_sample.parquet`):** 70 pemain berstrata per `position_group × kuartil harga` (`seed=20252026`), dengan 10 pemain sampel berstatus `<NA>` di `rating.json`.
- **Retrieval & dedupe (`texts_deduped.parquet`):** 8979 baris gabungan Reddit (Arctic Shift) dan YouTube (5 kanal whitelist).

## 3. Preprocessing dan Entity Linking (Tahap C)

Skrip `src/link/resolve.py` (`make link`) membersihkan URL, menjaga filter bahasa/panjang/bot serta tabrakan nama negatif, menghitung `link_confidence` per kalimat, dan menyisakan **8466** baris di `texts_linked.parquet` dengan **4132** kalimat unik (Reddit=3216, YouTube=916).

## 4. Pemodelan NLP dan Skoring (Tahap D–E)

- **Sentimen & Aspek (`src/nlp/analyze.py`):** VADER + `FOOTBALL_LEXICON` + `mask_alias` menghasilkan rata-rata skor compound **+0.174** pada 4132 kalimat, dengan **560** kalimat (**13.6%**) cocok terhadap kamus 8 aspek.
- **Skor Kualitas Teks (`src/score/rank.py`):** Dihitung murni dari sentimen kalimat dengan bobot sumber, `link_confidence`, bobot relevansi aspek posisi (`1.5x`), dan *shrinkage* ke prior posisi (`k=10`).
- **Kecukupan bukti:** `bukti cukup` (≥ 30 komentar) = **57** pemain; `bukti terbatas` (10–29) = **7**; `bukti tidak cukup` (< 10) = **6** (tidak dinilai di tabel publik).

## 5. Evaluasi (PRD §11)

- **Entity linking (100 kalimat manual):** presisi **98.0%** (98/100, 95% CI 93.0%–99.4%, target ≥ 85% tercapai).
- **Sentimen VADER (98 kalimat valid):** akurasi **52.0%** (51/98, 95% CI 42.3%–61.7%, macro-F1 `0.497`, di bawah target ≥ 75%).
- **Aspek (kamus kata kunci):** presisi **52.4%**, recall **28.2%**; kesepakatan sentimen antar-anotator Cohen's κ = **0.61** (κ membahas pemain = **0.00** akibat *kappa paradox* pada prevalensi `y` ~98%, di mana $p_e \approx 1$).
- **Metrik bukti utama:** dari **4** kandidat awal sinyal teks + harga (`bukti cukup`), **1** berstatus `<NA>` (*tidak ada rating*) dan **1/3 (33.3%)** kandidat tervalidasi berada di atas median rating posisi.

## 6. Hasil Utama dan Kasus Kontras

- **Kandidat undervalued tervalidasi:** **1** pemain (ambang tidak diubah setelah melihat hasil, Aturan 16).
- **Korelasi buzz vs harga pasar:** Spearman ρ = **+0.48** antara `n_texts` dan `market_value_eur`.
- **Buzz & Avoid List:** mayoritas pemain mentok pada kuota scraping (60 komentar), sehingga `buzz_percentile` dan `overhyped_flag` sengaja dikosongkan agar tidak menghasilkan peringkat palsu.

### Kandidat Awal (Teks + Harga)

| Pemain | Klub | Pos | Teks | Skor Teks | Rating z-score | Validasi Rating | Aspek Unggulan |
|---|---|---|---:|---:|---:|---|---|
| Gabriel Gudmundsson | Leeds United | DEF | 51 | +0.293 | -0.78 | di bawah median | — |
| Victor Nilsson Lindelöf | Aston Villa | DEF | 60 | +0.273 | — | tidak ada rating | — |
| Brenden Aaronson | Leeds United | MID | 65 | +0.250 | -0.92 | di bawah median | stamina(+0.58, n=3) |
| Rodrigo Bentancur | Tottenham Hotspur | MID | 60 | +0.213 | +0.39 | di atas median | passing(+0.33, n=4) |

### Ringkasan EDA & Keterwakilan Sampel (`src/eda/`)

- **Uji keterwakilan sampel (70 vs 270 populasi):** seluruh 5 variabel kontinu lolos uji Mann-Whitney U & 2-Sample KS (α = 0.05).
- **Aspek paling informatif:** `passing` (Spearman ρ = **+0.000** terhadap `rating_pos_zscore`).

### Klasifikasi Supervised `rating_above_median` (Nested Stratified 5-Fold CV, `src/ml/`)

| Model | OOF Macro-F1 | 95% Bootstrap CI | p vs Dummy | Accuracy | Overfit Δ |
|---|---:|---|---:|---:|---:|
| Linear SVM | 0.7585 | [0.647, 0.870] | 0.0000 | 0.7636 | +0.1537 |
| Logistic Regression (L2) | 0.7413 | [0.626, 0.853] | 0.0000 | 0.7455 | +0.1772 |
| Logistic Regression (L2 + SelectKBest) | 0.7385 | [0.613, 0.854] | 0.0000 | 0.7455 | +0.1373 |
| Random Forest (Constrained) | 0.7348 | [0.610, 0.863] | 0.0000 | 0.7455 | +0.1740 |
| Dummy (Stratified) | 0.3969 | [0.287, 0.523] | — | 0.4545 | -0.0056 |
| Dummy (Most Frequent) | 0.3678 | [0.312, 0.415] | 0.6830 | 0.5818 | +0.0005 |
- **Uji ablasi (`pure_sentiment_aspect`, tanpa fitur volume/YouTube):** model terbaik (Random Forest (Constrained)) mencapai OOF Macro-F1 **0.5967**, mengindikasikan adanya pengaruh atensi media di samping sinyal sentimen murni.
- **5 Jalur Evaluasi Terpisah:** Track 1 Retrieval (0/100), Track 2 Linking (98.0%), Track 3 VADER (52.0%), Track 4 Supervised (Linear SVM: Macro-F1 0.758), Track 5 Kandidat Undervalued (1/3 (33.3%)).
- **Error analysis klasifikasi:** **7** False Positive (volume tinggi/pujian suportif namun rating rendah) dan **6** False Negative (rating solid namun sepi liputan YouTube).

## 7. Keterbatasan dan Kepatuhan Skema

- **Sampel & ruang lingkup:** hanya 70 pemain sampel berstrata pada satu liga (Premier League) dan satu musim (2025/26).
- **Model NLP sederhana:** VADER + kamus 8 aspek hanya mencapai akurasi sentimen 52.0% dan cakupan aspek 13.6%; sarkasme dan slang sepak bola masih sering salah klasifikasi.
- **Bias volume & cakupan sumber:** kuota 60 komentar menyensor variasi buzz; 10/70 pemain sampel tidak tercantum di `rating.json` FotMob (`<NA>`).
- **Istilah:** *hidden gem* di konteks Premier League berarti *underrated*, bukan pemain anonim.
- **Dual-Tier Numeric Cap:** `text_analysis.parquet` 14 kolom (2 numerik ≤ 20%), `player_summary.parquet` 19 kolom (6 numerik = 31.6% ≤ 35%), dan `metrics_numeric.parquet` diisolasi sebagai validator internal.
