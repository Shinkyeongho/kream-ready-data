"""원본 49개 컬럼의 값이 최종 표준의 타입·업무 도메인과 얼마나 다른지 센다."""
from pathlib import Path
from typing import Any

import pandas as pd

from kream.data.catalog import Catalog
from kream.data.raw_files import RAW_FILES
from kream.files import write_csv
from kream.policy import ALLOWED_CODES, IDENTIFIER_PATTERNS, MISSING_TOKENS
from kream.rules.column_types import (
    CalendarTime, FixedDecimal, LimitedText, WholeNumber, column_type)
from kream.settings import Layout

EXPECTED_COLUMNS = 49
INTERPRETATION = (
    "변환 전 원문과 최종 표준의 차이. 복구 가능한 표기와 단위 변환을 포함하며 "
    "이 수치를 격리 건수로 해석하지 않음")


def run(raw_dir: Path, output: Path, layout: Layout) -> list[dict[str, Any]]:
    catalog = Catalog(layout)
    rows = []
    for raw in RAW_FILES:
        table = raw.read(raw_dir)
        targets = {column["column_name"]: column for column in catalog.columns_of(raw.silver_table)}
        rows += [_gap(raw.name, name, table[name], targets[name]) for name in raw.columns]
    assert len(rows) == EXPECTED_COLUMNS
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "asis_to_be_column_gap.csv", rows)
    return rows


def _gap(file: str, name: str, values: pd.Series, target: dict[str, Any]) -> dict[str, Any]:
    missing = values.str.strip().str.upper().isin(MISSING_TOKENS)
    present = values[~missing]
    declaration = target["column_type"]
    format_rows, format_label = _format_difference(name, declaration, present)
    domain_rows, domain_label = _domain_difference(name, present)
    return {
        "source_file": file, "column_name": name, "rows": len(values), "target_type": declaration,
        "target_nullable": target["is_nullable"], "missing_representation_rows": int(missing.sum()),
        "nonnull_checked_rows": len(present), "target_type_format_difference_rows": format_rows,
        "business_domain_difference_rows": domain_rows, "target_format": format_label,
        "business_domain": domain_label, "interpretation": INTERPRETATION}


def _format_difference(name: str, declaration: str, values: pd.Series) -> tuple[int, str]:
    target = column_type(declaration)
    match target:
        case LimitedText(length):
            label = f"문자 길이 {length} 이하"
        case FixedDecimal():
            label = "단위 접미사·구분자 없는 " + declaration
        case CalendarTime(format=label):
            pass
        case WholeNumber():
            return _integer_difference(name, values)
        case _:
            return 0, "문자열 보존"
    return int((~target.accepts(values)).sum()), label


def _integer_difference(name: str, values: pd.Series) -> tuple[int, str]:
    """원문이 정수 모양인지 본다. 개정 번호는 1부터 시작해야 한다."""
    pattern, label = (r"[1-9][0-9]*", "정수 및 개정 1 이상") if name == "REV_NO" else (r"-?[0-9]+", "정수")
    return int((~values.str.fullmatch(pattern)).sum()), label


def _domain_difference(name: str, values: pd.Series) -> tuple[int, str]:
    if name in IDENTIFIER_PATTERNS:
        pattern = IDENTIFIER_PATTERNS[name]
        return int((~values.str.fullmatch(pattern)).sum()), pattern
    if name in ALLOWED_CODES:
        allowed = ALLOWED_CODES[name]
        return int((~values.isin(allowed)).sum()), " | ".join(allowed)
    return 0, ""
