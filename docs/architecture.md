# Arsitektur dan Data Flow

## Diagram arsitektur

```mermaid
flowchart LR
    K[(Kaggle: Olist<br/>8 file CSV)] -->|download_data.sh| S[data/source]
    S -->|ingest<br/>watermark + parquet| R[(data/raw<br/>Parquet)]
    R -->|validate<br/>kontrak data| V[(data/validated)]
    R -.baris ditolak.-> Q[(data/quarantine<br/>+ reject_reason)]
    V -->|transform<br/>cleaning| C[(data/clean)]
    C -->|load_warehouse<br/>SQL| W[(DuckDB<br/>stg_* -> dim_* / fact_* -> mart)]
    W -->|dq_checks| W
    W --> E[EDA<br/>reports/figures]
    W --> M[Model RF<br/>prediksi keterlambatan]
    M -->|analytics_delivery_predictions| W
    subgraph Airflow
        direction LR
        T1[ingest] --> T2[validate] --> T3[transform] --> T4[load_warehouse] --> T5[dq_checks] --> T6[eda] --> T7[train_model] --> T8[notify_success]
    end
    T2 -.gagal.-> A[Alert: log + Discord webhook]
    T5 -.gagal.-> A
```

## Lapisan data

| Lapisan | Lokasi | Isi | Format |
|---|---|---|---|
| Source | `data/source/` | CSV asli Kaggle (tidak di-commit) | CSV |
| Raw | `data/raw/` | Salinan apa adanya (semua kolom string) + `_source_file`, `_ingested_at` | Parquet; `orders` dipartisi per bulan |
| Validated | `data/validated/` | Baris lolos kontrak, tipe sudah benar | Parquet |
| Quarantine | `data/quarantine/` | Baris ditolak + kolom `reject_reason` | Parquet |
| Clean | `data/clean/` | Hasil cleaning dan standardisasi | Parquet |
| Warehouse | `data/warehouse/olist.duckdb` | `stg_*`, dimensi, fakta, mart, prediksi | DuckDB |

## Star schema

```mermaid
erDiagram
    dim_customer ||--o{ fact_orders : customer_key
    dim_customer ||--o{ fact_order_items : customer_key
    dim_seller ||--o{ fact_order_items : seller_key
    dim_product ||--o{ fact_order_items : product_key
    dim_date ||--o{ fact_order_items : purchase_date_key
    dim_date ||--o{ fact_orders : purchase_date_key
    fact_orders ||--o{ fact_order_items : order_id
```

- `fact_order_items`: grain 1 baris per item pesanan (price, freight_value, item_total).
- `fact_orders`: grain 1 baris per pesanan (agregat item, pembayaran, review, `delivery_days`, `is_late`).
- `mart_delivery_features`: tabel analitik level pesanan untuk model (tanpa kolom yang bocor dari masa depan).
- `analytics_delivery_predictions`: probabilitas prediksi per `order_id` (keterlacakan hasil model).

## Lineage dan keterlacakan

1. Setiap baris raw membawa `_source_file` dan `_ingested_at`.
2. `reports/validation_summary.json` mencatat baris masuk/valid/ditolak per tabel beserta alasan.
3. `reports/cleaning_log.json` mencatat keputusan cleaning (baris dibuang, nilai diimputasi, outlier di-cap).
4. Tabel `meta_run_log` di DuckDB mencatat jumlah baris tiap tabel pada setiap run.
5. `analytics_delivery_predictions.order_id` selalu dapat di-join ke `mart_delivery_features` -> `fact_orders` -> `stg_orders`.

## Alur perubahan kode (CI/CD)

```mermaid
flowchart LR
    A[git commit + push / Pull Request] --> B[GitHub Actions: lint-and-test<br/>ruff + pytest unit + data quality]
    A --> C[dag-test<br/>Airflow DagBag]
    B --> D{lolos?}
    C --> D
    D -- ya --> E[build-and-deploy:<br/>docker compose config + docker build]
    E -- push ke main --> F[Image di GHCR]
    F --> G[Deploy: git pull + docker compose up -d --build]
    D -- tidak --> H[Merge diblokir, perbaiki kode]
```

## Keputusan desain

- **Batch, bukan streaming**: dataset Olist statis (2016-2018); arsitektur batch harian dengan incremental loading berbasis watermark sudah sesuai.
- **DuckDB**: embedded, kolumnar, cukup untuk ~100 ribu pesanan, tanpa server tambahan.
- **Idempotent**: raw `orders` dedup per `order_id`; tabel lain ditimpa; SQL memakai `CREATE OR REPLACE`.
- **Gagal cepat**: jika rasio baris ditolak > `MAX_REJECT_RATIO` (default 5%) task `validate` gagal dan memicu alert.
- **Anti-leakage**: model hanya memakai fitur yang diketahui saat pesanan dibuat/disetujui; split data berdasarkan waktu.
