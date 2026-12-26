"""KREAM 업무 규칙 검사. 규칙을 더하거나 빼려면 BUSINESS_CHECKS만 바꾼다."""
import pandas as pd

from kream.checks.final.data import FinalData, differing_rows
from kream.checks.final.structure import check_foreign_keys
from kream.checks.logs import RuleLog
from kream.policy import (
    ALLOWED_CODES, CLAIM_RESULT, COMPENSATION_MULTIPLIER, IDENTIFIER_PATTERNS, PREDICTION_CUTOFF_KST)
from kream.rules.numbers import outside, to_number

INSPECTION = "silver_inspection"
JOINED = "silver_inspection_join_ready"
INSPECTOR = "silver_inspector_master"
CATEGORY = "silver_category_parent_lookup"
DICTIONARY = "silver_product_std_dict"
PREDICTION_INPUT = "gold_prediction_input_record_v1"
HOURLY = "gold_inspection_workload_hourly_v1"

CODE_COLUMNS = (
    (CATEGORY, "CAT_LEVEL"), (INSPECTOR, "ACTIVE_YN"), (DICTIONARY, "BANNED_WORD_YN"), (DICTIONARY, "CODE_TYPE"),
    (INSPECTION, "INSP_RESULT"), (JOINED, "INSP_RESULT"))
IDENTIFIER_COLUMNS = ("INSP_ID", "INSPECTOR_EMP_NO", "EMP_NO", "CAT_ID", "PARENT_CAT_ID")

QUANTITY_SUFFIXES = ("_rows", "_minutes", "_duration_min")
QUANTITY_COLUMNS = {
    "TRADE_PRICE_KRW", "INSP_DURATION_MIN", "COMPENSATION_LOSS_KRW", "BASE_RETAIL_KRW", "FAKE_PENALTY_MULTIPLIER",
    "duration_min", "available_minutes_per_person", "estimated_required_people"}

SOURCE_TRACKING_COLUMNS = {"source_bronze_row_id", "source_file", "rule_version"}
REVISION_KEY = ["INSP_ID", "REV_NO"]
REJOINED_FIELDS = (
    ("INSPECTOR_EMP_NO", INSPECTOR, "EMP_NO", {
        "INSPECTOR_EMP_NM": "EMP_NM", "INSPECTOR_DEPT_NM": "DEPT_NM", "INSPECTOR_POSITION_NM": "POSITION_NM"}),
    ("PARENT_CAT_ID", CATEGORY, "CAT_ID", {"PARENT_CAT_NM": "CAT_NM"}))


def allowed_codes(data: FinalData, log: RuleLog) -> None:
    for table, column in CODE_COLUMNS:
        allowed = ALLOWED_CODES[column]
        values = data[table][column].dropna()
        log.add(table, column, "ALLOWED_CODES", len(values), int((~values.isin(allowed)).sum()), " | ".join(allowed))
        log.add_domain(table, column, "ALLOWED_CODES", " | ".join(allowed), "명세·합의된 정제 정책과 실제 CHECK 제약조건")


def column_name_rules(data: FinalData, log: RuleLog) -> None:
    """컬럼 이름만 보고 적용할 수 있는 검사를 테이블마다 이어서 한다."""
    for table, frame in data.tables.items():
        _identifier_formats(table, frame, log)
        _nonnegative_quantities(table, frame, log)
        _claim_rate_range(table, frame, log)


def _identifier_formats(table: str, frame: pd.DataFrame, log: RuleLog) -> None:
    for column in IDENTIFIER_COLUMNS:
        if column in frame:
            pattern = IDENTIFIER_PATTERNS[column]
            values = frame[column].dropna()
            wrong = int((~values.str.fullmatch(pattern)).sum())
            log.add(table, column, "IDENTIFIER_FORMAT", len(values), wrong, pattern)
            log.add_domain(table, column, "IDENTIFIER_FORMAT", pattern, "확정된 ID 정규화 및 표준 형식")


def _nonnegative_quantities(table: str, frame: pd.DataFrame, log: RuleLog) -> None:
    for column in frame:
        if column.endswith(QUANTITY_SUFFIXES) or column in QUANTITY_COLUMNS:
            values = frame[column].dropna()
            log.add(table, column, "NONNEGATIVE", len(values), _count_outside(values, 0),
                    "행 수·금액·소요시간·배수는 0 이상")


def _count_outside(values: pd.Series, low: int, high: int | None = None) -> int:
    return sum(outside(value, low, high) for value in values)


def _claim_rate_range(table: str, frame: pd.DataFrame, log: RuleLog) -> None:
    if "claim_rate_pct" in frame:
        values = frame["claim_rate_pct"].dropna()
        log.add(table, "claim_rate_pct", "CLAIM_RATE_RANGE", len(values), _count_outside(values, 0, 100),
                "청구 건수 비율 0부터 100. 손실률은 100을 넘을 수 있음")


def master_references(data: FinalData, log: RuleLog) -> None:
    for column, master, key in (("INSPECTOR_EMP_NO", INSPECTOR, "EMP_NO"), ("PARENT_CAT_ID", CATEGORY, "CAT_ID")):
        values = data[INSPECTION][column].dropna()
        log.add(INSPECTION, column, "REFERENCE", len(values), int((~values.isin(data[master][key])).sum()),
                "정상 마스터 키 참조")


