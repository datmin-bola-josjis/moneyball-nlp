# Keterbatasan Proyek dan Peluang Peningkatan Hasil Data Mining

Dokumen ini merangkum secara jujur seluruh hal yang **belum selesai**, **masih menjadi keterbatasan metodologis/data**, serta **rekomendasi konkret** yang dapat meningkatkan validitas dan kualitas hasil proyek **Moneyball NLP (Premier League 2025/26)**.

> **Batasan klaim proyek (`AGENTS.md`):**
> - **Teks mengindikasikan kualitas, angka memvalidasi performa, harga menunjukkan peluang.** Temuan berbasis teks bersifat indikatif, bukan pembuktian kausal.
> - Istilah **"hidden gem"** di Premier League dibaca sebagai pemain ***underrated*** (berharga relatif rendah namun performanya di atas median posisi), bukan pemain yang sama sekali tidak dikenal publik.
> - Daftar **overhyped** adalah **analisis sekunder (*avoid list*)**, bukan hasil utama yang setara dengan kandidat undervalued.
> - Kandidat yang pujian teksnya tidak sejalan dengan rating aktual dilaporkan apa adanya sebagai temuan kontras, bukan dibuang.

Seluruh angka di bawah ditelusuri langsung ke artefak di `reports/eda/`, `reports/classification/`, `data/processed/`, dan `data/interim/labels/`.

---

## 1. Apa yang Belum Selesai atau Belum Tersedia

| Item | Status Saat Ini | Dampak terhadap Proyek |
|---|---|---|
| **Evaluasi relevansi retrieval manual (sampel aktif 70 pemain)** | **0/100** label manusia di `review_relevance.csv` & `review_relevance_youtube.csv` (hasil 94% lama berstatus `SUPERSEDED` karena berasal dari sampel sebelum re-lock). | Gate pilot PRD §11 ($\ge 85\%$ relevansi retrieval) belum terverifikasi secara formal untuk korpus aktif; Jalur Evaluasi 1 tetap berstatus `UNMEASURED_SUPERSEDED`. |
| **Hitungan volume pembicaraan pra-kuota (*pre-quota buzz*)** | Tidak tersedia file `--buzz-counts` hasil agregasi `posts/search/aggregate` untuk seluruh 70 pemain terkunci. | Karena **73%** pemain menyentuh batas kuota scraping (`n_texts >= 60`), `buzz_percentile` dikosongkan (`NA`) sehingga `hidden_gem_flag` dan `overhyped_flag` tidak dapat diaktifkan secara valid. |
| **Data mentah FotMob (`data/raw/fotmob/`)** | Tidak tersedia di komputer lokal maupun anggota tim. | `make population` dan `make metrics` tidak dapat dijalankan ulang dari JSON mentah (1 test opsional di `tests/` tetap di-skip). Meski tidak menghambat EDA/ML (karena `metrics_numeric.parquet` 340×32 sudah lengkap), reproduksibilitas penuh dari raw API belum tercapai. |
| **JSONL raw/interim Reddit & YouTube pasca-relock** | `texts_reddit_full.jsonl` (overlap 24/70) dan `texts_youtube_full.jsonl` + `data/raw/youtube/` (overlap 17/70) yang ada di disk berasal dari run pra-relock 2026-11-12/13. | `make dedupe` dari file JSONL tidak mereproduksi korpus pasca-relock 70 pemain. Seluruh korpus pasca-relock untungnya sudah tersimpan utuh di `data/processed/texts_deduped.parquet` (8.955 baris) dan `data/raw/1_raw_data.csv`. |
| **Selisih minor versi parquet teks (`pra-unify` vs `pasca-unify`)** | `texts_deduped.parquet` memiliki 8.955 baris (6.994 Reddit + 1.961 YouTube), sedangkan `reports/dedupe.md` & `reports/dashboard/data.json` mencatat 8.979 baris (+24 kalimat YouTube). | Pasca filter `resolve.py`, korpus berisi 4.108 kalimat vs 4.132 kalimat di `data.json` (selisih maks `text_quality_score` 0,03; `n_texts` 4.334 komentar dan kandidat undervalued `Rodrigo Bentancur` tetap identik 70/70). |
| **Paket Python opsional (`vaderSentiment`, `plotly`)** | Belum terpasang di lingkungan Python lokal; sumber teks **artikel scouting** & **transkrip YouTube** masih minimal/dinonaktifkan di config. | `make nlp` dan `make viz` belum bisa dijalankan ulang tanpa memasang kedua paket tersebut (namun seluruh output EDA, klasifikasi ML, dan dashboard tetap berjalan offline). |

