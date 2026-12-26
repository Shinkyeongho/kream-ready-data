"""재현 SQL의 실행 순서와, 스키마·폴더를 바꿔 넣는 규칙."""
import re

import pytest

from kream.settings import REPOSITORY
from kream.sql import runner
from kream.sql.client import SqlError
from kream.sql.plan import Plan
from kream.sql.script import SUPERSEDED_QUERIES, WRITTEN_FOLDER, WRITTEN_SCHEMA, Target, without_queries

SQL = REPOSITORY.root / "sql"


class RecordingClient:
    """실행하지 않고 받은 SQL을 모은다."""

    def __init__(self, tables: int = 0, failing: str | None = None) -> None:
        self.scripts: list[str] = []
        self._tables, self._failing = tables, failing

    def run(self, script: str) -> str:
        self.scripts.append(script)
        if self._failing and self._failing in script:
            raise SqlError("ERROR 1064")
        return f"tables={self._tables}"


@pytest.fixture
def plan() -> Plan:
    return Plan.read(SQL)


def test_plan_keeps_the_documented_order(plan):
    numbers = [step.number for step in plan.steps]
    assert len(numbers) == 85 and numbers[:3] == ["00", "01", "02"] and numbers[-1] == "81"
    assert numbers[numbers.index("54"):numbers.index("55")] == ["54", "54A", "54B", "54C", "54D", "54E"]
    stages = [step.stage for step in plan.steps]
    assert stages == sorted(stages)


def test_part_of_the_plan_includes_both_ends(plan):
    assert [step.number for step in plan.between("54D", "56").steps] == ["54D", "54E", "55", "56"]
    with pytest.raises(ValueError, match="12번 단계가 없습니다"):
        plan.between("12", None)
    with pytest.raises(ValueError, match="뒤에 있습니다"):
        plan.between("60", "50")


def test_file_missing_from_the_order_is_refused(tmp_path):
    (tmp_path / "repro/01_bronze_load").mkdir(parents=True)
    for name in ("00_a.sql", "01_b.sql"):
        (tmp_path / "repro/01_bronze_load" / name).write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "execution_order.txt").write_text("01_bronze_load/00_a.sql\n", encoding="utf-8")
    with pytest.raises(ValueError, match="01_b.sql"):
        Plan.read(tmp_path)


def test_every_script_moves_to_the_target(plan):
    target = Target("kream_other", "/data/in", "/data/out/")
    scripts = [target.apply(step.path.read_text(encoding="utf-8")) for step in plan.steps]
    whole = "\n".join(scripts)
    assert WRITTEN_SCHEMA not in whole and WRITTEN_FOLDER not in whole
    assert (whole.count("'/data/in/"), whole.count("'/data/out/")) == (5, 33)
    assert re.findall(r"INFILE\s+'/data/in/(\w+)\.csv'", whole) == [
        "kream_product_std_dict", "kream_category_parent_lookup", "kream_inspector_master",
        "kream_inspection_300000", "kream_inspection_join_ready"]


def test_default_target_leaves_scripts_unchanged(plan):
    for step in plan.steps:
        script = step.path.read_text(encoding="utf-8")
        assert Target().apply(script) == script


@pytest.mark.parametrize("options", [
    {"schema": "a; DROP DATABASE b"}, {"schema": "가"}, {"input_folder": "/it's"}, {"output_folder": "C:\\Uploads"}])
def test_unsafe_target_is_refused(options):
    with pytest.raises(ValueError):
        Target(**options)


def test_only_superseded_queries_are_left_out(plan):
    shortened = {}
    for step in plan.steps:
        script = step.path.read_text(encoding="utf-8")
        kept = without_queries(script, SUPERSEDED_QUERIES)
        if kept != script:
            shortened[step.number] = script.replace(kept, "")
    assert shortened.keys() == {"25", "30"}
    for left_out in shortened.values():
        # 표나 뷰를 만드는 문장은 빠지지 않는다.
        assert not re.search(r"\b(CREATE|INSERT|UPDATE|ALTER)\b", left_out)


def test_run_saves_the_screen_of_each_step(plan, tmp_path):
    client = RecordingClient()
    runner.run(plan.between("00", "02"), Target("kream_other"), client, tmp_path)
    assert "information_schema.tables" in client.scripts[0] and len(client.scripts) == 4
    assert sorted(path.name[:2] for path in tmp_path.iterdir()) == ["00", "01", "02"]


def test_used_schema_is_not_started_again(plan, tmp_path):
    client = RecordingClient(tables=40)
    with pytest.raises(SqlError, match="이미 테이블이 있습니다"):
        runner.run(plan, Target(), client, tmp_path)
    assert len(client.scripts) == 1


def test_failure_names_the_step(plan, tmp_path):
    client = RecordingClient(failing="CREATE TABLE bronze_product_std_dict")
    with pytest.raises(SqlError, match="01_create_bronze_dictionary.sql에서 멈췄습니다. ERROR 1064"):
        runner.run(plan, Target(), client, tmp_path)
