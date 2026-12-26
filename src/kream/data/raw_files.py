"""상대팀이 공급한 원본 CSV 5개의 이름, 예상 행 수, 컬럼 순서."""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class RawFile:
    name: str
    expected_rows: int
    columns: tuple[str, ...]
    key: str
    key_family: str
    silver_table: str

    def read(self, folder: Path) -> pd.DataFrame:
        """빈 값과 글자 NULL을 바꾸지 않고 원문 그대로 읽는다."""
        return pd.read_csv(folder / self.name, dtype="string", keep_default_na=False, na_filter=False,
                           encoding="utf-8-sig")


DICTIONARY = RawFile(
    "kream_product_std_dict.csv", 32,
    ("DICT_ID", "CODE_TYPE", "STD_CODE", "STD_KOR_NM", "SYNONYM_LIST", "BANNED_WORD_YN",
     "BASE_RETAIL_KRW", "FAKE_PENALTY_MULTIPLIER"),
    "DICT_ID", "DICT", "silver_product_std_dict")
CATEGORIES = RawFile(
    "kream_category_parent_lookup.csv", 1050,
    ("CAT_ID", "CAT_NM", "CAT_LEVEL", "REG_DT"),
    "CAT_ID", "CAT", "silver_category_parent_lookup")
INSPECTORS = RawFile(
    "kream_inspector_master.csv", 3150,
    ("EMP_NO", "EMP_NM", "DEPT_NM", "POSITION_NM", "HIRE_DT", "ACTIVE_YN"),
    "EMP_NO", "KRM", "silver_inspector_master")
INSPECTIONS = RawFile(
    "kream_inspection_300000.csv", 335000,
    ("INSP_ID", "REV_NO", "ITEM_STD_CODE", "ITEM_NM", "PARENT_CAT_ID", "TRADE_PRICE_KRW",
     "INSP_DURATION_MIN", "INSP_RESULT", "INSPECTOR_EMP_NO", "INBOUND_DT", "INSP_DONE_DT",
     "EXTRACTED_AT", "INSP_MEMO"),
    "INSP_ID", "INSP", "silver_inspection")
JOINED_INSPECTIONS = RawFile(
    "kream_inspection_join_ready.csv", 335000,
    ("INSP_ID", "REV_NO", "ITEM_STD_CODE", "ITEM_NM", "PARENT_CAT_ID", "PARENT_CAT_NM", "TRADE_PRICE_KRW",
     "INSP_DURATION_MIN", "INSP_RESULT", "COMPENSATION_LOSS_KRW", "INSPECTOR_EMP_NO", "INSPECTOR_EMP_NM",
     "INSPECTOR_DEPT_NM", "INSPECTOR_POSITION_NM", "INBOUND_DT", "INSP_DONE_DT", "EXTRACTED_AT", "INSP_MEMO"),
    "INSP_ID", "INSP", "silver_inspection_join_ready")

RAW_FILES = (DICTIONARY, CATEGORIES, INSPECTORS, INSPECTIONS, JOINED_INSPECTIONS)
