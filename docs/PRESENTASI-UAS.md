# Panduan Presentasi UAS — Moneyball NLP (Premier League 2025/26)

Dokumen ini berisi kerangka 10 slide presentasi dan poin jawaban untuk sesi tanya-jawab dosen. Seluruh angka ditelusuri ke `reports/laporan.md`, `reports/classification/model_comparison.csv`, dan `reports/eda/eda_summary.json`.

---

## Kerangka 10 Slide

1. **Judul & Pertanyaan Riset**
   - *Moneyball NLP: Menemukan Pemain Undervalued Premier League 2025/26 dari Sinyal Kualitas Teks.*
   - Prinsip inti: **teks mengindikasikan kualitas, angka memvalidasi performa, harga menunjukkan peluang.**
2. **Arsitektur Pipeline (CRISP-DM End-to-End)**
   - Tahap A (Populasi 340 pemain FotMob, sampel berstrata terkunci 70 pemain) → B (Reddit Arctic Shift + YouTube 5 kanal) → C (`resolve.py`, 4.132 kalimat) → D (VADER + `FOOTBALL_LEXICON` + 8 aspek) → E (Skoring teks murni + validasi rating) → F (Laporan terpadu + Demo Dashboard 5 Tab).
3. **Data Understanding & Uji Keterwakilan Sampel (`src/eda/`)**
   - Sampel 70 pemain vs 270 non-sampel lolos uji Mann-Whitney U & 2-Sample KS di seluruh 5 variabel kontinu ($\alpha = 0{,}05$, `market_value_m` $p_{\text{MW}}=0{,}254$).
   - Temuan bias media: volume YouTube naik **11×** dari kuartil termurah Q1 ke termahal Q4 ($\rho=+0{,}490$ terhadap rating).
4. **Preprocessing, Entity Linking, & Fitur Bebas Kebocoran**
   - Presisi entity linking manual: **98,0%** (98/100, target $\ge 85\%$).
   - Pemisahan tegas *missing aspect* (`NaN`) vs *neutral* (`0,0`) serta pemblokiran fitur bocor (harga, rating, z-score, `text_quality_score`).
5. **Pemodelan NLP & Skoring Teks (Tahap D–E)**
   - VADER + `FOOTBALL_LEXICON` + `mask_alias` mencapai akurasi **52,0%** (51/98, Macro-F1 `0,497`) dan recall aspek **28,2%**.
   - Aspek paling informatif terhadap performa: `passing` ($\rho=+0{,}507$, $p=0{,}0012$).
6. **Eksperimen Klasifikasi Supervised (`rating_above_median`, Nested 5-Fold CV)**
   - Kohort eligible: **$n = 55$** (23 positif, 32 negatif), **42 fitur teks murni**, 1.000× paired bootstrap 95% CI:
     - **Linear SVM:** OOF Macro-F1 **0,7585** `[0,647, 0,870]`, Accuracy **0,7636**, $p = 0{,}0000$ vs Dummy.
     - **Logistic Regression (L2):** **0,7413** `[0,626, 0,853]`.
     - **Logistic Regression (L2 + SelectKBest):** **0,7385** `[0,613, 0,854]`, *overfit gap* terendah (**+0,1373**).
     - **Random Forest (Constrained):** **0,7348** `[0,610, 0,863]`.
     - **Dummy Stratified / Most Frequent:** **0,3969** / **0,3678**.
7. **Uji Ablasi & 5 Jalur Evaluasi Terpisah**
   - Menghapus fitur volume/YouTube (`pure_sentiment_aspect`, 38 fitur) menurunkan Macro-F1 ke ~**0,577** (masih di atas Dummy `0,397`, membuktikan sinyal sentimen murni tetap ada namun ditopang atensi media).
8. **Hasil Utama Kandidat Undervalued (Stage E)**
   - 4 kandidat awal (`tqs ≥ p75`, `value ≤ p40`, `bukti cukup`): **1 tervalidasi di atas median** (**Rodrigo Bentancur**, Tottenham, €23,4M, $z=+0{,}39$), 2 di bawah median (*Gabriel Gudmundsson*, *Brenden Aaronson*), 1 `<NA>` (*Victor Nilsson Lindelöf*). *Hit rate* = **1/3 (33,3%)**.
9. **Demo Dashboard 5 Tab (`reports/dashboard/`)**
   - Tunjukkan Tab 1 (Screener), Tab 2 (Scatter & Heatmap), Tab 4 (Metodologi & Cap Numerik 14,3% / 31,6%), dan Tab 5 (EDA & Klasifikasi Nested CV).
10. **Keterbatasan & Arah Pengembangan**
    - Sampel 70 pemain / 1 liga / 1 musim, VADER 52,0% (target future work: transformer/ABSA), kuota 60 komentar menyensor buzz, dan gate relevansi retrieval masih 0/100.

---

## Tanya-Jawab Kritis Dosen (Defense Sheet)

1. **Kenapa kandidat undervalued tervalidasi cuma 1 (`Rodrigo Bentancur`)?**
   - Pasar EPL sangat efisien, 10/70 sampel tidak punya rating leaderboard (`<NA>`), akurasi VADER 52%, dan kami **tidak menyetel ulang ambang** setelah melihat hasil (`AGENTS.md` aturan 16).
2. **Kenapa Macro-F1 klasifikasi turun dari `0,759` ke `0,577` saat fitur volume dibuang?**
   - Itu temuan jujur dari uji ablasi: ada *media-attention confound* (pemain bagus lebih sering diliput YouTube), namun sentimen+aspek murni tetap unggul ~0,18 poin di atas Dummy Stratified (`0,397`).
3. **Kenapa `κ = 0,00` di entity linking padahal presisi 98%?**
   - *High-prevalence kappa paradox*: 11/12 baris overlap bulat dinilai `'y'` sehingga peluang kesepakatan acak $p_e \approx 1$.
4. **Bagaimana mencegah *data leakage* di klasifikasi?**
   - Seluruh fitur harga, rating, z-score, flag, dan `text_quality_score` diblokir oleh `assert_no_forbidden_features()`; `SimpleImputer`, `StandardScaler`, dan `SelectKBest` di-fit murni di dalam `Pipeline` per *inner-CV training fold*.
5. **Kenapa VADER tidak langsung diganti Hugging Face?**
   - Prototipe 1 minggu membekukan dependensi tanpa `torch`/`transformers`; keputusan bertahan di VADER dicatat transparan di `docs/decisions.md` dan `docs/keterbatasan.md`.
