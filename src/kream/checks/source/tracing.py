"""원본 행과 정제 결과의 대조. SOURCE_CHECKS의 순서가 결과 파일의 순서다."""
from collections import Counter
from decimal import Decimal

import pandas as pd

from kream.checks.logs import SourceLog
from kream.checks.source.disposition import ORIGINAL_FIELDS, Disposition
from kream.checks.source.raw import REVISION_KEY, TIME_COLUMNS, RawDiagnosis
from kream.data.export import Export
from kream.data.raw_files import CATEGORIES, INSPECTIONS, INSPECTORS, JOINED_INSPECTIONS
from kream.rules.column_types import FixedDecimal, column_type
from kream.rules.units import CONVERTED, Reading


def _payload_preserved(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    log.add("AUDIT_ORIGINAL_PAYLOAD", len(ORIGINAL_FIELDS) * (len(done.quarantined) + done.excluded_rows),
            done.payload_failures,
            "격리·제외의 원본 13개 필드와 공급 CSV 대조. CSV NULL의 SQL NULL 적재 표현은 별도 계수")


def _values_converted(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    failures: Counter[str] = Counter()
    price_type, duration_type = (_stored_type(export, name) for name in ("TRADE_PRICE_KRW", "INSP_DURATION_MIN"))
    for record in done.silver:
        index = int(record["source_bronze_row_id"]) - 1
        failures["PRICE_FROM_SOURCE"] += not _same_amount(
            raw.prices[index], record["TRADE_PRICE_KRW"], price_type)
        failures["DURATION_FROM_SOURCE"] += not _same_amount(
            raw.durations[index], record["INSP_DURATION_MIN"], duration_type)
        for column in TIME_COLUMNS:
            expected = raw.times[column].iat[index]
            failures["TIME_FROM_SOURCE"] += (
                pd.isna(expected) or expected.strftime("%Y-%m-%d %H:%M:%S") != record[column])
    for name, failed in failures.items():
        checked = len(done.silver) * (len(TIME_COLUMNS) if name == "TIME_FROM_SOURCE" else 1)
        log.add(name, checked, failed, "원본 물리 행에서 확정한 금액·분 단위·KST 시각 변환과 정상 결과 대조")


def _stored_type(export: Export, column: str) -> FixedDecimal:
    declared = {item["column_name"]: item["column_type"] for item in export.catalog.columns_of(INSPECTIONS.silver_table)}
    return column_type(declared[column])


def _same_amount(reading: Reading, stored: str | None, stored_type: FixedDecimal) -> bool:
    """원본에서 계산한 값을 저장한 컬럼의 소수 자리까지 반올림해 비교한다."""
    amount, _ = reading
    return amount is not None and stored_type.rounded(amount) == Decimal(stored)


def _every_row_placed_once(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    log.add("SOURCE_PARTITION", len(raw.inspections), _misplaced(len(raw.inspections), {
        row: len(kinds) for row, kinds in done.placements.items()}),
        "원본 335,000행이 정상·격리·제외 중 정확히 한 곳에 존재")


def _misplaced(size: int, times_seen: dict[int, int]) -> int:
    inside = sum(times_seen.get(row, 0) != 1 for row in range(1, size + 1))
    return inside + sum(row < 1 or row > size for row in times_seen)


def _errors_quarantined(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    conflict = _row_numbers(raw.conflict)
    log.add("CONFLICT_ALL_QUARANTINED", len(conflict), len(conflict - done.quarantined),
            "동일 검수 ID·개정의 내용 충돌은 양쪽 모두 격리")
    wrong_time = _row_numbers(raw.time_error)
    log.add("TIME_ERRORS_QUARANTINED", len(wrong_time), len(wrong_time - done.quarantined),
            "해석 불가·시간 역전 행 모두 격리")


def _row_numbers(flags: pd.Series) -> set[int]:
    return {number for number, flagged in enumerate(flags, 1) if flagged}


def _active_policy(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    staff = export.read(INSPECTORS.silver_table)
    failed = sum(
        row.ACTIVE_YN != ("Y" if raw.inspectors.iloc[int(row.source_bronze_row_id) - 1].ACTIVE_YN == "Y" else "N")
        for row in staff.itertuples())
    log.add("ACTIVE_POLICY_FROM_RAW", len(staff), failed, "원본이 정확히 대문자 Y이면 Y, 나머지는 N")


def _bad_numbers_quarantined(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    unreadable = {
        number for number, (price, duration) in enumerate(zip(raw.prices, raw.durations), 1)
        if price[1] != CONVERTED or duration[1] != CONVERTED}
    log.add("NUMERIC_ERRORS_QUARANTINED", len(unreadable), len(unreadable - done.quarantined),
            "금액 결측·음수·해석 실패 또는 소요시간 오류 행은 모두 격리")


def _latest_valid_revision(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    valid = raw.normalized.loc[~done.quarantine_flags(len(raw.inspections)), REVISION_KEY]
    latest = pd.to_numeric(valid.REV_NO, errors="coerce").groupby(valid.INSP_ID).max()
    failed = sum(Decimal(row["REV_NO"]) != Decimal(str(latest.loc[row["INSP_ID"]])) for row in done.silver)
    log.add("LATEST_VALID_REVISION", len(done.silver), failed,
            "격리 행을 제거한 뒤 검수 ID별 최고 유효 개정 채택")


def _raw_files_paired(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    """원천 검수와 조인 통합본에서 짝지은 두 행의 13개 공유 필드가 같은지 본다."""
    left = raw.inspections.to_numpy()
    right = raw.tables[JOINED_INSPECTIONS.name][list(raw.inspections)].to_numpy()
    seen_left: set[int] = set()
    seen_right: set[int] = set()
    pairs = failed = 0
    for record in export.records("asis_inspection_join_row_pair_v1"):
        a, b = int(record["inspection_bronze_row_id"]), int(record["join_ready_bronze_row_id"])
        pairs += 1
        in_range = 1 <= a <= len(left) and 1 <= b <= len(right)
        if not in_range or a in seen_left or b in seen_right:
            failed += 1
            continue
        seen_left.add(a)
        seen_right.add(b)
        failed += any(x != y for x, y in zip(left[a - 1], right[b - 1]))
    log.add("RAW_SOURCE_PAIRING", pairs, failed + abs(len(left) - pairs),
            "원천·조인 통합본의 13개 공유 필드가 대응 행끼리 같고 원본 물리 행 번호가 일대일인지 확인")


def _masters_placed_once(raw: RawDiagnosis, done: Disposition, export: Export, log: SourceLog) -> None:
    for master in (INSPECTORS, CATEGORIES):
        size = len(raw.tables[master.name])
        base = master.silver_table.removeprefix("silver_")
        seen = Counter(
            int(record["source_bronze_row_id"])
            for layer in ("silver_", "quarantine_", "excluded_") for record in export.records(layer + base))
        log.add("MASTER_PARTITION_" + master.key, size, _misplaced(size, seen),
                "원본 마스터의 모든 물리 행이 정상·격리·제외 중 정확히 한 곳에 존재")


SOURCE_CHECKS = (
    _payload_preserved, _values_converted, _every_row_placed_once, _errors_quarantined, _active_policy,
    _bad_numbers_quarantined, _latest_valid_revision, _raw_files_paired, _masters_placed_once)
