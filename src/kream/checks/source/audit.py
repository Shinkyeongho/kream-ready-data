"""공급 원본의 오염과 정제 결과를 원본 물리 행 번호로 이어 하나씩 대조한다."""
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from kream.checks.logs import SourceLog
from kream.checks.source.diagnosis import compare_with_sql, diagnose
from kream.checks.source.disposition import Disposition, read_disposition
from kream.checks.source.raw import RawDiagnosis
from kream.checks.source.tracing import SOURCE_CHECKS
from kream.data.catalog import Catalog
from kream.data.export import Export
from kream.data.raw_files import RAW_FILES
from kream.files import Clock, now_kst, write_csv, write_json
from kream.settings import Layout


def run(raw_dir: Path, final_zip: Path, output: Path, layout: Layout, clock: Clock = now_kst) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    raw = RawDiagnosis(raw_dir)
    with Export(final_zip, Catalog(layout)) as export:
        metrics = diagnose(raw, export)
        disposition = read_disposition(raw, export)
        log = SourceLog()
        for check in SOURCE_CHECKS:
            check(raw, disposition, export, log)
    comparison = compare_with_sql(raw)
    write_csv(output / "sql_pandas_comparison.csv", comparison)
    write_csv(output / "asis_business_diagnosis.csv", metrics)
    write_csv(output / "source_to_silver_checks.csv", log.rows)
    summary = _summary(raw, disposition, metrics, log, comparison, clock)
    write_json(output / "asis_audit_summary.json", summary)
    return summary


def _fallbacks(raw: RawDiagnosis, done: Disposition) -> int:
    """개정 2가 격리되어 개정 1이 최종 상태가 된 검수 수."""
    broken = (raw.inspections.REV_NO == "2") & done.quarantine_flags(len(raw.inspections))
    broken_ids = set(raw.normalized.loc[broken, "INSP_ID"])
    return sum(row["REV_NO"] == "1" and row["INSP_ID"] in broken_ids for row in done.silver)


def _summary(raw: RawDiagnosis, done: Disposition, metrics: list[dict[str, Any]], log: SourceLog,
             comparison: list[dict[str, Any]], clock: Clock) -> dict[str, Any]:
    return {
        "executed_at_kst": clock().isoformat(),
        "pandas_version": pd.__version__,
        "source_files": len(RAW_FILES),
        "inspection_rows": len(raw.inspections),
        "time_order_error_rows": int(raw.time_error.sum()),
        "time_error_overlap_rows": int((raw.done_before_inbound & raw.extracted_before_done).sum()),
        "nonstandard_active_rows": int(raw.nonstandard_active.sum()),
        "fallback_to_revision1_rows": _fallbacks(raw, done),
        "conflict_groups": len(raw.conflict_keys),
        "conflict_rows": int(raw.conflict.sum()),
        "source_checks": len(log.rows),
        "source_failed_checks": sum(row["failed_rows"] > 0 for row in log.rows),
        "source_failed_evaluations": sum(row["failed_rows"] for row in log.rows),
        "sql_comparison_metrics": len(comparison),
        "sql_comparison_differences": sum(row["difference"] != 0 for row in comparison),
        "csv_null_to_sql_null_fields": done.null_representations,
        "disposition_counts": dict(Counter(kinds[0] for kinds in done.placements.values() if len(kinds) == 1)),
        "metrics": metrics, "checks": log.rows, "sql_comparison": comparison}
