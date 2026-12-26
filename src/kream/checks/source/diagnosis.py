"""원본의 오염 종류별 행 수를 세고, 이전 SQL 진단 기록과 비교한다."""
from collections import Counter
from collections.abc import Callable
from typing import Any

from kream.checks.source.raw import RawDiagnosis
from kream.data.export import Export
from kream.data.raw_files import CATEGORIES, INSPECTIONS, INSPECTORS
from kream.policy import IDENTIFIER_PATTERNS
from kream.rules.identifiers import normalize

# 이전 SQL 진단 작업에 기록된 값.
SQL_DIAGNOSIS = {
    "PHYSICAL_INSPECTIONS": 335000, "DISTINCT_INSPECTION_IDS": 300000, "REVISION_2_ROWS": 22600,
    "CONFLICT_GROUPS": 2400, "CONFLICT_ROWS": 4800, "EXACT_DUPLICATE_ROWS": 10000,
    "DONE_BEFORE_INBOUND": 3165, "EXTRACTED_BEFORE_DONE": 2891}


def diagnose(raw: RawDiagnosis, export: Export) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []

    def add(column: str, issue: str, rows: int, meaning: str, source: str = INSPECTIONS.name,
            denominator: int = len(raw.inspections)) -> None:
        rows = int(rows)
        metrics.append({
            "source_file": source, "column_name": column, "issue": issue, "rows": rows,
            "denominator": denominator, "ratio_pct": round(rows / denominator * 100, 6) if denominator else None,
            "meaning": meaning})

    add("DATETIME", "UNPARSEABLE_TIME", raw.unparseable_time.sum(),
        "어느 필수 시각이든 지원 형식이나 실제 달력 해석 실패")
    add("DATETIME", "DONE_BEFORE_INBOUND", raw.done_before_inbound.sum(), "검수 완료가 입고보다 빠름")
    add("DATETIME", "EXTRACTED_BEFORE_DONE", raw.extracted_before_done.sum(), "추출이 완료보다 빠름")
    add("DATETIME", "TIME_ORDER_ERROR_UNIQUE", raw.time_error.sum(), "필수 시각 해석 실패 또는 시간 역전의 고유 행 수")
    for column, readings in (("TRADE_PRICE_KRW", raw.prices), ("INSP_DURATION_MIN", raw.durations)):
        for status, rows in Counter(status for _, status in readings).items():
            add(column, status, rows, "정의된 단위·형식에 따른 원본 해석 상태. CONVERTED는 변환 가능한 정상 후보")
    _diagnose_identifiers(raw, add)
    _diagnose_references(raw, export, add)
    add(INSPECTORS.name, "NONSTANDARD_ACTIVE_CODE", raw.nonstandard_active.sum(),
        "원본이 정확히 Y 또는 N이 아닌 행. 확정 정책으로 N 처리",
        source=INSPECTORS.name, denominator=len(raw.inspectors))
    return metrics


def _diagnose_identifiers(raw: RawDiagnosis, add: Callable[..., None]) -> None:
    for column, family in (("INSP_ID", "INSP"), ("INSPECTOR_EMP_NO", "KRM"), ("PARENT_CAT_ID", "CAT")):
        original = raw.inspections[column]
        cleaned = normalize(original, family)
        add(column, "NORMALIZATION_CHANGED", cleaned.ne(original).sum(), "명세와 확정 규칙에 따른 표기 정규화 후보")
        add(column, "INVALID_FORMAT_AFTER_NORMALIZATION",
            (~cleaned.str.fullmatch(IDENTIFIER_PATTERNS[column])).sum(),
            "정규화 후 형식 불일치. 결측과 마스터 참조 문제는 별도 판단")


def _diagnose_references(raw: RawDiagnosis, export: Export, add: Callable[..., None]) -> None:
    dictionary = export.read("silver_product_std_dict")
    inspections = raw.inspections
    names = dictionary[dictionary.CODE_TYPE == "ITEM_MODEL"].set_index("STD_CODE").STD_KOR_NM
    add("ITEM_NM", "NOT_EXACT_STANDARD_NAME",
        inspections.ITEM_NM.ne(inspections.ITEM_STD_CODE.map(names)).fillna(True).sum(),
        "원본 상품 코드를 기준으로 공식 표준명과 정확히 일치하지 않는 행. 복구 가능 여부와 구분")
    results = set(dictionary.loc[dictionary.CODE_TYPE == "INSP_RESULT", "STD_CODE"])
    add("INSP_RESULT", "NONSTANDARD_RAW_RESULT", (~inspections.INSP_RESULT.isin(results)).sum(),
        "원본 판정이 사전의 표준 코드와 정확히 일치하지 않음")
    for column, master in (("INSPECTOR_EMP_NO", INSPECTORS), ("PARENT_CAT_ID", CATEGORIES)):
        known = export.read(master.silver_table)[master.key]
        add(column, "NO_VALID_SILVER_MASTER",
            (~normalize(inspections[column], master.key_family).isin(known)).sum(),
            "정규화 후보가 최종 정상 마스터에 없는 행. 결측·유령·격리 마스터 참조를 포함하며 복구 전 진단")


def compare_with_sql(raw: RawDiagnosis) -> list[dict[str, Any]]:
    measured = {
        "PHYSICAL_INSPECTIONS": len(raw.inspections),
        "DISTINCT_INSPECTION_IDS": raw.normalized.INSP_ID.nunique(),
        "REVISION_2_ROWS": (raw.inspections.REV_NO == "2").sum(),
        "CONFLICT_GROUPS": len(raw.conflict_keys),
        "CONFLICT_ROWS": raw.conflict.sum(),
        "EXACT_DUPLICATE_ROWS": raw.inspections.duplicated().sum(),
        "DONE_BEFORE_INBOUND": raw.done_before_inbound.sum(),
        "EXTRACTED_BEFORE_DONE": raw.extracted_before_done.sum()}
    return [{
        "metric": name, "pandas_value": int(measured[name]), "previous_sql_value": recorded,
        "difference": int(measured[name]) - recorded,
        "source": "이전 SQL 진단 작업 기록. 공급 CSV를 직접 읽어 동일 정의로 재확인"}
        for name, recorded in SQL_DIAGNOSIS.items()]
