"""Analisis eksploratif: statistik ringkas (JSON) dan visualisasi (PNG) dari warehouse."""

from __future__ import annotations

import json
import logging

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.config import Paths, default_paths  # noqa: E402

log = logging.getLogger(__name__)

COLOR = "#2a6f97"
COLOR_ALT = "#d1495b"


def _save(fig, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def run_eda(paths: Paths | None = None) -> dict:
    paths = paths or default_paths()
    con = duckdb.connect(str(paths.warehouse_path), read_only=True)
    try:
        overall = con.execute(
            """
            SELECT COUNT(*) AS delivered_orders,
                   AVG(is_late) AS late_rate,
                   AVG(delivery_days) AS mean_delivery_days,
                   MEDIAN(delivery_days) AS median_delivery_days,
                   AVG(review_score) AS mean_review
            FROM fact_orders WHERE is_late IS NOT NULL
            """
        ).df()
        monthly = con.execute(
            """
            SELECT strftime(order_purchase_timestamp, '%Y-%m') AS month,
                   COUNT(*) AS orders, AVG(is_late) AS late_rate
            FROM fact_orders WHERE is_late IS NOT NULL
            GROUP BY 1 ORDER BY 1
            """
        ).df()
        by_state = con.execute(
            """
            SELECT c.state, COUNT(*) AS orders, AVG(f.is_late) AS late_rate
            FROM fact_orders f JOIN dim_customer c USING (customer_key)
            WHERE f.is_late IS NOT NULL
            GROUP BY 1 HAVING COUNT(*) >= 20 ORDER BY late_rate DESC LIMIT 10
            """
        ).df()
        review = con.execute(
            """
            SELECT is_late, AVG(review_score) AS mean_review, COUNT(review_score) AS n
            FROM fact_orders WHERE is_late IS NOT NULL AND review_score IS NOT NULL
            GROUP BY 1 ORDER BY 1
            """
        ).df()
        days = con.execute(
            """
            SELECT delivery_days,
                   date_diff('second', order_purchase_timestamp, order_estimated_delivery_date)
                       / 86400.0 AS estimated_days
            FROM fact_orders WHERE is_late IS NOT NULL
            """
        ).df()
    finally:
        con.close()

    figs = paths.figures

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(monthly["month"], monthly["late_rate"] * 100, marker="o", color=COLOR)
    ax.set_title("Persentase pesanan terlambat per bulan pembelian")
    ax.set_ylabel("% terlambat")
    ax.tick_params(axis="x", rotation=60)
    _save(fig, figs / "late_rate_by_month.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(by_state["state"][::-1], by_state["late_rate"][::-1] * 100, color=COLOR)
    ax.set_title("Persentase terlambat per negara bagian pelanggan (n >= 20)")
    ax.set_xlabel("% terlambat")
    _save(fig, figs / "late_rate_by_state.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    clip = days["delivery_days"].clip(upper=60)
    ax.hist(clip, bins=40, alpha=0.7, color=COLOR, label="Aktual")
    ax.hist(
        days["estimated_days"].clip(upper=60), bins=40, alpha=0.5, color=COLOR_ALT, label="Estimasi"
    )
    ax.set_title("Distribusi lama pengiriman (hari, dipotong 60)")
    ax.legend()
    _save(fig, figs / "delivery_days_distribution.png")

    if len(review):
        fig, ax = plt.subplots(figsize=(5, 4))
        labels = ["Tepat waktu" if int(v) == 0 else "Terlambat" for v in review["is_late"]]
        ax.bar(labels, review["mean_review"], color=[COLOR, COLOR_ALT][: len(labels)])
        ax.set_ylim(0, 5)
        ax.set_title("Rata-rata skor review")
        _save(fig, figs / "review_by_lateness.png")

    summary = {
        "overall": overall.iloc[0].to_dict(),
        "review_by_lateness": review.to_dict(orient="records"),
        "top_late_states": by_state.to_dict(orient="records"),
    }
    paths.report_dir.mkdir(parents=True, exist_ok=True)
    (paths.report_dir / "eda_summary.json").write_text(json.dumps(summary, indent=2, default=float))
    log.info("EDA selesai, figur di %s", figs)
    return summary
