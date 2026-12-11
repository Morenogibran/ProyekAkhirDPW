# Data Dictionary (warehouse DuckDB)

## dim_customer
| Kolom | Tipe | Keterangan |
|---|---|---|
| customer_key | BIGINT | Surrogate key |
| customer_id | VARCHAR | Business key (per pesanan pada dataset Olist) |
| customer_unique_id | VARCHAR | ID pelanggan unik lintas pesanan |
| zip_code_prefix, city, state | VARCHAR | Lokasi (city huruf kecil, state huruf besar) |

## dim_seller
| Kolom | Tipe | Keterangan |
|---|---|---|
| seller_key | BIGINT | Surrogate key |
| seller_id | VARCHAR | Business key |
| zip_code_prefix, city, state | VARCHAR | Lokasi penjual |

## dim_product
| Kolom | Tipe | Keterangan |
|---|---|---|
| product_key | BIGINT | Surrogate key |
| product_id | VARCHAR | Business key |
| category_name_pt / category_name | VARCHAR | Kategori Portugis / Inggris (`unknown` jika kosong) |
| product_photos_qty | DOUBLE | Jumlah foto (diimputasi median kategori jika kosong) |
| product_weight_g, product_length_cm, product_height_cm, product_width_cm | DOUBLE | Diimputasi dan di-cap pada persentil 99 |
| volume_cm3 | DOUBLE | panjang x tinggi x lebar |

## dim_date
`date_key` (YYYYMMDD), `full_date`, `year`, `quarter`, `month`, `month_name`, `day`, `day_of_week` (1=Senin), `is_weekend`.

## fact_order_items (grain: item pesanan)
`order_id`, `order_item_id`, `customer_key`, `seller_key`, `product_key`, `purchase_date_key`, `order_status`, `price`, `freight_value`, `item_total`.

## fact_orders (grain: pesanan)
| Kolom | Keterangan |
|---|---|
| order_id, customer_key, purchase_date_key, order_status | Identitas dan status |
| order_purchase_timestamp ... order_estimated_delivery_date | Lima stempel waktu siklus pesanan |
| n_items, n_sellers, total_price, total_freight | Agregat item |
| total_payment, max_installments, n_payments, main_payment_type | Agregat pembayaran |
| review_score | Skor review 1-5 (review terbaru per pesanan) |
| delivery_days | Hari dari pembelian sampai diterima pelanggan |
| is_late | 1 jika diterima setelah tanggal estimasi, 0 jika tidak, NULL jika belum diterima |

## mart_delivery_features (tabel analitik utama; hanya pesanan `delivered`)
Fitur: `purchase_month`, `purchase_dow`, `purchase_hour`, `estimated_days`, `approval_hours`, `n_items`, `n_sellers`, `total_price`, `total_freight`, `freight_ratio`, `total_weight_g`, `avg_volume_cm3`, `avg_photos`, `max_installments`, `main_payment_type`, `customer_state`, `seller_state`, `same_state`.
Target: `target_is_late` (0/1).

## analytics_delivery_predictions
`order_id`, `split` (train/test), `predicted_proba`, `actual`.

## meta_run_log
`run_ts`, `table_name`, `row_count` - riwayat jumlah baris per run (bukti lineage/monitoring).

## Kontrak data (ringkas)
Didefinisikan lengkap di `src/validation/contracts.py`: kolom wajib, tipe (str/int/float/datetime `YYYY-MM-DD HH:MM:SS`), rentang (mis. `price >= 0`, `review_score` 1-5), nilai yang diizinkan (`order_status`, `payment_type`), dan kunci unik per tabel.
