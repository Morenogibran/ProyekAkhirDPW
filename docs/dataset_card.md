# Dataset Card: Brazilian E-Commerce Public Dataset by Olist

| Item | Isi |
|---|---|
| Tautan sumber | https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce |
| Pemilik/penerbit | Olist (marketplace Brasil), dipublikasikan di Kaggle |
| Lisensi | CC BY-NC-SA 4.0 (non-komersial, atribusi, share-alike). **Verifikasi ulang di halaman Kaggle saat mengunduh.** |
| Tanggal akses/unduh | `__ISI TANGGAL UNDUH__` |
| Versi/periode data | Pesanan sekitar Sep 2016 - Okt 2018 (isi nomor versi Kaggle saat unduh: `__ISI__`) |
| Unit observasi | Pesanan (`orders`), item pesanan (`order_items`), pembayaran, review, pelanggan, penjual, produk |
| Ukuran | ~99 ribu pesanan, ~112 ribu item |

## File yang dipakai

`olist_orders_dataset.csv`, `olist_order_items_dataset.csv`, `olist_order_payments_dataset.csv`,
`olist_order_reviews_dataset.csv`, `olist_customers_dataset.csv`, `olist_products_dataset.csv`,
`olist_sellers_dataset.csv`, `product_category_name_translation.csv`.
`olist_geolocation_dataset.csv` tidak dipakai.

## Keterbatasan

- Data dianonimkan; nama toko/mitra diganti nama tokoh Game of Thrones, tidak ada identitas individu.
- Hanya sampel pesanan Olist, bukan seluruh e-commerce Brasil; hasil tidak dapat digeneralisasi ke pasar lain.
- Periode berhenti Okt 2018 sehingga pola musiman setelahnya tidak tercakup.
- Tidak ada koordinat jarak penjual-pelanggan yang siap pakai pada pipeline ini (geolokasi tidak dipakai), padahal jarak sangat memengaruhi lama pengiriman.
- Sebagian kolom produk kosong (kategori, dimensi, berat) dan beberapa pesanan tidak punya tanggal terkirim.
- Kolom `product_name_lenght` dan `product_description_lenght` memang bertypo "lenght" pada sumber asli.

## Sampel di repository

`data/sample/` berisi subset acak pesanan dari dataset asli (dibuat dengan `scripts/make_sample.py`),
bukan data buatan. Data penuh tidak di-commit; unduh lewat `scripts/download_data.sh`.
