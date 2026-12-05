# Laporan Entity Linking & Final Cleaning (Tahap C)

Dihasilkan oleh `src/link/resolve.py` (`make link`).

## Ringkasan Filter

| Tahap | Jumlah Baris |
|---|---:|
| Masukan (`texts_deduped.parquet`) | 8979 |
| Gugur: bot / spam | 0 |
| Gugur: bukan bahasa Inggris | 96 |
| Gugur: kurang dari `min_words` | 403 |
| Gugur: tabrakan nama negatif (Andre Silva / Morata) | 0 |
| Gugur: parent comment tersaring | 4 |
| Gugur: artikel tanpa konteks klub | 0 |
| Gugur: duplikat `(hash, player_id, unit_type)` | 10 |
| **Lolos (`texts_linked.parquet`)** | **8466** |
| — Unit `sentence` (masukan NLP Tahap D) | 4132 |

## Cakupan Sampel (Unit `sentence`)

- Pemain memiliki ≥ 1 kalimat: **70/70**
- Kalimat ≥ 30: **57** pemain | 10–29: **7** pemain
