"""모든 테이블에 똑같이 적용하는 검사: 행 수, 필수값, 물리 타입, 기본키·고유키, 외래키."""
from typing import Any

import pandas as pd

from kream.checks.final.data import FinalData
from kream.checks.logs import RuleLog
from kream.rules.column_types import column_type

Constraint = tuple[tuple[str, ...], list[dict[str, Any]]]


def check_table(data: FinalData, table: str, log: RuleLog) -> None:
    frame = data[table]
    expected = int(data.manifest.loc[table, "actual_rows"])
    log.add(table, "*", "ROW_COUNT", 1, int(len(frame) != expected), "최종 추출 목록의 실제 행 수 대조")
    for column in data.catalog.columns_of(table):
        _check_column(table, column, frame[column["column_name"]], log)
    for (kind, name), items in _grouped(data.catalog.constraints_of(table), ("PRIMARY KEY", "UNIQUE"),
                                        ("constraint_type", "constraint_name")):
        keys = [item["column_name"] for item in items]
        present = frame.dropna(subset=keys)
        log.add(table, ",".join(keys), kind + ":" + name, len(present), int(present.duplicated(keys).sum()),
                "키가 같은 두 번째 이후 행 수. UNIQUE의 NULL은 MySQL 규칙 적용")


def _check_column(table: str, column: dict[str, Any], values: pd.Series, log: RuleLog) -> None:
    name, declaration = column["column_name"], column["column_type"]
    present = values.dropna()
    if column["is_nullable"] == "NO":
        log.add(table, name, "REQUIRED", len(values), int(values.isna().sum()), "SQL NULL 허용 여부. 빈 문자열은 별도 집계")
    accepted = column_type(declaration).accepts(present)
    log.add(table, name, "PHYSICAL_DOMAIN", len(present), int((~accepted).sum()),
            declaration + " 형식·길이·범위. NULL은 별도 검사")


def profile_columns(table: str, frame: pd.DataFrame) -> list[dict[str, Any]]:
    profiles = []
    for name in frame:
        values = frame[name]
        present = values.dropna()
        profiles.append({
            "table_name": table, "column_name": name, "rows": len(frame),
            "sql_null_rows": int(values.isna().sum()),
            "empty_string_rows": int((values == "").fillna(False).sum()),
            "distinct_nonnull": int(values.nunique(dropna=True)),
            "max_char_length": int(present.str.len().max()) if len(present) else None})
    return profiles


def check_foreign_keys(data: FinalData, log: RuleLog) -> None:
    parts = ("table_name", "constraint_name", "referenced_table")
    for (table, name, target), items in _grouped(data.catalog.constraints, ("FOREIGN KEY",), parts):
        columns = [item["column_name"] for item in items]
        referenced = [item["referenced_column"] for item in items]
        present = data[table].dropna(subset=columns)
        known = pd.MultiIndex.from_frame(data[target][referenced])
        used = pd.MultiIndex.from_frame(present[columns])
        log.add(table, ",".join(columns), "PHYSICAL_FK:" + name, len(present), int((~used.isin(known)).sum()),
                target + "(" + ",".join(referenced) + ")")


def _grouped(constraints: list[dict[str, Any]], kinds: tuple[str, ...], parts: tuple[str, ...]) -> list[Constraint]:
    """복합키는 컬럼마다 한 행으로 저장되어 있어 제약조건 하나로 다시 묶는다."""
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for item in constraints:
        if item["constraint_type"] in kinds:
            groups.setdefault(tuple(item[part] for part in parts), []).append(item)
    return [(key, sorted(items, key=lambda item: int(item["column_position"]))) for key, items in groups.items()]
