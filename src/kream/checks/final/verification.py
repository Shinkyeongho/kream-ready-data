"""최종 ZIP 재검증의 전체 흐름: 읽기 → 테이블별 구조 검사 → 업무 규칙 → 결과 저장."""
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from kream.checks.final.business import BUSINESS_CHECKS
from kream.checks.final.data import FinalData, read_final
from kream.checks.final.structure import check_table, profile_columns
from kream.checks.logs import RuleLog
from kream.data.catalog import Catalog
from kream.data.export import Export
from kream.files import Clock, file_sha256, now_kst, read_json, write_csv, write_json
from kream.settings import Layout

BusinessCheck = Callable[[FinalData, RuleLog], None]


def run(source: Path, layout: Layout, business_checks: Sequence[BusinessCheck] = BUSINESS_CHECKS,
        clock: Clock = now_kst, progress: Callable[[str], None] = print) -> dict[str, Any]:
    scope = read_json(layout.metadata / "scope.json")
    catalog = Catalog(layout)
    with Export(source, catalog) as export:
        data = read_final(export, scope)
    log = RuleLog()
    profiles: list[dict[str, Any]] = []
    for table, frame in data.tables.items():
        check_table(data, table, log)
        profiles += profile_columns(table, frame)
        progress(f"{table} {len(frame)}")
    for check in business_checks:
        check(data, log)

    layout.reports.mkdir(exist_ok=True)
    write_csv(layout.reports / "pandas_standard_checks.csv", log.rows)
    write_csv(layout.reports / "pandas_column_profile.csv", profiles)
    write_csv(layout.dictionaries / "business_domains.csv", log.domains)
    write_csv(layout.dictionaries / "standard_codes.csv", data["silver_product_std_dict"])
    summary = _summary(source, scope, data, log, len(profiles), clock)
    write_json(layout.reports / "pandas_verification_summary.json", summary)
    return summary


def _summary(source: Path, scope: list[str], data: FinalData, log: RuleLog, columns: int,
             clock: Clock) -> dict[str, Any]:
    checked = sum(row["checked_rows"] for row in log.rows)
    failed = sum(row["failed_rows"] for row in log.rows)
    return {
        "executed_at_kst": clock().isoformat(),
        "source_sha256": file_sha256(source),
        "pandas_version": pd.__version__,
        "tables": len(data.tables),
        "columns": columns,
        "physical_table_rows": sum(len(frame) for frame in data.tables.values()),
        "checks": len(log.rows),
        "failed_checks": sum(row["failed_rows"] > 0 for row in log.rows),
        "failed_rule_row_evaluations": failed,
        "checked_rule_row_evaluations": checked,
        "standard_compliance_pct": 100 * (1 - failed / checked),
        "scope": scope,
        "quality_snapshot": data.catalog.quality_snapshot,
        "per_table_rows": {table: len(frame) for table, frame in data.tables.items()}}
