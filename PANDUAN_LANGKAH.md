# Panduan Langkah Berurutan - Final Project Data Processing Workflow

Topik: **prediksi keterlambatan pengiriman e-commerce Olist** (dataset Kaggle `olistbr/brazilian-ecommerce`).
Semua perintah dijalankan di terminal **WSL Ubuntu** (atau Linux/macOS) dari folder proyek,
kecuali dinyatakan lain. Ikuti urutannya; tiap fase punya *cek hasil* agar kamu tahu sudah benar.

Kode di repo ini sudah diuji dengan `pytest` (25 test lulus) dan pipeline end-to-end dijalankan pada data
sintetis. **Belum dijalankan pada data Olist asli dan belum diuji di Docker/GitHub Actions**, karena
lingkungan pembuatnya tidak punya akses Kaggle maupun Docker. Jadi angka hasil dan bukti eksekusi harus
kamu hasilkan sendiri dengan langkah di bawah.

---

## Fase 0 - Prasyarat (sekali saja)

```bash
# Versi yang dibutuhkan
python3 --version        # >= 3.10
git --version
docker --version
docker compose version   # Compose v2
```

Jika belum ada (Ubuntu/WSL):

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git unzip
```

Docker: pasang **Docker Desktop** di Windows, lalu aktifkan *Settings -> Resources -> WSL Integration*
untuk distro Ubuntu kamu. Cek dari WSL: `docker run --rm hello-world`.

Siapkan juga: akun **GitHub** dan akun **Kaggle**.

---

## Fase 1 - Siapkan proyek dan environment Python

```bash
# 1. Pindahkan hasil unduhan zip ke home WSL (hindari bekerja di /mnt/c, lambat dan masalah izin)
cd ~
unzip final-project.zip
cd final-project

# 2. Virtual environment + dependensi
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt

# 3. File konfigurasi lokal (JANGAN di-commit)
cp .env.example .env
sed -i "s/^AIRFLOW_UID=.*/AIRFLOW_UID=$(id -u)/" .env
```

**Cek hasil:** `python -c "import pandas, duckdb, sklearn; print('ok')"` mencetak `ok`.

---

## Fase 2 - Unduh dataset asli dari Kaggle

Dataset utama **harus data asli** (bukan buatan sendiri).

```bash
# Cara A - Kaggle CLI
pip install kaggle
# Buat token: kaggle.com -> foto profil -> Settings -> API -> Create New Token
mkdir -p ~/.kaggle
cp /mnt/c/Users/<NAMA_WINDOWS>/Downloads/kaggle.json ~/.kaggle/kaggle.json
chmod 600 ~/.kaggle/kaggle.json
bash scripts/download_data.sh
```

```bash
# Cara B - manual (jika CLI bermasalah)
# Buka https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce -> Download,
# lalu ekstrak ke data/source/
mkdir -p data/source
unzip /mnt/c/Users/<NAMA_WINDOWS>/Downloads/archive.zip -d data/source
```

**Cek hasil:** `ls data/source` menampilkan 9 file CSV (8 dipakai + `olist_geolocation_dataset.csv`).

Catat **tanggal unduh** dan **versi dataset** lalu isi `docs/dataset_card.md` (placeholder `__ISI__`).
Verifikasi juga lisensi yang tertera di halaman Kaggle.

---

## Fase 3 - Buat sampel data yang dibagikan

```bash
python scripts/make_sample.py --n-orders 3000
ls -lh data/sample
```

Sampel ini adalah subset acak dari data asli, ikut di-commit (sedangkan `data/source` tidak).

---

## Fase 4 - Lint dan test

```bash
ruff check . && ruff format --check .
pytest tests/unit tests/data_quality -v
```

**Cek hasil:** semua test lulus; `test_sample_contracts.py` kini tidak di-skip karena `data/sample` sudah ada.
Test DAG dilewati di venv ini karena Airflow tidak terpasang lokal; test itu berjalan di CI (Fase 6).

Simpan keluarannya sebagai bukti:

```bash
mkdir -p reports/evidence
pytest tests/unit tests/data_quality -v 2>&1 | tee reports/evidence/pytest_output.txt
```

---

## Fase 5 - Jalankan pipeline lokal (tanpa Airflow), tahap demi tahap

Berguna untuk memahami tiap tahap dan memastikan data asli lolos validasi sebelum memakai Airflow.

```bash
export PYTHONPATH=.

