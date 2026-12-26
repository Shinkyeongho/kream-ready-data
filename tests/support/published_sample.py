"""공개된 집계표의 합계와 맞는 가상 행을 만든다.

원본 데이터는 저장소에 없으므로, reports/team_analysis의 부서·상품별 합계에 맞춰
행을 새로 만든다. 발표 수치를 다시 계산하는 코드를 시험하기 위한 것이며 실제 행이 아니다.
"""
import csv
import random
from collections.abc import Iterable, Iterator
from decimal import Decimal
from pathlib import Path

from kream.data.catalog import Catalog
from kream.files import read_records
from kream.policy import CLAIM_RESULT, PREDICTION_CUTOFF_KST
from kream.settings import Layout
from support.export_files import to_outfile, write_zip

PREFIX = "kream_full_"
QUARANTINED = 33_854
EXCLUDED = {"IDENTICAL_DUPLICATE": 9_598, "SUPERSEDED_VALID_REVISION": 19_761}


def write_published_sample(target: Path, layout: Layout) -> Path:
    charts = layout.root / "visualization/pipeline/data"
    snapshot = [
        {**row, "failed_rows": row["failed_rows"] or None}
        for row in read_records(layout.team_reports / "sql_quality_snapshot.csv")]
    rows = {
        "silver_inspection_join_ready": _inspections(layout.team_reports),
        "silver_inspector_master": _staff(layout.team_reports),
        "quarantine_inspection": ({} for _ in range(QUARANTINED)),
        "excluded_inspection": (
            {"primary_reason": reason} for reason, count in EXCLUDED.items() for _ in range(count)),
        "data_quality_check_results_v1": snapshot,
        "gold_prediction_input_record_v1": _prediction_inputs(charts),
    }
    catalog = Catalog(layout)
    tables = {table: _outfile(catalog, table, records) for table, records in rows.items()}
    for path in charts.glob(f"{PREFIX}gold*.csv"):
        tables[path.stem.removeprefix(PREFIX)] = path.read_text(encoding="utf-8")
    return write_zip(target, tables, PREFIX)


def _outfile(catalog: Catalog, table: str, records: Iterable[dict[str, object]]) -> str:
    """시험에 쓰지 않는 컬럼은 x로 채운다."""
    names = catalog.column_names(table)
    return to_outfile([record.get(name, "x") for name in names] for record in records)


def _split(total: Decimal, parts: int) -> list[Decimal]:
    """합계가 total과 정확히 같도록 나눈다."""
    if not parts:
        return []
    values = [(total / parts).quantize(Decimal(".0001"))] * parts
    values[-1] += total - sum(values)
    return values


def _by_department(path: Path) -> dict[str, dict[str, str]]:
    return {row["INSPECTOR_DEPT_NM"]: row for row in read_records(path)}


def _inspections(reports: Path) -> Iterator[dict[str, object]]:
    rng = random.Random(1)
    counts = {row["ITEM_STD_CODE"]: row for row in read_records(reports / "product_department_counts.csv")}
    claims = {row["ITEM_STD_CODE"]: row for row in read_records(reports / "product_department_claims.csv")}
    general = _by_department(reports / "general_department_risk.csv")
    second = _by_department(reports / "reinspection_department_risk.csv")
    short = _by_department(reports / "general_duration_under10.csv")
    latest = _by_department(reports / "latest_revision_mix_counts.csv")
    number = 0

    def row(department: str, item: str, revision: int, done: str, minutes: int, loss: Decimal | None):
        nonlocal number
        number += 1
        return {
            "INSP_ID": f"INSP_{number:06d}", "REV_NO": revision, "ITEM_STD_CODE": item,
            "INSP_DURATION_MIN": minutes, "INSP_RESULT": "PASS" if loss is None else CLAIM_RESULT,
            "COMPENSATION_LOSS_KRW": loss or Decimal(0), "INSPECTOR_DEPT_NM": department, "INSP_DONE_DT": done}

    for department, risk in general.items():
        under_limit = int(short[department]["under10"])
        losses = iter(_split(Decimal(risk["compensation_krw"]), int(risk["claim_rows"])))
        for item in counts:
            for index in range(int(counts[item][department])):
                minutes = rng.randrange(2, 10) if under_limit > 0 else rng.randrange(10, 35)
                under_limit -= 1
                done = (f"{rng.randrange(2022, 2026)}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 28):02d} "
                        f"{rng.randrange(24):02d}:00:00")
                yield row(department, item, 1, done, minutes,
                          next(losses) if index < int(claims[item][department]) else None)
        again = second[department]
        losses = iter(_split(Decimal(again["compensation_krw"]), int(again["claim_rows"])))
        for _ in range(int(again["inspection_rows"])):
            yield row(department, rng.choice(list(counts)), 2, f"2026-10-{rng.randrange(1, 32):02d} 10:00:00", 12,
                      next(losses, None))
        # 일반 검수 기간 밖의 최초 개정. 10월 것은 재검수 기간과 겹치지만 재검수로 세지 않아야 한다.
        for index in range(int(latest[department]["FIRST"]) - int(risk["inspection_rows"])):
            month = "09" if index % 2 else "10"
            yield row(department, rng.choice(list(counts)), 1, f"2026-{month}-05 10:00:00", 12, None)


def _staff(reports: Path) -> Iterator[dict[str, object]]:
    number = 0
    for row in read_records(reports / "department_position_counts.csv"):
        department = row.pop("DEPT_NM")
        for position, count in row.items():
            for _ in range(int(count)):
                number += 1
                yield {"EMP_NO": f"KRM{number:06d}", "DEPT_NM": department, "POSITION_NM": position}


def _prediction_inputs(charts: Path) -> Iterator[dict[str, object]]:
    number = 0
    with (charts / f"{PREFIX}gold_prediction_input_daily_v1.csv").open(encoding="utf-8", newline="") as stream:
        for date, count, minutes, *_ in csv.reader(stream):
            for duration in _split(Decimal(minutes), int(count)):
                number += 1
                yield {
                    "source_bronze_row_id": number, "insp_done_dt_kst": f"{date} 10:00:00",
                    "extracted_at_kst": f"{date} 12:00:00", "duration_min": duration,
                    "prediction_cutoff_kst": PREDICTION_CUTOFF_KST}
