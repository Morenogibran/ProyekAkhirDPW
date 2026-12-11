"""Uji kontrak pada sampel data nyata (data/sample), jika sudah dibuat scripts/make_sample.py."""

import pandas as pd
import pytest

from src.config import BASE_DIR, SOURCE_FILES
from src.validation.validator import validate_table

SAMPLE_DIR = BASE_DIR / "data" / "sample"


@pytest.mark.skipif(
    not (SAMPLE_DIR / SOURCE_FILES["orders"]).exists(), reason="data/sample belum dibuat"
)
@pytest.mark.parametrize("table", list(SOURCE_FILES))
def test_sample_meets_contract(table):
    df = pd.read_csv(SAMPLE_DIR / SOURCE_FILES[table], dtype=str)
    valid, rejected = validate_table(df, table)
    assert len(rejected) / max(len(df), 1) <= 0.05
    assert len(valid) > 0