python -m src.pipeline --stage ingest      # CSV -> data/raw (Parquet, orders incremental)
python -m src.pipeline --stage validate    # kontrak data -> data/validated + data/quarantine
python -m src.pipeline --stage transform   # cleaning -> data/clean + reports/cleaning_log.json
python -m src.pipeline --stage load        # DuckDB: stg_*, dim_*, fact_*, mart
python -m src.pipeline --stage check       # data quality test pada warehouse
python -m src.pipeline --stage eda         # reports/figures/*.png
python -m src.pipeline --stage train       # model + reports/model_metrics.json
```

Atau sekaligus: `python -m src.pipeline`

### Periksa hasil tiap tahap

```bash
# Ringkasan validasi dan cleaning
cat reports/validation_summary.json
cat reports/cleaning_log.json
cat reports/model_metrics.json

# Isi karantina (baris ditolak + alasan)
python - <<'EOF'
import glob, pandas as pd
for f in glob.glob("data/quarantine/*.parquet"):
    df = pd.read_parquet(f)
    print(f, len(df)); print(df["reject_reason"].value_counts().head())
EOF

# Query warehouse
python - <<'EOF'
import duckdb
con = duckdb.connect("data/warehouse/olist.duckdb", read_only=True)
print(con.execute("SHOW TABLES").df())
print(con.execute("SELECT * FROM mart_delivery_features LIMIT 5").df())
print(con.execute("SELECT AVG(is_late) AS late_rate FROM fact_orders").df())
print(con.execute("SELECT * FROM meta_run_log ORDER BY run_ts DESC LIMIT 7").df())
EOF
```

### Buktikan idempotent dan incremental

```bash
python -m src.pipeline --stage ingest     # jalankan lagi: new_rows = 0, tidak ada duplikasi
cat data/state/ingestion_summary.json
python -m src.pipeline                    # seluruh pipeline ulang: hasil sama, tanpa error
python -m src.pipeline --full-refresh --stage ingest   # ingest ulang dari nol
```

### Jika validasi gagal pada data asli

Pipeline berhenti dengan `DataQualityError` bila ada tabel dengan > 5% baris ditolak. Lihat alasan di
`reports/validation_summary.json`, lalu perbaiki aturan di `src/validation/contracts.py` bila memang
aturannya terlalu ketat (jelaskan di laporan), atau naikkan sementara ambang:
`MAX_REJECT_RATIO=0.1 python -m src.pipeline --stage validate`.

Salin bukti:

```bash
cp reports/*.json reports/evidence/ 2>/dev/null || true
```

---

## Fase 6 - Git dan GitHub (CI/CD)

```bash
git init -b main
git config user.name  "Nama Kamu"
git config user.email "email@kamu.com"
git add .
git status        # pastikan .env, data/source, data/warehouse TIDAK ikut
git commit -m "feat: pipeline Olist end-to-end (ingest, validate, DW, model, Airflow)"
```

Buat repository kosong di GitHub (tanpa README), lalu:

```bash
git remote add origin https://github.com/<USERNAME>/<NAMA_REPO>.git
git push -u origin main
```

Buka tab **Actions** di GitHub: workflow `CI-CD` menjalankan `lint-and-test`, `dag-test`, `build-and-deploy`.
Pada push ke `main` image Docker juga dipush ke GHCR memakai `GITHUB_TOKEN` bawaan (tanpa secret manual);
jika job push gagal karena izin, buka *Settings -> Actions -> General -> Workflow permissions -> Read and write*.

### Tunjukkan alur commit -> test -> deploy (bukti CI/CD)

```bash
git switch -c feat/tambah-dokumentasi
echo "" >> README.md
git add README.md && git commit -m "docs: perbarui README"
git push -u origin feat/tambah-dokumentasi
# Di GitHub: buka Pull Request -> lihat CI berjalan -> Merge setelah hijau
git switch main && git pull
```

Ambil tangkapan layar halaman Actions (hijau), daftar job, dan halaman Packages (image GHCR).

> Jika `dag-test` gagal karena versi, ubah angka `2.10.5` dan `3.11` di `ci.yml` dan `Dockerfile` agar sama
> dengan versi Airflow yang kamu pakai.

---

## Fase 7 - Deployment dengan Docker Compose + Airflow

```bash
# Folder harus ada SEBELUM compose, agar dimiliki user kamu (bukan root)
mkdir -p data logs reports
grep AIRFLOW_UID .env        # harus sama dengan hasil `id -u`

docker compose build
docker compose up -d
docker compose ps            # tunggu airflow-webserver & scheduler "running/healthy" (1-3 menit)
```

Buka **http://localhost:8080** (login dari `.env`: `_AIRFLOW_WWW_USER_USERNAME` / `_AIRFLOW_WWW_USER_PASSWORD`;
default `admin`/`admin` bila tidak diisi).

Data asli sudah ada di `./data/source` (volume ter-mount), jadi DAG langsung bisa jalan.

```bash
# Cek DAG terbaca tanpa error import
docker compose exec -T airflow-scheduler airflow dags list
docker compose exec -T airflow-scheduler airflow dags list-import-errors

```

Test integritas DAG (`tests/dags`) dijalankan otomatis oleh GitHub Actions (job `dag-test`).
Di container cukup pastikan `list-import-errors` kosong dan DAG muncul di `dags list`.

### Jalankan manual

```bash
docker compose exec -T airflow-scheduler airflow dags unpause olist_delivery_pipeline
docker compose exec -T airflow-scheduler airflow dags trigger olist_delivery_pipeline
docker compose exec -T airflow-scheduler airflow dags list-runs -d olist_delivery_pipeline
```

Di UI: *DAGs -> olist_delivery_pipeline -> Graph*. Seluruh task harus hijau
(`ingest -> validate -> transform -> load_warehouse -> dq_checks -> eda -> train_model -> notify_success`).

Alternatif tanpa scheduler (sekali jalan, tanpa mencatat run):

```bash
docker compose exec -T airflow-scheduler airflow dags test olist_delivery_pipeline 2026-12-09
```

### Jalankan terjadwal

DAG sudah terjadwal `0 2 * * *` (02:00 WIB tiap hari, `catchup=False`). Buktikan:

```bash
docker compose exec -T airflow-scheduler airflow dags next-execution olist_delivery_pipeline
```

Untuk demo cepat tanpa menunggu malam hari, ubah sementara `schedule="*/5 * * * *"` di
`dags/data_pipeline_dag.py`, tunggu 5 menit sampai ada run bertipe *scheduled*, ambil tangkapan layar,
lalu kembalikan ke `0 2 * * *`.

