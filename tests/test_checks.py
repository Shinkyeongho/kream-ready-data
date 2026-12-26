"""검사 명령의 결과가 정리하기 전 코드의 기록(tests/fixtures/recorded)과 같은지 확인한다."""
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from conftest import FIXTURES
from kream.checks import bronze_profile, export_comparison, forecast, standard_gap, team_metrics
from kream.checks.final import verification
from kream.checks.source import audit
from kream.data.catalog import MANIFEST_TABLE
from kream.data.raw_files import INSPECTIONS
from kream.files import read_json
from kream.settings import REPOSITORY
from support.export_files import DAMAGES, damage, flip_active, lose_quarantine, read_zip, replace_cells, to_outfile, write_zip

RECORDED = FIXTURES / "recorded"
RUN_DEPENDENT = {"executed_at_kst", "source_sha256"}


def assert_same_files(actual: Path, expected: Path) -> None:
    for path in sorted(expected.iterdir()):
        written = actual / path.name
        if path.suffix == ".json":
            assert _stable(read_json(written)) == _stable(read_json(path)), path.name
        else:
            assert written.read_bytes() == path.read_bytes(), path.name


def _stable(record: dict) -> dict:
    return {key: value for key, value in record.items() if key not in RUN_DEPENDENT}


def test_bronze_diagnosis_matches_the_record(raw_sample, export_sample, layout):
    bronze_profile.run(raw_sample, layout.bronze_reports)
    standard_gap.run(raw_sample, layout.bronze_reports, layout)
    audit.run(raw_sample, export_sample, layout.bronze_reports, layout)
    assert_same_files(layout.bronze_reports, RECORDED / "bronze")


def test_final_verification_matches_the_record(export_sample, layout):
    summary = verification.run(export_sample, layout, progress=lambda line: None)
    assert (summary["checks"], summary["failed_checks"]) == (482, 0)
    assert_same_files(layout.reports, RECORDED / "final")


@pytest.mark.parametrize("kind", DAMAGES)
def test_damaged_export_fails_the_same_rules(kind, export_sample, layout, catalog, tmp_path):
    broken = damage(export_sample, tmp_path / "broken.zip", kind, catalog)
    verification.run(broken, layout, progress=lambda line: None)
    rows = pd.read_csv(layout.reports / "pandas_standard_checks.csv", keep_default_na=False)
    failures = {
        f"{row.table_name}.{row.column_name}.{row.rule_id}": row.failed_rows
        for row in rows.itertuples() if row.failed_rows}
    expected = json.loads((RECORDED / "damaged_exports.json").read_text(encoding="utf-8"))[kind]
    assert (len(rows), failures) == (expected["checks"], expected["failures"])


@pytest.mark.parametrize("kind, change", {
    "swapped": lambda source, target, catalog: damage(source, target, "swapped", catalog),
    "quarantine_lost": lambda source, target, catalog: lose_quarantine(source, target),
    "active_flipped": flip_active,
}.items())
def test_result_that_differs_from_the_source_is_found(
        kind, change, raw_sample, export_sample, layout, catalog, tmp_path):
    audit.run(raw_sample, change(export_sample, tmp_path / "changed.zip", catalog), layout.bronze_reports, layout)
    rows = pd.read_csv(layout.bronze_reports / "source_to_silver_checks.csv")
    expected = json.loads((RECORDED / "changed_results.json").read_text(encoding="utf-8"))[kind]
    assert dict(zip(rows.check, rows.failed_rows)) == expected


def test_unreadable_numbers_are_counted_as_failures(export_sample, layout, catalog, tmp_path):
    """숫자 칸에 글자나 NULL이 있어도 멈추지 않고, 그 칸을 실패로 센 뒤 끝까지 검사한다."""
    broken = replace_cells(export_sample, tmp_path / "broken.zip", catalog, {
        ("silver_inspection", "REV_NO"): None,
        ("silver_inspection_join_ready", "COMPENSATION_LOSS_KRW"): "",
        ("gold_inspection_workload_hourly_v1", "done_hour_kst"): "오전",
        ("gold_product_risk_summary_v1", "claim_rate_pct"): "1%",
        ("gold_staffing_scenario_v1", "estimated_required_people"): "NaN"})
    summary = verification.run(broken, layout, progress=lambda line: None)
    rows = pd.read_csv(layout.reports / "pandas_standard_checks.csv", keep_default_na=False)
    failed = {(row.table_name, row.rule_id): row.failed_rows for row in rows.itertuples() if row.failed_rows}
    assert summary["checks"] == 482
    assert failed == {
        ("silver_inspection", "REQUIRED"): 1,
        ("silver_inspection", "REVISION_RANGE"): 1,
        # 개정 번호가 비면 짝이 되는 두 테이블의 행이 서로를 찾지 못한다.
        ("silver_inspection_join_ready", "PHYSICAL_FK:fk_silver_join_inspection"): 1,
        ("silver_inspection_join_ready", "REJOIN_FACT"): 2,
        ("silver_inspection_join_ready", "PHYSICAL_DOMAIN"): 1,
        ("silver_inspection_join_ready", "NONNEGATIVE"): 1,
        ("silver_inspection_join_ready", "COMPENSATION"): 1,
        ("gold_inspection_workload_hourly_v1", "PHYSICAL_DOMAIN"): 1,
        ("gold_inspection_workload_hourly_v1", "HOUR_RANGE"): 1,
        ("gold_product_risk_summary_v1", "PHYSICAL_DOMAIN"): 1,
        ("gold_product_risk_summary_v1", "CLAIM_RATE_RANGE"): 1,
        ("gold_staffing_scenario_v1", "PHYSICAL_DOMAIN"): 1,
        ("gold_staffing_scenario_v1", "NONNEGATIVE"): 1}


