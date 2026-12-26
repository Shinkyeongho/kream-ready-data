"""원본 CSV만 보고 알 수 있는 사실. 같은 계산을 여러 검사에서 함께 쓴다."""
from functools import cached_property
from pathlib import Path

import pandas as pd

from kream.data.raw_files import INSPECTIONS, INSPECTORS, RAW_FILES
from kream.rules.identifiers import normalize
from kream.rules.timestamps import to_kst
from kream.rules.units import Reading, read_duration, read_price

TIME_COLUMNS = ["INBOUND_DT", "INSP_DONE_DT", "EXTRACTED_AT"]
REVISION_KEY = ["INSP_ID", "REV_NO"]


class RawDiagnosis:
    def __init__(self, raw_dir: Path) -> None:
        self.tables = {raw.name: raw.read(raw_dir) for raw in RAW_FILES}
        self.inspections = self.tables[INSPECTIONS.name]
        self.inspectors = self.tables[INSPECTORS.name]

    @cached_property
    def times(self) -> dict[str, pd.Series]:
        return {column: to_kst(self.inspections[column]) for column in TIME_COLUMNS}

    @cached_property
    def unparseable_time(self) -> pd.Series:
        return pd.DataFrame({name: values.isna() for name, values in self.times.items()}).any(axis=1)

    @cached_property
    def done_before_inbound(self) -> pd.Series:
        return self.times["INSP_DONE_DT"] < self.times["INBOUND_DT"]

    @cached_property
    def extracted_before_done(self) -> pd.Series:
        return self.times["EXTRACTED_AT"] < self.times["INSP_DONE_DT"]

    @cached_property
    def time_error(self) -> pd.Series:
        return self.unparseable_time | self.done_before_inbound | self.extracted_before_done

    @cached_property
    def prices(self) -> list[Reading]:
        return [read_price(value) for value in self.inspections.TRADE_PRICE_KRW]

    @cached_property
    def durations(self) -> list[Reading]:
        return [read_duration(value) for value in self.inspections.INSP_DURATION_MIN]

    @cached_property
    def normalized(self) -> pd.DataFrame:
        ids = normalize(self.inspections.INSP_ID, INSPECTIONS.key_family)
        return self.inspections.assign(INSP_ID=ids)

    @cached_property
    def conflict_keys(self) -> pd.Index:
        versions = self.normalized.drop_duplicates().groupby(REVISION_KEY).size()
        return versions[versions > 1].index

    @cached_property
    def conflict(self) -> pd.Series:
        keys = pd.MultiIndex.from_frame(self.normalized[REVISION_KEY])
        return pd.Series(keys.isin(self.conflict_keys))

    @cached_property
    def nonstandard_active(self) -> pd.Series:
        return ~self.inspectors.ACTIVE_YN.isin(["Y", "N"])
