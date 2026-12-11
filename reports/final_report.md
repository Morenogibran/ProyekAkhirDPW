# Laporan Akhir - Praktikum Data Processing Workflow

**Judul:** Pipeline Data End-to-End untuk Prediksi Keterlambatan Pengiriman E-Commerce Olist
**Nama/Kelompok:** `__ISI__`  **Tanggal:** `__ISI__`

> Petunjuk: ganti semua `__ISI__` dengan angka dari file di `reports/` setelah pipeline dijalankan
> pada data asli. Jangan menyalin angka dari data sintetis pada test.

## 1. Pendahuluan dan Pertanyaan Analitik
- Masalah: keterlambatan pengiriman menurunkan kepuasan pelanggan.
- Pertanyaan: *Apakah pesanan yang akan terlambat dapat diprediksi saat pesanan dibuat/disetujui, dan faktor apa yang paling berpengaruh?*
- Luaran utama: model klasifikasi biner `target_is_late`.

## 2. Dataset
Ringkas dari `docs/dataset_card.md` (sumber, lisensi, periode, unit observasi, keterbatasan).

## 3. Arsitektur dan Workflow
Tempel diagram dari `docs/architecture.md`, jelaskan tiap task DAG, mekanisme idempotent, watermark, dan alur CI/CD.

## 4. Kualitas Data
Sumber: `reports/validation_summary.json`, `reports/dq_checks_result.json`.

| Tabel | Baris masuk | Valid | Ditolak | Alasan utama |
|---|---|---|---|---|
| `__ISI__` | | | | |

## 5. Keputusan Cleaning dan Dampaknya terhadap Analisis
Sumber: `reports/cleaning_log.json`.

| Keputusan | Jumlah terdampak | Dampak terhadap hasil |
|---|---|---|
| Buang pesanan dengan tanggal terkirim sebelum pembelian | `__ISI__` | Mencegah `delivery_days` negatif dan label `is_late` palsu |
| Buang item/pembayaran/review yatim | `__ISI__` | Menjaga integritas relasi fakta-dimensi |
| Imputasi median kategori untuk dimensi/berat produk | `__ISI__` | Fitur berat/volume tersedia; risiko: mengecilkan variansi |
| Berat 0 g dianggap missing | `__ISI__` | Menghindari fitur berat tidak masuk akal |
| Cap outlier di persentil 99 | `__ISI__` | Mengurangi pengaruh nilai ekstrem pada model |
| Satu review per pesanan (terbaru) | `__ISI__` | Menghindari duplikasi baris saat join |

## 6. Analisis Eksploratif
Sumber: `reports/eda_summary.json`, `reports/figures/*.png`. Sertakan 3-4 gambar dan interpretasi
(tren bulanan, perbedaan antar negara bagian, distribusi lama pengiriman, review vs keterlambatan).

## 7. Model dan Evaluasi
Sumber: `reports/model_metrics.json`, `reports/feature_importance.csv`.
- Split temporal 80/20 (anti-leakage). Baseline: Logistic Regression. Model utama: Random Forest.
- Metrik: ROC-AUC, PR-AUC, precision, recall, F1, lift top-decile (bandingkan dengan prevalensi).
- Analisis: fitur terpenting dan alasannya; kinerja dibanding baseline.

## 8. Monitoring, Alerting, dan Demo Kegagalan
Skenario: `simulate_failure=true` merusak 30% `order_id` di memori -> `validate` gagal (rasio ditolak > 5%) ->
alert log/Discord -> retry otomatis -> pemulihan dengan run normal. Lampirkan tangkapan layar.

## 9. CI/CD
Lampirkan status GitHub Actions (lint, pytest, dag-test, build) dan penjelasan alur commit -> test -> deploy.

## 10. Keterbatasan
- Tanpa jarak geografis penjual-pelanggan; data hanya sampai 2018; kelas tidak seimbang; sampel satu marketplace.

## 11. Rekomendasi
- Tambahkan fitur jarak (geolokasi), tuning ambang keputusan sesuai biaya, pantau drift fitur, jalankan model di production.
