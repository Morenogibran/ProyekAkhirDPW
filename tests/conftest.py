import pytest

from src.config import Paths
from src.ingestion.ingest import ingest_all
from src.transformation.transform import transform_all
from src.transformation.warehouse import build_warehouse
from src.validation.validator import validate_all
from tests.helpers import make_source_csvs


@pytest.fixture()
def fresh_env(tmp_path):
    """Folder data kosong + CSV sintetis, untuk test yang mengubah state."""
    make_source_csvs(tmp_path / "source")
    paths = Paths.for_data_dir(tmp_path / "data", tmp_path / "source", tmp_path / "reports")
    return paths


@pytest.fixture(scope="session")
def built_env(tmp_path_factory):
    """Pipeline ingest -> validate -> transform -> load dijalankan sekali untuk satu sesi."""
    base = tmp_path_factory.mktemp("pipeline")
    make_source_csvs(base / "source")
    paths = Paths.for_data_dir(base / "data", base / "source", base / "reports")
    ingest_all(paths)
    validate_all(paths)
    transform_all(paths)
    build_warehouse(paths)
    return paths
