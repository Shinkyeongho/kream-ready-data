"""MySQL에서 내보낸 테이블·컬럼·제약조건 목록(metadata/catalog.json)."""
from collections import defaultdict
from typing import Any

from kream.files import read_json
from kream.settings import Layout

# 내보내기 목록 테이블은 컬럼 메타데이터를 만든 뒤에 생겨서 catalog.json에 없다.
MANIFEST_TABLE = "export_manifest_v1"
MANIFEST_COLUMNS = [
    "export_order", "table_name", "output_file_name", "table_role", "actual_rows",
    "expected_rows", "column_count", "row_count_status", "export_version", "captured_at_kst"]


class Catalog:
    def __init__(self, layout: Layout) -> None:
        content = read_json(layout.metadata / "catalog.json")
        self.tables: list[dict[str, Any]] = content["documentation_table_catalog_v1"]
        self.columns: list[dict[str, Any]] = content["documentation_column_catalog_v1"]
        self.constraints: list[dict[str, Any]] = content["documentation_constraint_catalog_v1"]
        self.quality_snapshot: list[dict[str, Any]] = content["data_quality_check_results_v1"]
        self._by_table: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for column in self.columns:
            self._by_table[column["table_name"]].append(column)

    def columns_of(self, table: str) -> list[dict[str, Any]]:
        return sorted(self._by_table[table], key=lambda column: int(column["column_position"]))

    def column_names(self, table: str) -> list[str]:
        if table == MANIFEST_TABLE:
            return list(MANIFEST_COLUMNS)
        return [column["column_name"] for column in self.columns_of(table)]

    def constraints_of(self, table: str) -> list[dict[str, Any]]:
        return [item for item in self.constraints if item["table_name"] == table]
