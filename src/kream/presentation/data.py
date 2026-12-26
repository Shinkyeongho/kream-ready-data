"""발표 통계의 입력. 검수와 검수원·카테고리를 합친 CSV 하나를 읽는다."""
from functools import cached_property
from pathlib import Path

import pandas as pd

from kream.policy import GENERAL_PERIOD


class PresentationData:
    def __init__(self, inspections: pd.DataFrame) -> None:
        self.inspections = inspections

    @classmethod
    def read(cls, path: Path) -> "PresentationData":
        return cls(pd.read_csv(path, low_memory=False))

    @cached_property
    def first_inspections(self) -> pd.DataFrame:
        """일반 검수: 2022년 1월부터 2026년 8월까지 끝난 최초 개정."""
        start, end = GENERAL_PERIOD
        frame = self.inspections.assign(
            INSP_DONE_DT=pd.to_datetime(self.inspections["INSP_DONE_DT"], errors="coerce"))
        return frame[
            (frame["REV_NO"] == 1) & (frame["INSP_DONE_DT"] >= start) & (frame["INSP_DONE_DT"] < end)].copy()

    @cached_property
    def second_inspections(self) -> pd.DataFrame:
        return self.inspections[self.inspections["REV_NO"] == 2].copy()

    @cached_property
    def latest_states(self) -> pd.DataFrame:
        """검수 ID마다 가장 높은 개정 한 건."""
        return self.inspections.sort_values("REV_NO").groupby("INSP_ID").last().reset_index()

    @cached_property
    def inspectors(self) -> pd.DataFrame:
        return self.inspections.drop_duplicates(subset=["INSPECTOR_EMP_NO"]).copy()