**Cek hasil:** `ls reports` berisi JSON dan `reports/figures`; `data/warehouse/olist.duckdb` terbentuk.

---

## Fase 8 - Monitoring dan alerting (Discord webhook)

1. Discord: *Server Settings -> Integrations -> Webhooks -> New Webhook -> Copy Webhook URL*.
2. Isi di `.env` (jangan di-commit):

```bash
sed -i "s|^DISCORD_WEBHOOK_URL=.*|DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/XXXX/YYYY|" .env
docker compose up -d      # muat ulang environment
```

Tanpa webhook, alert tetap tercatat di log task (cukup untuk memenuhi "log, webhook, atau kanal lain").

---

## Fase 9 - Demo skenario kegagalan dan pemulihan

Skenario aman: 30% `order_id` dirusak **hanya di memori**, sehingga task `validate` melebihi ambang 5% dan gagal.
Data asli tidak berubah.

```bash
# 1. Picu run dengan kegagalan simulasi
docker compose exec -T airflow-scheduler airflow dags trigger olist_delivery_pipeline \
  --run-id "fail_demo_$(date +%s)" --conf '{"simulate_failure": true}'
```

Amati (ambil tangkapan layar/rekam):
- UI Airflow: task `validate` merah (`up_for_retry` lalu `failed`), task hilir `upstream_failed`.
- Log task `validate`: pesan `DataQualityError: Rasio baris ditolak melebihi ambang 0.05 ...`.
- Discord: pesan `Pipeline gagal | dag=... task=validate ...`.
- Karantina dan ringkasan:

```bash
ls data/quarantine
cat reports/validation_summary.json
```

```bash
# 2. Pemulihan: jalankan run normal; seluruh task kembali hijau
docker compose exec -T airflow-scheduler airflow dags trigger olist_delivery_pipeline
```