---

## 2. Keterbatasan Metodologis, Data, dan Pemodelan

### A. Cakupan Sampel, Liga, dan Musim
- **Sampel teks terbatas ($\pm 70$ pemain, bukan seluruh liga):** Dari 340 pemain Premier League 2025/26, korpus teks hanya mencakup 70 pemain terkunci (20,6%). Setelah mengeluarkan 10 pemain tanpa rating FotMob (`<NA>`) dan 6 pemain ber-`bukti tidak cukup` (`n_texts < 10`; 1 beririsan), eksperimen klasifikasi hanya menyisakan **$n = 55$ pemain** (23 di atas median, 32 pada/di bawah median), dan kohort sensitivitas `bukti cukup` (`n_texts >= 30`) hanya **$n = 48$ pemain**.
- **Satu klub tidak terwakili dalam sampel teks:** Strategi sampling berstrata `position_group × price_quartile` berhasil menjaga keterwakilan statistik (lolos uji Mann-Whitney & KS pada seluruh 5 variabel kontinu), tetapi tidak memaksa kuota per klub sehingga **19 dari 20 klub** terwakili dan **Bournemouth** memiliki 0 pemain di sampel terkunci (`reports/eda/club_distribution.csv`).
- **Satu liga & satu musim:** Analisis terbatas pada Premier League 2025/26 berbahasa Inggris. Pola bahasa fans, dinamika harga pasar, dan performa model tidak otomatis tergeneralisasi ke liga lain (mis. Bundesliga, Serie A, Championship) atau musim berbeda.
- **Ketiadaan rating pada 10/70 sampel (52/340 populasi):** Pemain dengan menit bermain/data rating FotMob belum memenuhi syarat memiliki `rating_above_median = <NA>` (termasuk kandidat awal `Victor Nilsson Lindelöf`) dan tidak boleh diimputasi agar tidak memalsukan target.