@pytest.mark.parametrize("stored, failed", [("8.06666667", 0), ("8.06670000", 1)])
def test_minutes_are_compared_to_the_stored_decimal(
        stored, failed, raw_sample, export_sample, layout, catalog, tmp_path):
    """484초는 8.0666…분이다. DECIMAL(12,8)에 저장한 값은 여덟째 자리까지 맞아야 한다."""
    first = read_zip(export_sample)["silver_inspection"][0]
    row = int(first[catalog.column_names("silver_inspection").index("source_bronze_row_id")])
    folder = shutil.copytree(raw_sample, tmp_path / "raw")
    source = pd.read_csv(folder / INSPECTIONS.name, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    source.loc[row - 1, "INSP_DURATION_MIN"] = "484초(sec)"
    source.to_csv(folder / INSPECTIONS.name, index=False)
    changed = replace_cells(
        export_sample, tmp_path / "changed.zip", catalog, {("silver_inspection", "INSP_DURATION_MIN"): stored})
    audit.run(folder, changed, layout.bronze_reports, layout)
    rows = pd.read_csv(layout.bronze_reports / "source_to_silver_checks.csv").set_index("check")
    assert rows.failed_rows["DURATION_FROM_SOURCE"] == failed


def test_published_figures_are_recalculated(published_sample, layout):
    report = team_metrics.run(published_sample, layout)
    assert (len(report["checks"]), report["failed_checks"]) == (68, 0)
    # 가상 행이라 검수시간의 분포만 실제와 다르다. 나머지 표는 저장소에 올린 결과와 같아야 한다.
    for path in REPOSITORY.team_reports.glob("*.csv"):
        if path.name != "general_duration_distribution.csv":
            assert (layout.team_reports / path.name).read_bytes() == path.read_bytes(), path.name


def test_forecast_figures_are_recalculated(published_sample, layout):
    log = forecast.run(published_sample, layout)
    assert (len(log.rows), log.failed) == (114, 0)
    name = "forecast_verification.json"
    assert (layout.evidence / name).read_bytes() == (REPOSITORY.evidence / name).read_bytes()


def test_other_data_does_not_pass_as_the_published_figures(export_sample, layout):
    for check in (team_metrics.run, forecast.run):
        with pytest.raises(AssertionError, match="'passed': False"):
            check(export_sample, layout)


def _changed(source: Path, target: Path, table: str, column: int) -> Path:
    tables = read_zip(source)
    tables[table][0][column] = "다른 값"
    return write_zip(target, {name: to_outfile(rows) for name, rows in tables.items()})


def test_rerun_may_differ_only_in_time_and_file_name(export_sample, layout, catalog, tmp_path):
    original = write_zip(
        tmp_path / "original.zip", {name: to_outfile(rows) for name, rows in read_zip(export_sample).items()})
    captured_at = catalog.column_names(MANIFEST_TABLE).index("captured_at_kst")
    allowed = _changed(original, tmp_path / "allowed.zip", MANIFEST_TABLE, captured_at)
    report = export_comparison.run(original, allowed, layout)
    assert (report["csv_count"], report["byte_identical_count"]) == (29, 28)
    assert report["differences"] == [{"file": f"{MANIFEST_TABLE}.csv", "changed_columns": ["captured_at_kst"]}]

    price = catalog.column_names("silver_inspection").index("TRADE_PRICE_KRW")
    with pytest.raises(AssertionError):
        export_comparison.run(original, _changed(original, tmp_path / "wrong.zip", "silver_inspection", price), layout)
