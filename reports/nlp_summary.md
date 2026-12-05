# Ringkasan Analisis NLP (Tahap D)

Dihasilkan oleh `src/nlp/analyze.py` (`make nlp`). Model: VADER + `FOOTBALL_LEXICON` + `mask_alias` + kamus 8 aspek (`config/config.yaml`).

## Ringkasan Korpus Kalimat

- Total kalimat dianalisis: **4132** (70 pemain)
- Rata-rata skor sentimen VADER: **+0.174**
- Kalimat bermuatan aspek (`is_aspect_bearing=True`): **560** (**13.6%**)
- Distribusi sentimen: positive=**2154**, neutral=**1000**, negative=**978**

## Cakupan 8 Aspek

| Aspek | Kalimat Cocok | Rata-rata Sentimen |
|---|---:|---:|
| `finishing` | 283 | +0.237 |
| `passing` | 112 | +0.163 |
| `defending` | 46 | +0.127 |
| `stamina` | 22 | +0.198 |
| `dribbling` | 31 | +0.136 |
| `pace` | 45 | +0.253 |
| `positioning` | 71 | +0.247 |
| `mentality` | 47 | +0.218 |

## Skema & Numeric Cap (Tier 1)

- `text_analysis.parquet`: **14** kolom, **2** numerik (**14.3%** ≤ 20%).
