"""시험은 저장소를 임시 폴더에 복사해 실행하므로 저장된 보고서를 건드리지 않는다."""
import shutil
from pathlib import Path

import pytest

from kream.data.catalog import Catalog
from kream.settings import REPOSITORY, Layout
from support.published_sample import write_published_sample
from support.sample_data import write_sample

FIXTURES = Path(__file__).with_name("fixtures")
COPIED = ("metadata", "dictionaries", "reports", "evidence", "docs", "assets", "visualization")


@pytest.fixture
def layout(tmp_path: Path) -> Layout:
    root = tmp_path / "repository"
    for name in COPIED:
        shutil.copytree(REPOSITORY.root / name, root / name)
    shutil.copy(REPOSITORY.root / "README.md", root)
    return Layout(root)


@pytest.fixture(scope="session")
def catalog() -> Catalog:
    return Catalog(REPOSITORY)


@pytest.fixture(scope="session")
def raw_sample(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """원본 CSV 5개와 모양이 같은 가상 데이터."""
    folder = tmp_path_factory.mktemp("raw")
    write_sample(folder, REPOSITORY.dictionaries / "standard_codes.csv")
    return folder


@pytest.fixture(scope="session")
def export_sample() -> Path:
    """raw_sample을 재현 SQL로 처리해 내보낸 결과."""
    return FIXTURES / "sample_export.zip"


@pytest.fixture(scope="session")
def published_sample(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """발표 수치와 합계가 같은 가상 데이터."""
    return write_published_sample(tmp_path_factory.mktemp("published") / "export.zip", REPOSITORY)