Jelaskan saat demo mengapa pulih: kegagalan terjadi **sebelum** data masuk ke warehouse (gate validasi),
tahap hilir tidak berjalan sehingga warehouse lama tetap utuh, dan pipeline idempotent sehingga run ulang aman.

Versi tanpa Docker (cadangan):

```bash
python -m src.pipeline --stage validate --simulate-failure; echo "exit code: $?"   # exit code 1
python -m src.pipeline --stage validate                                            # pulih
```

---

## Fase 10 - Checklist bukti untuk dikumpulkan

| # | Luaran tugas | Bukti / lokasi |
|---|---|---|
| 1 | Repository Git | URL GitHub, riwayat commit |
| 2 | README | `README.md` |
| 3 | Diagram arsitektur + data flow | `docs/architecture.md` (Mermaid tampil otomatis di GitHub) |
| 4 | DAG + bukti eksekusi | `dags/data_pipeline_dag.py`, screenshot Graph/Grid hijau |
| 5 | Sampel data + dokumentasi | `data/sample/`, `docs/dataset_card.md`, `docs/data_dictionary.md` |
| 6 | Kode ingestion, validasi, transformasi, model, analisis | `src/`, `sql/` |
| 7 | Unit test + data quality test | `tests/`, `reports/evidence/pytest_output.txt` |
| 8 | Bukti monitoring/alerting + kegagalan | Screenshot Fase 9, `reports/validation_summary.json` |
| 9 | Bukti CI/CD + deployment | Screenshot GitHub Actions, GHCR, `docker compose ps` |
| 10 | Laporan akhir | `reports/final_report.md` (isi `__ISI__`, ekspor ke PDF) |
| 11 | Presentasi + demo video | Lihat skrip di bawah |

Ekspor laporan ke PDF (opsional):

```bash
sudo apt install -y pandoc texlive-xetex
pandoc reports/final_report.md -o reports/final_report.pdf --pdf-engine=xelatex
```

---

## Fase 11 - Skrip demo video (camera on, wajah terlihat)

1. **Pembuka (30 dtk):** perkenalan, masalah, dataset Olist dan lisensinya.
2. **Arsitektur (1 mnt):** tunjukkan diagram `docs/architecture.md`.
3. **Jalankan pipeline (2-3 mnt):** `docker compose ps` -> trigger DAG -> tunjukkan Graph hijau.
4. **Data (2 mnt):** `data/raw` (Parquet), `reports/validation_summary.json`, `data/quarantine`,
   `data/clean`, query `mart_delivery_features` di DuckDB.
5. **Analisis (2 mnt):** gambar di `reports/figures`, `model_metrics.json`, fitur terpenting,
   insight dan **keterbatasan** (tanpa jarak geografis, data 2016-2018, kelas tidak seimbang).
6. **Kegagalan (2 mnt):** Fase 9 lengkap: gagal -> log/alert -> karantina -> pulih.
7. **Test dan CI/CD (1 mnt):** `pytest` lulus, halaman GitHub Actions hijau.
8. **Penutup (30 dtk):** rekomendasi.

---

## Troubleshooting

| Gejala | Solusi |
|---|---|
| `PermissionError` saat menulis `data/` di container | `sudo chown -R $(id -u):0 data logs reports` lalu `docker compose up -d` |
| `airflow-init` gagal / DB error | `docker compose down -v` lalu `docker compose up -d` (menghapus volume Postgres) |
| `ModuleNotFoundError: src` di Airflow | Pastikan volume `./src` ter-mount dan `PYTHONPATH=/opt/airflow` (sudah di compose) |
| Port 8080 dipakai | Ubah `"8080:8080"` menjadi `"8081:8080"` di compose |
| `Could not acquire lock` DuckDB | Hanya satu proses menulis ke `olist.duckdb`; tutup python/notebook yang membukanya |
| Validasi gagal di data asli | Lihat `reports/validation_summary.json`; sesuaikan kontrak atau `MAX_REJECT_RATIO` dan catat di laporan |
| Build image gagal pada langkah pip | Cek koneksi; versi constraint harus cocok dengan tag image Airflow di `Dockerfile` |
| Model lambat | Kurangi `n_estimators` di `src/modeling/train.py` |

Hentikan semua layanan: `docker compose down` (tambah `-v` untuk menghapus database metadata Airflow).
