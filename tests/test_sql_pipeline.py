"""MySQL 8.4에서 가상 원본을 처음부터 끝까지 처리하고 Python 검사로 확인한다.

KREAM_MYSQL       mysql 명령. 예: docker exec -i kream-mysql mysql -uroot
KREAM_MYSQL_DIR   이 컴퓨터에서 본 CSV 폴더
KREAM_SERVER_DIR  MySQL 서버에서 본 같은 폴더(secure_file_priv 안)
"""
import os
import shlex
import shutil
from pathlib import Path

import pytest

from kream.checks.final import verification
from kream.checks.source import audit
from kream.settings import REPOSITORY
from kream.sql import runner
from kream.sql.client import MysqlClient
from kream.sql.plan import Plan
from kream.sql.script import SUPERSEDED_QUERIES, Target
from support.export_files import PREFIX, read_zip, write_zip

SCHEMA = "kream_pipeline_test"
RUN_DEPENDENT = {
    "data_quality_check_results_v1": {"checked_at_kst"}, "export_manifest_v1": {"captured_at_kst"}}

pytestmark = pytest.mark.skipif("KREAM_MYSQL" not in os.environ, reason="MySQL을 연결하지 않음")


@pytest.fixture(scope="module")
def exported(raw_sample, tmp_path_factory) -> Path:
    folder = Path(os.environ["KREAM_MYSQL_DIR"])
    for path in raw_sample.iterdir():
        shutil.copy(path, folder)
    target = Target(SCHEMA, os.environ["KREAM_SERVER_DIR"], os.environ["KREAM_SERVER_DIR"])
    client = MysqlClient(shlex.split(os.environ["KREAM_MYSQL"]))
    runner.run(Plan.read(REPOSITORY.root / "sql"), target, client, tmp_path_factory.mktemp("logs"), SUPERSEDED_QUERIES)
    tables = {
        path.stem.removeprefix(PREFIX): path.read_text(encoding="utf-8")
        for path in folder.glob(f"{PREFIX}*.csv")}
    return write_zip(tmp_path_factory.mktemp("export") / "export.zip", tables)


def test_pipeline_exports_the_recorded_rows(exported, export_sample, catalog):
    actual, expected = read_zip(exported), read_zip(export_sample)
    assert actual.keys() == expected.keys()
    for table, rows in expected.items():
        ignored = [catalog.column_names(table).index(name) for name in RUN_DEPENDENT.get(table, ())]
        for row in rows + actual[table]:
            for index in ignored:
                row[index] = None
        assert actual[table] == rows, table


def test_pipeline_passes_the_python_checks(exported, raw_sample, layout):
    traced = audit.run(raw_sample, exported, layout.bronze_reports, layout)
    assert (traced["source_checks"], traced["source_failed_checks"]) == (13, 0)
    summary = verification.run(exported, layout, progress=lambda line: None)
    assert (summary["checks"], summary["failed_checks"]) == (482, 0)
