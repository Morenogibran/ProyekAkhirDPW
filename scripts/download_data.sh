#!/usr/bin/env bash
# Unduh dataset Olist dari Kaggle ke data/source.
# Prasyarat: pip install kaggle  &&  token API di ~/.kaggle/kaggle.json (chmod 600)
set -euo pipefail

mkdir -p data/source
kaggle datasets download -d olistbr/brazilian-ecommerce -p data/source --unzip
# Dataset ini juga berisi olist_geolocation_dataset.csv (tidak dipakai di proyek ini).
ls -lh data/source
echo "Tanggal unduh: $(date +%F)  <- catat di docs/dataset_card.md"
