#!/usr/bin/env bash
# Demo skenario kegagalan aman: 30% order_id dirusak DI MEMORI (data asli tidak berubah).
# Pipeline harus gagal di task `validate`, mengirim alert, lalu pulih pada run berikutnya.
set -euo pipefail

DAG=olist_delivery_pipeline
EXEC="docker compose exec -T airflow-scheduler"

echo "== 1. Picu run dengan data rusak =="
$EXEC airflow dags trigger "$DAG" --run-id "fail_demo_$(date +%s)" --conf '{"simulate_failure": true}'
echo "Tunggu ~1-2 menit (1 retry otomatis), lalu cek:"
echo "  - UI Airflow http://localhost:8080 -> task validate berwarna merah"
echo "  - Notifikasi Discord (jika DISCORD_WEBHOOK_URL diisi)"
echo "  - Karantina : ls data/quarantine/ && cat reports/validation_summary.json"
echo
echo "== 2. Pemulihan: picu run normal =="
echo "  $EXEC airflow dags trigger $DAG"
