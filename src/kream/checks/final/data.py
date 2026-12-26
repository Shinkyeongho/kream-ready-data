"""재검증 규칙이 함께 쓰는 최종 테이블 묶음."""
from dataclasses import dataclass

import pandas as pd

from kream.data.catalog import MANIFEST_TABLE, Catalog
from kream.data.export import Export

SQL_NULL_MARK = "__SQL_NULL__"


@dataclass(frozen=True)
class FinalData:
    catalog: Catalog
    tables: dict[str, pd.DataFrame]
    manifest: pd.DataFrame

    def __getitem__(self, table: str) -> pd.DataFrame:
        return self.tables[table]

    @property
    def product_models(self) -> pd.DataFrame:
        dictionary = self["silver_product_std_dict"]
        return dictionary[dictionary.CODE_TYPE == "ITEM_MODEL"]


def read_final(export: Export, scope: list[str]) -> FinalData:
    manifest = export.read(MANIFEST_TABLE).set_index("table_name")
    return FinalData(export.catalog, {table: export.read(table) for table in scope}, manifest)


def differing_rows(left: pd.Series, right: pd.Series) -> pd.Series:
    """양쪽이 모두 NULL이면 같은 값으로 본다."""
    return left.fillna(SQL_NULL_MARK) != right.fillna(SQL_NULL_MARK)
