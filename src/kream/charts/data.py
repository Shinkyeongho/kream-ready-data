"""그래프에 쓰는 Gold 집계 CSV 12개. 기준 목록과 행 수·컬럼 수가 다르면 그리기 전에 멈춘다."""
import re
from collections.abc import Iterable, Mapping
from decimal import Decimal
from functools import cached_property
from pathlib import Path
from typing import Any

import pandas as pd

from kream.data.catalog import MANIFEST_COLUMNS
from kream.data.outfile import parse_lines
from kream.files import file_sha256, read_json

MANIFEST_FILE = "kream_full_export_manifest_v1.csv"
MANIFEST_ROWS = 28
RECEIVED_ROWS = 335_000
DISPOSITIONS = {
    "Silver": "silver_inspection", "Excluded": "excluded_inspection", "Quarantine": "quarantine_inspection"}
INTEGER_TYPE = re.compile(r"(?:bigint|int|tinyint)")


def expect(name: str, actual: object, expected: object) -> None:
    """그래프에 적는 설명은 아래 값을 기준으로 썼으므로, 값이 다르면 그리지 않는다."""
    if actual != expected:
        raise ValueError(f"{name}: {actual} (그래프 설명의 기준 {expected})")


def total(values: Iterable[Decimal]) -> Decimal:
    return sum(values, Decimal(0))


class ChartData:
    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._schemas: Mapping[str, list[dict[str, Any]]] = read_json(folder / "column_schema.json")
        self.notes: dict[str, Any] = read_json(folder / "source_notes.json")
        self.manifest = self._read_manifest()
        self.source_files: list[dict[str, Any]] = []
        self.tables = {table: self._read_table(table) for table in self._schemas}

    @cached_property
    def disposition(self) -> pd.DataFrame:
        """검수 원천 한 파일의 정상·제외·격리 건수. 조인 통합본을 더해 중복으로 세지 않는다."""
        frame = pd.DataFrame({
            "분류": list(DISPOSITIONS),
            "건수": [int(self.manifest.loc[table, "actual_rows"]) for table in DISPOSITIONS.values()]})
        expect("분류 합계", int(frame["건수"].sum()), RECEIVED_ROWS)
        frame["비율_pct"] = frame["건수"] / RECEIVED_ROWS * 100
        return frame

    def _read_manifest(self) -> pd.DataFrame:
        with (self._folder / MANIFEST_FILE).open(encoding="utf-8", newline="") as stream:
            rows = list(parse_lines(stream))
        if len(rows) != MANIFEST_ROWS or any(len(row) != len(MANIFEST_COLUMNS) for row in rows):
            raise ValueError(f"기준 목록은 {MANIFEST_ROWS}행·{len(MANIFEST_COLUMNS)}컬럼이어야 합니다.")
        manifest = pd.DataFrame(rows, columns=MANIFEST_COLUMNS).set_index("table_name")
        if not manifest.index.is_unique:
            raise ValueError("기준 목록의 테이블 이름이 중복됐습니다.")
        return manifest

    def _read_table(self, table: str) -> pd.DataFrame:
        schema, entry = self._schemas[table], self.manifest.loc[table]
        path = self._folder / entry["output_file_name"]
        records = []
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for number, values in enumerate(parse_lines(stream), 1):
                if len(values) != len(schema):
                    raise ValueError(f"{path.name}: {number}행의 컬럼 수가 다릅니다.")
                for value, column in zip(values, schema):
                    if value is None and column["is_nullable"] == "NO":
                        raise ValueError(f'{table}.{column["column_name"]}: 필수값 누락')
                records.append(values)
        if len(records) != int(entry["actual_rows"]):
            raise ValueError(f"{table}: 기준 행 수와 다릅니다. 잘린 CSV인지 확인하세요.")
        frame = pd.DataFrame(records, columns=[column["column_name"] for column in schema])
        for column in schema:
            name = column["column_name"]
            frame[name] = _typed(frame[name], column["column_type"])
        self.source_files.append({
            "table": table, "rows": len(frame), "columns": len(schema), "sha256": file_sha256(path)})
        return frame


def _typed(values: pd.Series, column_type: str) -> pd.Series:
    if column_type.startswith("decimal"):
        return values.map(lambda value: None if value is None else Decimal(value))
    if INTEGER_TYPE.match(column_type):
        return pd.to_numeric(values, errors="raise").astype("Int64")
    return values
