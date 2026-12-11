# Olist Delivery Pipeline

Pipeline data end-to-end (ingestion -> validasi -> cleaning -> star schema DuckDB -> analisis & model)
yang diorkestrasi Apache Airflow, untuk memprediksi **keterlambatan pengiriman** pesanan e-commerce Olist.
Tugas akhir Praktikum Data Processing Workflow.

> Langkah lengkap dengan semua perintah berurutan ada di **[PANDUAN_LANGKAH.md](PANDUAN_LANGKAH.md)**.

## Masalah analitik
Dapatkah pesanan yang akan terlambat (`delivered > estimated`) diprediksi saat pesanan dibuat/disetujui,
dan faktor apa yang paling berpengaruh?

## Dataset
[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
(Kaggle, CC BY-NC-SA 4.0). Detail sumber, periode, keterbatasan: [docs/dataset_card.md](docs/dataset_card.md).

## Arsitektur
Diagram dan star schema: [docs/architecture.md](docs/architecture.md). Ringkas:

`CSV -> raw (Parquet, incremental) -> validasi kontrak (+karantina) -> cleaning -> DuckDB (dim/fact/mart) -> DQ checks -> EDA -> model`

## Teknologi
Python 3.11, pandas, PyArrow/Parquet, DuckDB, scikit-learn, Apache Airflow 2.10 (LocalExecutor + Postgres),
Docker Compose, GitHub Actions, ruff, pytest.

## Instalasi dan menjalankan (ringkas)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
bash scripts/download_data.sh            # data asli ke data/source (butuh token Kaggle)
python -m src.pipeline                   # jalankan semua tahap tanpa Airflow
```

Dengan Airflow:

```bash
mkdir -p data logs reports && docker compose up -d --build
# UI: http://localhost:8080
docker compose exec -T airflow-scheduler airflow dags trigger olist_delivery_pipeline
```

Terjadwal: setiap hari 02:00 WIB. Demo kegagalan: `bash scripts/failure_demo.sh`.

## Test

```bash
ruff check . && ruff format --check .
pytest tests/unit tests/data_quality -v     # tests/dags berjalan jika Airflow terpasang (di CI)
```

Test memakai CSV sintetis berskema Olist **hanya sebagai fixture**; analisis memakai data asli Kaggle.

## Struktur

```text
dags/            DAG Airflow
src/             ingestion, validation (kontrak + DQ), transformation, modeling, analytics, monitoring
sql/             star schema dan mart (dieksekusi berurutan)
tests/           unit, data_quality, dags
docs/            arsitektur, kamus data, dataset card
reports/         laporan akhir + keluaran pipeline (JSON, figur)
scripts/         unduh data, buat sampel, demo kegagalan
data/sample/     sampel data asli yang dibagikan
```

## Hasil
Isi setelah menjalankan pada data asli (sumber: `reports/model_metrics.json`, `reports/eda_summary.json`):

| Metrik (test set, split temporal) | Logistic Regression | Random Forest |
|---|---|---|
| ROC-AUC | `__ISI__` | `__ISI__` |
| PR-AUC | `__ISI__` | `__ISI__` |
| Recall / Precision | `__ISI__` | `__ISI__` |

## CI/CD
Push/PR -> GitHub Actions (`ruff`, `pytest`, test DAG) -> build image -> push ke GHCR pada `main`.
Deploy: `git pull && docker compose up -d --build`. Tidak ada secret di repo; gunakan `.env` (di-ignore).