def product_dictionary(data: FinalData, log: RuleLog) -> None:
    inspection, dictionary, models = data[INSPECTION], data[DICTIONARY], data.product_models
    codes = inspection.ITEM_STD_CODE.dropna()
    log.add(INSPECTION, "ITEM_STD_CODE", "PRODUCT_DICTIONARY", len(codes), int((~codes.isin(models.STD_CODE)).sum()),
            "ITEM_MODEL 유형의 표준 코드 대조")
    log.add(DICTIONARY, "CODE_TYPE,STD_CODE", "SCOPED_CODE_UNIQUENESS", len(dictionary),
            int(dictionary.duplicated(["CODE_TYPE", "STD_CODE"]).sum()), "유형별 코드 유일성. 물리 UNIQUE 제약과 구분")
    names = inspection.ITEM_STD_CODE.map(models.set_index("STD_CODE").STD_KOR_NM)
    log.add(INSPECTION, "ITEM_NM", "STANDARD_PRODUCT_NAME", len(inspection),
            int((inspection.ITEM_NM != names).fillna(True).sum()), "유효 상품 코드의 표준명과 일치")


def inspection_order(data: FinalData, log: RuleLog) -> None:
    frame = data[INSPECTION]
    in_order = (frame.INBOUND_DT <= frame.INSP_DONE_DT) & (frame.INSP_DONE_DT <= frame.EXTRACTED_AT)
    log.add(INSPECTION, "INBOUND_DT,INSP_DONE_DT,EXTRACTED_AT", "TIME_ORDER", len(frame), int((~in_order).sum()),
            "KST 입고 <= 완료 <= 추출")
    log.add(INSPECTION, "REV_NO", "REVISION_RANGE", len(frame),
            _count_outside(frame.REV_NO, 1), "개정 번호는 1 이상")


def rejoined_inspection(data: FinalData, log: RuleLog) -> None:
    """조회용 결합 데이터의 공유 컬럼이 정상 검수와 한 행씩 같은지 본다."""
    inspection, joined = data[INSPECTION], data[JOINED]
    shared = [column for column in inspection if column not in SOURCE_TRACKING_COLUMNS]
    merged = joined[shared].merge(inspection[shared], on=REVISION_KEY, how="outer", suffixes=("_join", "_fact"),
                                  indicator=True, validate="one_to_one")
    different = merged["_merge"] != "both"
    for column in shared:
        if column not in REVISION_KEY:
            different |= differing_rows(merged[column + "_join"], merged[column + "_fact"])
    log.add(JOINED, ",".join(shared), "REJOIN_FACT", len(merged), int(different.sum()),
            "공유 업무 컬럼 전체가 정상 검수와 일치")


def rejoined_masters(data: FinalData, log: RuleLog) -> None:
    joined = data[JOINED]
    for reference, master, key, fields in REJOINED_FIELDS:
        lookup = data[master].set_index(key)
        for column, source in fields.items():
            expected = joined[reference].map(lookup[source])
            log.add(JOINED, column, "REJOIN_MASTER", len(joined), int(differing_rows(joined[column], expected).sum()),
                    "사번 또는 카테고리 키로 정규 마스터 재조인")


def compensation(data: FinalData, log: RuleLog) -> None:
    joined = data[JOINED]
    failed = sum(
        not _is_compensation(stored, price, claimed) for stored, price, claimed in zip(
            joined.COMPENSATION_LOSS_KRW, joined.TRADE_PRICE_KRW, joined.INSP_RESULT.eq(CLAIM_RESULT).fillna(False)))
    log.add(JOINED, "COMPENSATION_LOSS_KRW", "COMPENSATION", len(joined), failed,
            "CLAIM_FAKE_PASS이면 거래가 × 3, 그 외 0. Decimal로 검증")


def _is_compensation(stored: object, price: object, claimed: bool) -> bool:
    amount, unit_price = to_number(stored), to_number(price) if claimed else 0
    return None not in (amount, unit_price) and amount == unit_price * COMPENSATION_MULTIPLIER


def prediction_cutoff(data: FinalData, log: RuleLog) -> None:
    frame = data[PREDICTION_INPUT]
    late = (
        (frame.insp_done_dt_kst > PREDICTION_CUTOFF_KST) | (frame.extracted_at_kst > PREDICTION_CUTOFF_KST)
        | (frame.prediction_cutoff_kst != PREDICTION_CUTOFF_KST))
    log.add(PREDICTION_INPUT, "insp_done_dt_kst,extracted_at_kst", "CUTOFF_LEAKAGE", len(frame), int(late.sum()),
            "검수 완료와 추출 시각 모두 예측 기준 시각 이내")


def hour_range(data: FinalData, log: RuleLog) -> None:
    frame = data[HOURLY]
    log.add(HOURLY, "done_hour_kst", "HOUR_RANGE", len(frame), _count_outside(frame.done_hour_kst, 0, 23), "시간대 0부터 23")


# 이 순서가 결과 CSV의 행 순서다.
BUSINESS_CHECKS = (
    allowed_codes, column_name_rules, master_references, product_dictionary, inspection_order, rejoined_inspection,
    rejoined_masters, compensation, check_foreign_keys, prediction_cutoff, hour_range)
