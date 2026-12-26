"""최종 내보내기에서 원본 행마다 정상·격리·제외 가운데 어디로 갔는지 읽는다."""
from dataclasses import dataclass, field

import pandas as pd

from kream.checks.source.raw import RawDiagnosis
from kream.data.export import Export

# 격리·제외 테이블에 남긴 원본 13개 필드가 어느 원본 컬럼에서 왔는지.
ORIGINAL_FIELDS = {
    "original_insp_id": "INSP_ID", "original_rev_no": "REV_NO", "original_item_std_code": "ITEM_STD_CODE",
    "original_item_name": "ITEM_NM", "original_parent_cat_id": "PARENT_CAT_ID",
    "original_trade_price": "TRADE_PRICE_KRW", "original_duration": "INSP_DURATION_MIN",
    "original_insp_result": "INSP_RESULT", "original_inspector_emp_no": "INSPECTOR_EMP_NO",
    "original_inbound_dt": "INBOUND_DT", "original_done_dt": "INSP_DONE_DT",
    "original_extracted_at": "EXTRACTED_AT", "original_memo": "INSP_MEMO"}


@dataclass
class Disposition:
    """행별 처리 결과. 열쇠는 1부터 시작하는 원본 물리 행 번호다."""

    placements: dict[int, list[str]] = field(default_factory=dict)
    quarantined: set[int] = field(default_factory=set)
    excluded_rows: int = 0
    payload_failures: int = 0
    null_representations: int = 0
    silver: list[dict[str, str | None]] = field(default_factory=list)

    def quarantine_flags(self, size: int) -> pd.Series:
        return pd.Series([row in self.quarantined for row in range(1, size + 1)])


def read_disposition(raw: RawDiagnosis, export: Export) -> Disposition:
    result = Disposition()
    source = raw.inspections.to_dict("records")
    for table, kind in (("quarantine_inspection", "QUARANTINE"), ("excluded_inspection", "EXCLUDED")):
        for record in export.records(table):
            row = int(record["bronze_row_id"])
            result.placements.setdefault(row, []).append(kind)
            if kind == "QUARANTINE":
                result.quarantined.add(row)
            else:
                result.excluded_rows += 1
            _compare_payload(record, source[row - 1], result)
    for record in export.records("silver_inspection"):
        result.placements.setdefault(int(record["source_bronze_row_id"]), []).append("SILVER")
        result.silver.append(record)
    return result


def _compare_payload(record: dict[str, str | None], source: dict[str, str], result: Disposition) -> None:
    """CSV의 글자 NULL은 적재할 때 SQL NULL이 되므로 위반이 아니라 표현 차이로 센다."""
    for kept, original in ORIGINAL_FIELDS.items():
        if record[kept] is None and source[original] == "NULL":
            result.null_representations += 1
        elif record[kept] != source[original]:
            result.payload_failures += 1
