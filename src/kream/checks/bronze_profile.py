"""공급받은 원본 CSV 다섯 개를 변경 없이 읽어 정제 전 품질을 진단한다."""
from pathlib import Path
from typing import Any

import pandas as pd

from kream.data.raw_files import INSPECTIONS, INSPECTORS, RAW_FILES, RawFile
from kream.files import file_sha256, write_csv, write_json
from kream.policy import MISSING_TOKENS
from kream.rules.identifiers import normalize

REVISION_KEY = ["INSP_ID", "REV_NO"]
INTERPRETATION = (
    "원천 검수와 조인 통합본은 동일 업무의 별도 표현이다. 물리 행 합계를 고유 검수 건수로 해석하지 않는다. "
    "충돌은 정규화한 ID와 원본 개정 값을 기준으로 모든 업무 컬럼을 비교한 진단이다. "
    "최종 분류는 SQL 개정 정규화 및 유효성 규칙과 대조한다.")


def run(raw_dir: Path, output: Path) -> dict[str, Any]:
    missing = [raw.name for raw in RAW_FILES if not (raw_dir / raw.name).is_file()]
    if missing:
        raise FileNotFoundError("원본 파일이 필요합니다: " + ", ".join(missing))
    output.mkdir(parents=True, exist_ok=True)

    tables = {raw.name: _read_checked(raw, raw_dir) for raw in RAW_FILES}
    files = [_file_summary(raw, raw_dir, tables[raw.name]) for raw in RAW_FILES]
    columns = [row for raw in RAW_FILES for row in _column_profiles(raw, tables[raw.name])]
    keys = [_key_summary(raw, tables[raw.name]) for raw in RAW_FILES]
    groups = revision_groups(tables[INSPECTIONS.name])

    write_csv(output / "revision_groups.csv", groups)
    write_csv(output / "active_status_profile.csv", _active_status(tables[INSPECTORS.name]))
    write_csv(output / "source_manifest.csv", files)
    write_csv(output / "asis_column_profile.csv", columns)
    write_csv(output / "asis_key_profile.csv", keys)
    summary = _summary(files, columns, groups)
    write_json(output / "asis_summary.json", summary)
    return summary


def revision_groups(inspections: pd.DataFrame) -> pd.DataFrame:
    """같은 검수 ID·개정이 몇 번, 몇 가지 내용으로 들어왔는지 센다."""
    frame = inspections.assign(INSP_ID=normalize(inspections.INSP_ID, INSPECTIONS.key_family))
    rows = frame.groupby(REVISION_KEY, dropna=False).size().rename("rows").reset_index()
    versions = frame.drop_duplicates().groupby(REVISION_KEY, dropna=False).size()
    return rows.merge(versions.rename("payload_versions").reset_index(), on=REVISION_KEY, validate="one_to_one")


def _read_checked(raw: RawFile, raw_dir: Path) -> pd.DataFrame:
    table = raw.read(raw_dir)
    if list(table) != list(raw.columns):
        raise ValueError(raw.name + " 헤더 또는 컬럼 순서가 명세와 다릅니다: " + str(list(table)))
    return table


def _file_summary(raw: RawFile, raw_dir: Path, table: pd.DataFrame) -> dict[str, Any]:
    return {
        "file": raw.name, "sha256": file_sha256(raw_dir / raw.name), "rows": len(table),
        "expected_rows": raw.expected_rows, "row_difference": len(table) - raw.expected_rows,
        "columns": len(table.columns), "exact_duplicate_rows": int(table.duplicated().sum())}


def _column_profiles(raw: RawFile, table: pd.DataFrame) -> list[dict[str, Any]]:
    profiles = []
    for name in table:
        values = table[name]
        trimmed = values.str.strip()
        literal = trimmed.str.upper().isin(MISSING_TOKENS) & (trimmed != "")
        profiles.append({
            "file": raw.name, "column": name, "rows": len(values),
            "blank_rows": int((trimmed == "").sum()),
            "literal_missing_rows": int(literal.sum()),
            "raw_distinct_values": int(values.nunique()),
            "max_char_length": int(values.str.len().max()),
            "outer_space_rows": int((values != trimmed).sum()),
            "replacement_character_rows": int(values.str.contains("\ufffd", regex=False).sum())})
    return profiles


def _key_summary(raw: RawFile, table: pd.DataFrame) -> dict[str, Any]:
    normalized = normalize(table[raw.key], raw.key_family)
    return {
        "file": raw.name, "key_column": raw.key,
        "raw_distinct_keys": int(table[raw.key].nunique()),
        "normalized_distinct_keys": int(normalized.nunique()),
        "normalization_changed_rows": int((table[raw.key] != normalized).sum())}


def _active_status(inspectors: pd.DataFrame) -> pd.DataFrame:
    counts = inspectors.ACTIVE_YN.value_counts(dropna=False).rename_axis("raw_active_yn").reset_index(name="rows")
    counts["standard_active_yn"] = counts.raw_active_yn.map(lambda value: "Y" if value == "Y" else "N")
    return counts


def _summary(files: list[dict[str, Any]], columns: list[dict[str, Any]], groups: pd.DataFrame) -> dict[str, Any]:
    conflicting = groups.payload_versions > 1
    identical = (groups.rows > 1) & (groups.payload_versions == 1)
    return {
        "source_files": len(files),
        "physical_received_rows": sum(file["rows"] for file in files),
        "profiled_columns": len(columns),
        "conflicting_revision_groups": int(conflicting.sum()),
        "conflicting_revision_rows": int(groups.loc[conflicting, "rows"].sum()),
        "identical_duplicate_revision_groups": int(identical.sum()),
        "interpretation": INTERPRETATION}