### B. Keterbatasan Pemodelan NLP (VADER & Kamus Aspek)
- **Akurasi sentimen VADER masih 52,0% (di bawah target PRD 75%):** Hasil evaluasi manual 98 kalimat valid (`data/interim/labels/`, Macro-F1 = **0,497**, Cohen's $\kappa$ sentimen = **0,648**) menunjukkan VADER berbasis leksikon umum sering salah membaca:
  - **Sarkasme dan ironi fans** (mis. pujian pura-pura terhadap pemain yang tampil buruk).
  - **Slang dan idiom sepak bola Inggris** (kata bernuansa negatif di bahasa umum yang justru bermakna pujian di sepak bola, atau kritik taktis halus yang terbaca netral/positif).
  - **Kalimat campuran multi-pemain (*crowded sentences*)** di mana pujian untuk satu pemain tercampur dengan kritik terhadap rekan setimnya dalam satu kalimat.
- **Recall ekstraksi aspek masih rendah (28,2%) & sangat timpang antar-aspek:** Evaluasi manual kamus kata kunci 8 aspek mencatat presisi **52,4%** dan recall **28,2%** (TP=22, FP=20, FN=56). Dari 4.108 kalimat valid, hanya **558 kalimat (13,6%)** yang memuat kata kunci aspek (`reports/eda/eda_summary.json`). Distribusinya sangat berat sebelah ke `finishing` (282 sebutan, 59/70 pemain) dan `passing` (111 sebutan, 43/70 pemain), sementara `stamina` (22 sebutan, 16/70 pemain) dan `dribbling` (31 sebutan, 16/70 pemain) sangat jarang muncul sehingga rawan *noise* saat digunakan sebagai fitur.
- **Recall *entity linking* tidak terukur:** Presisi *entity linking* sangat tinggi (**98,0%**, 98/100; lolos target $\ge 85\%$), namun recall tidak dapat diukur karena kalimat yang dibuang oleh filter alias Stage B tidak ikut masuk sampel evaluasi. Selain itu, nilai $\kappa = 0{,}00$ pada 12 item bersama untuk *entity linking* terjadi karena paradoks prevalensi (11/12 bulat dinilai `'y'`).

### C. Bias Volume, Atensi Media, dan Ketidaksesuaian Persepsi vs Angka
- **Bias popularitas & atensi media (khususnya YouTube):** Jumlah kalimat YouTube per pemain meningkat **11 kali lipat** dari kuartil harga termurah Q1 (rata-rata 2,3 kalimat) ke kuartil termahal Q4 (26,1 kalimat), dan berkorelasi kuat dengan harga pasar ($\rho = +0{,}450$, $p = 0{,}0006$) maupun rating aktual ($\rho = +0{,}490$, $p = 0{,}0001$). Sebaliknya, sentimen murni (`text_quality_score`) hampir tidak berkorelasi dengan harga ($\rho = +0{,}059$, $p = 0{,}668$).
- **Sentimen YouTube vs Reddit berbeda signifikan:** Kalimat YouTube secara statistik lebih pendek (median 15 kata vs Reddit 18 kata; MW $p < 0{,}0001$) dan lebih positif (rata-rata VADER $+0{,}232$ vs Reddit $+0{,}158$; MW $p = 0{,}00001$). Pemain yang jarang dibahas di YouTube cenderung kehilangan dorongan sentimen positif dan sinyal volume.
- **Rasio validasi kandidat undervalued Stage E masih rendah (1/3 = 33,3%):** Dari 4 kandidat awal berharga murah & TQS tinggi, 1 tidak ber-rating (`Victor Nilsson Lindelöf`), 2 ber-rating di bawah median (`Gabriel Gudmundsson`, `Brenden Aaronson`), dan hanya **1 tervalidasi** di atas median (`Rodrigo Bentancur`, €23,4M, rating FotMob 7,09, $z = +0{,}391$). Angka 33,3% berada di bawah tolok ukur kegunaan PRD §11 ($\ge 60\%$), mengindikasikan bahwa pujian emosional fans pada pemain klub papan bawah/promosi sering kali bersifat suportif meski rating pertandingan rendah.

### D. Keterbatasan Eksperimen Supervised Classification (`rating_above_median`)
- **Risiko overfitting akibat rasio fitur terhadap sampel ($p = 42, n = 55$):** Meskipun telah memakai Nested Stratified 5-Fold CV dan regularisasi, celah *train–val* Macro-F1 masih cukup lebar: **+0,154** (Logistic Regression), **+0,168** (Linear SVM), dan **+0,225** (Random Forest). Hal ini diperkuat oleh uji ablasi `compact_top_aspects` (20 fitur) yang menaikkan Macro-F1 LR dari 0,759 menjadi **0,831** karena variansi fitur aspek jarang tereduksi.
- **Pengaruh besar fitur volume/sumber (*media-attention confound*):** Saat fitur volume dan komposisi sumber (`n_texts`, `total_sentences`, `youtube_share`, `sentences_per_comment`) dikeluarkan pada uji ablasi `pure_sentiment_aspect` (38 fitur), OOF Macro-F1 turun sekitar **0,18 poin** (LR: 0,759 → 0,573; Linear SVM: 0,759 → 0,577). Artinya, meskipun sentimen & aspek murni masih lebih baik dari baseline Dummy Stratified (0,397), kekuatan klasifikasi penuh banyak ditopang oleh pola atensi media.
- **Pola kesalahan prediksi (`reports/classification/error_analysis.csv` — 7 FP & 6 FN pada Logistic Regression):**
  - *False Positive (7 pemain):* Pemain dengan volume diskusi/YouTube tinggi atau pujian suportif fans tetapi rating aktual rendah, seperti `Guglielmo Vicario` ($z=-2{,}09$, 100 komentar, 39% YouTube), `Brian Brobbey` ($z=-0{,}90$, 99 komentar), `Wesley Fofana` ($z=-0{,}30$, 83 komentar), `Brenden Aaronson`, dan `Gabriel Gudmundsson`.
  - *False Negative (6 pemain):* Pemain berkinerja solid di atas median yang relatif sepi liputan YouTube atau jarang dipuji secara eksplisit, seperti `Dean Henderson` ($z=+0{,}39$, 18 komentar, 0% YouTube), `Karl Darlow` ($z=+0{,}68$, 1,8% YouTube), `Diego Gómez` ($z=+0{,}38$, TQS 0,036), dan `Trai Hume` ($z=+0{,}13$, 0% YouTube).
- **Sensitivitas terhadap kohort bukti cukup (`n>=30`, $n=48$):** Ketika 7 pemain `bukti terbatas` dikeluarkan, performa model linear turun (LR: 0,759 → 0,664; Linear SVM: 0,759 → 0,638) karena variasi fitur `n_texts` menyempit.

---

## 3. Rekomendasi Peningkatan untuk Memperbagus Hasil

Disusun berdasarkan rasio dampak terhadap kualitas data mining vs tingkat usaha implementasi:

### Prioritas 1 — Perbaikan Cepat & Validitas Akademik (Dampak Tinggi, Usaha Rendah)
1. **Lengkapi pelabelan manual relevansi retrieval (100 teks sampel aktif):** Mengisi `review_relevance.csv` (Reddit) dan `review_relevance_youtube.csv` (YouTube) terhadap sampel 70 pemain terkunci agar Jalur Evaluasi 1 terukur nyata dan gate PRD $\ge 85\%$ terjawab.
2. **Aktifkan hitungan *pre-quota buzz* untuk membuka `hidden_gem_flag` dan `overhyped_flag`:** Gunakan endpoint agregasi Arctic Shift (`posts/search/aggregate`) dan hitungan total komentar video YouTube sebelum pemotongan kuota 60/40, lalu kirim lewat `python -m src.score.rank --buzz-counts <csv>`.
3. **Pisahkan sinyal kualitas teks dari bias popularitas dalam evaluasi klasifikasi:** Laporkan secara paralel model *pure sentiment+aspect* dan model yang mengontrol *volume residual* (atau fitur *within-club / within-position normalized sentiment*) agar model benar-benar mengukur persepsi kualitas, bukan sekadar popularitas media.
4. **Seleksi fitur di dalam inner CV (*nested feature selection*):** Karena $p=42$ terlalu besar untuk $n=55$, tambahkan `SelectKBest` atau L1-regularization (`LogisticRegression(penalty="l1")`) **di dalam `Pipeline` per fold** untuk menekan overfitting secara sistematis tanpa kebocoran data.

### Prioritas 2 — Peningkatan Kualitas NLP (Dampak Sangat Tinggi, Usaha Menengah)
5. **Ganti atau komparasikan VADER dengan model transformer ter-pretrained / domain sosial:** Mengingat akurasi VADER baru 52,0% (di bawah target 75%), menggantinya dengan model *sentiment classification* modern (mis. `cardiffnlp/twitter-roberta-base-sentiment-latest` atau `DeBERTa` *zero-shot/few-shot*) yang diuji ulang pada 98 kalimat manual berpotensi menaikkan akurasi sentimen secara drastis serta menangkap sarkasme dan idiom sepak bola.
6. **Perbaiki ekstraksi aspek menjadi ABSA (*Aspect-Based Sentiment Analysis*) & ekspansi leksikon sepak bola:** Meningkatkan recall aspek dari 28,2% dengan menambah frasa taktikal domain sepak bola (mis. *progressive passes*, *press resistance*, *ball recovery*, *aerial duels*, *shot-stopping* khusus kiper) atau memakai *zero-shot NLI / target-dependent ABSA* agar sentimen hanya diukur pada klausa yang merujuk langsung ke pemain target (mengatasi *crowded sentences*).
7. **Tambahkan *player-specific aspect weighting* khusus kiper (GK):** Saat ini 8 aspek lebih berat ke pemain outfield (`finishing`, `dribbling`), padahal kiper memiliki dimensi kualitas tersendiri (`shot-stopping`, `distribution`, `command of box`).

### Prioritas 3 — Skala Data, Generalisasi, & Reproduksi Penuh (Dampak Tinggi, Usaha Tinggi)
8. **Perbesar ukuran sampel teks & tambah dimensi lintas-musim (*temporal validation*):** Memperluas sampel teks dari 70 menuju 150–340 pemain (dengan kuota minimal per klub agar tidak ada klub kosong seperti Bournemouth) dan mengumpulkan data 2–3 musim berurutan agar model klasifikasi dapat diuji dengan **temporal split** (latih di musim $t$, uji di musim $t+1$) — standar emas mencegah overfitting di analitik olahraga.
9. **Perkaya sumber teks analitis (transkrip YouTube taktikal & artikel scouting):** Komentar singkat fans di media sosial memiliki *noise* emosional tinggi (mis. dukungan berlebihan terhadap pemain klub promosi). Mengaktifkan ekstraksi transkrip kanal analisis taktikal dan artikel scouting (domain whitelist) akan meningkatkan rasio kalimat bermuatan aspek (saat ini baru 13,6%).
10. **Lengkapi reproduksibilitas penuh dari raw data:** Mengarsipkan cache `data/raw/fotmob/` secara konsisten dan memasang `vaderSentiment` + `plotly` di virtual environment tim agar `make pipeline` (Tahap A–F) dan `make uas-offline` (EDA + ML) dapat dijalankan ulang 100% dari awal hingga akhir.
