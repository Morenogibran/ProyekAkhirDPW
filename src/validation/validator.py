"""Validasi data terhadap kontrak. Baris tidak valid dikarantina beserta alasannya."""

from __future__ import annotations

import json
import logging

import pandas as pd

from src.config import MAX_REJECT_RATIO, Paths, default_paths
from src.ingestion.ingest import read_raw
from src.validation.contracts import CONTRACTS, DATETIME_FORMAT

log = logging.getLogger(__name__)


class SchemaError(Exception):
    """Kolom pada kontrak tidak ada di data."""


class DataQualityError(Exception):
    """Kualitas data berada di bawah ambang batas yang diizinkan."""


def validate_table(df: pd.DataFrame, table: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Kembalikan (baris_valid dengan tipe benar, baris_ditolak dengan reject_reason)."""
    contract = CONTRACTS[table]
    missing = [c for c in contract["types"] if c not in df.columns]
    if missing:
        raise SchemaError(f"{table}: kolom pada kontrak tidak ada di data: {missing}")

    work = df.copy()
    reasons = pd.Series("", index=df.index, dtype="object")

    def flag(reason: str, mask: pd.Series) -> None:
        nonlocal reasons
        mask = mask.fillna(False).astype(bool)
        reasons = reasons.where(~mask, reasons + reason + ";")

    for col in contract["required"]:
        blank = df[col].isna() | df[col].astype("string").str.strip().eq("")
        flag(f"null_{col}", blank)

    for col, typ in contract["types"].items():
        raw = df[col]
        if typ == "datetime":
            parsed = pd.to_datetime(raw, format=DATETIME_FORMAT, errors="coerce")
            bad = raw.notna() & parsed.isna()
        elif typ in ("int", "float"):
            parsed = pd.to_numeric(raw, errors="coerce")
            bad = raw.notna() & parsed.isna()
            if typ == "int":
                bad = bad | (parsed.notna() & (parsed % 1 != 0))
        else:
            parsed = raw
            bad = pd.Series(False, index=df.index)
        flag(f"invalid_{typ}:{col}", bad)
        work[col] = parsed

    for col, (low, high) in contract["ranges"].items():
        values = work[col]
        out = pd.Series(False, index=df.index)
        if low is not None:
            out = out | (values < low)
        if high is not None:
            out = out | (values > high)
        flag(f"out_of_range:{col}", out & values.notna())

    for col, allowed in contract["allowed"].items():
        flag(f"not_allowed:{col}", df[col].notna() & ~df[col].isin(allowed))

    flag("duplicate_key", df.duplicated(subset=contract["key"], keep="first"))

    is_bad = reasons != ""
    valid = work[~is_bad].copy()
    for col, typ in contract["types"].items():
        if typ == "int":
            valid[col] = valid[col].round().astype("Int64")
    rejected = df[is_bad].copy()
    rejected["reject_reason"] = reasons[is_bad].str.rstrip(";")
    rejected["rejected_table"] = table
    return valid.reset_index(drop=True), rejected.reset_index(drop=True)


def _inject_corruption(df: pd.DataFrame, fraction: float = 0.3) -> pd.DataFrame:
    """Simulasi data rusak (hanya di memori) untuk demo skenario kegagalan."""
    out = df.copy()
    n = max(1, int(len(out) * fraction))
    out.loc[out.index[:n], "order_id"] = None
    return out


def validate_all(
    paths: Paths | None = None,
    simulate_failure: bool = False,
    max_reject_ratio: float | None = None,
) -> dict:
    paths = paths or default_paths()
    threshold = MAX_REJECT_RATIO if max_reject_ratio is None else max_reject_ratio
    paths.validated.mkdir(parents=True, exist_ok=True)
    paths.quarantine.mkdir(parents=True, exist_ok=True)

    summary: dict = {}
    for table in CONTRACTS:
        raw = read_raw(table, paths)
        if simulate_failure and table == "orders":
            log.warning("SIMULASI KEGAGALAN aktif: merusak 30%% order_id di memori")
            raw = _inject_corruption(raw)
        valid, rejected = validate_table(raw, table)
        valid.to_parquet(paths.validated / f"{table}.parquet", index=False)
        q_file = paths.quarantine / f"{table}.parquet"
        if len(rejected):
            rejected.to_parquet(q_file, index=False)
        elif q_file.exists():
            q_file.unlink()

        reason_counts = (
            rejected["reject_reason"].str.split(";").explode().value_counts().to_dict()
            if len(rejected)
            else {}
        )
        summary[table] = {
            "rows_in": int(len(raw)),
            "rows_valid": int(len(valid)),
            "rows_rejected": int(len(rejected)),
            "reject_ratio": round(len(rejected) / max(len(raw), 1), 6),
            "reasons": {k: int(v) for k, v in reason_counts.items()},
        }
        log.info("Validasi %s: %s", table, summary[table])

    paths.report_dir.mkdir(parents=True, exist_ok=True)
    (paths.report_dir / "validation_summary.json").write_text(json.dumps(summary, indent=2))

    failed = [t for t, s in summary.items() if s["reject_ratio"] > threshold]
    if failed:
        detail = {t: summary[t]["reject_ratio"] for t in failed}
        raise DataQualityError(
            f"Rasio baris ditolak melebihi ambang {threshold}: {detail}. "
            f"Lihat karantina di {paths.quarantine}"
        )
    return summary
