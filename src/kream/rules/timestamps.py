"""원본 시각을 한국 시각으로 통일한다. 시간대 표기가 없으면 이미 한국 시각으로 본다."""
from dataclasses import dataclass

import pandas as pd

UTC_TO_KST = pd.Timedelta(hours=9)


@dataclass(frozen=True)
class TimestampFormat:
    pattern: str
    format: str
    shift: pd.Timedelta | None = None


FORMATS = (
    TimestampFormat(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", "%Y-%m-%dT%H:%M:%SZ", UTC_TO_KST),
    TimestampFormat(r"\d{14}", "%Y%m%d%H%M%S"),
    TimestampFormat(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", "%Y-%m-%d %H:%M:%S"),
    TimestampFormat(r"\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}", "%Y/%m/%d %H:%M:%S"),
    TimestampFormat(r"\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}:\d{2}", "%Y.%m.%d %H:%M:%S"),
)


def to_kst(values: pd.Series) -> pd.Series:
    """해석하지 못한 시각은 NaT로 남긴다."""
    result = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    for known in FORMATS:
        matched = values.str.fullmatch(known.pattern)
        moments = pd.to_datetime(values[matched], format=known.format, errors="coerce")
        result.loc[matched] = moments if known.shift is None else moments + known.shift
    return result
