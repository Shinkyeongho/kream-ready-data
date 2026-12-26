"""기존 최종 ZIP과 재실행 ZIP의 업무 CSV 및 실행 메타데이터 차이를 구분한다."""
from pathlib import Path
from typing import Any

from kream.data.catalog import MANIFEST_TABLE, Catalog
from kream.data.export import Export
from kream.files import bytes_sha256, file_sha256, write_json
from kream.settings import Layout

# 실행할 때마다 달라지는 것이 당연한 컬럼. 그 밖의 차이는 재현 실패다.
ALLOWED_DIFFERENCES = {
    "data_quality_check_results_v1": {"checked_at_kst"},
    MANIFEST_TABLE: {"output_file_name", "captured_at_kst"}}


def run(original: Path, rerun: Path, layout: Layout,
        allowed: dict[str, set[str]] = ALLOWED_DIFFERENCES) -> dict[str, Any]:
    catalog = Catalog(layout)
    with Export(original, catalog) as before, Export(rerun, catalog) as after:
        assert before.files.keys() == after.files.keys()
        rows, differences = [], []
        for name in sorted(before.files):
            left, right = before.content(before.files[name]), after.content(after.files[name])
            rows.append({"file": name, "byte_identical": left == right,
                         "original_sha256": bytes_sha256(left), "repro_sha256": bytes_sha256(right)})
            if left != right:
                table = name.removesuffix(".csv")
                changed = _changed_columns(before, after, table)
                assert table in allowed and set(changed) <= allowed[table]
                differences.append({"file": name, "changed_columns": changed})
    report = {
        "original_sha256": file_sha256(original), "repro_sha256": file_sha256(rerun),
        "csv_count": len(rows), "byte_identical_count": sum(row["byte_identical"] for row in rows),
        "differences": differences, "files": rows}
    write_json(layout.evidence / "export_comparison.json", report)
    return report


def _changed_columns(before: Export, after: Export, table: str) -> list[str]:
    left, right = before.read(table), after.read(table)
    assert left.shape == right.shape
    return [column for column in left if not left[column].equals(right[column])]
