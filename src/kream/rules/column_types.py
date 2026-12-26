"""MySQL 컬럼 타입 선언을 읽어 값의 형식·길이·범위를 검사한다."""
import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

import pandas as pd

from kream.rules.numbers import to_number

TEXT_BYTE_LIMITS = {"text": 65535, "mediumtext": 16777215, "longtext": 4294967295}
INTEGER_BITS = {"bigint": 64, "int": 32, "tinyint": 8}


class ColumnType(Protocol):
    def accepts(self, values: pd.Series) -> pd.Series:
        """NULL이 아닌 값마다 선언한 타입에 맞는지 True/False를 돌려준다."""


@dataclass(frozen=True)
class LimitedText:
    length: int

    def accepts(self, values: pd.Series) -> pd.Series:
        return values.str.len() <= self.length


@dataclass(frozen=True)
class FreeText:
    byte_limit: int

    def accepts(self, values: pd.Series) -> pd.Series:
        return values.map(lambda value: len(value.encode("utf-8")) <= self.byte_limit)


@dataclass(frozen=True)
class FixedDecimal:
    precision: int
    scale: int

    def accepts(self, values: pd.Series) -> pd.Series:
        return values.map(self._fits)

    def rounded(self, amount: Decimal) -> Decimal:
        """이 컬럼에 저장할 때와 같은 자리에서 반올림한다."""
        return amount.quantize(Decimal(1).scaleb(-self.scale), rounding=ROUND_HALF_UP)

    def _fits(self, value: str) -> bool:
        number = to_number(value)
        decimals = len(value.partition(".")[2])
        return (number is not None and decimals <= self.scale
                and abs(number) < Decimal(10) ** (self.precision - self.scale))


@dataclass(frozen=True)
class CalendarTime:
    pattern: str
    format: str

    def accepts(self, values: pd.Series) -> pd.Series:
        parsed = pd.to_datetime(values, format=self.format, errors="coerce")
        return values.str.fullmatch(self.pattern) & parsed.notna()


@dataclass(frozen=True)
class WholeNumber:
    bits: int
    unsigned: bool

    def accepts(self, values: pd.Series) -> pd.Series:
        low = 0 if self.unsigned else -(2 ** (self.bits - 1))
        high = 2 ** (self.bits if self.unsigned else self.bits - 1) - 1
        return values.map(lambda value: bool(re.fullmatch(r"-?\d+", value)) and low <= int(value) <= high)


@dataclass(frozen=True)
class AnyValue:
    def accepts(self, values: pd.Series) -> pd.Series:
        return pd.Series(True, index=values.index)


CALENDAR_TYPES = {
    "date": CalendarTime(r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
    "datetime": CalendarTime(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", "%Y-%m-%d %H:%M:%S"),
}

TYPE_READERS: tuple[tuple[str, Callable[[re.Match[str]], ColumnType]], ...] = (
    (r"(?:var)?char\((\d+)\)", lambda found: LimitedText(int(found[1]))),
    (r"(date|datetime)$", lambda found: CALENDAR_TYPES[found[1]]),
    (r"decimal\((\d+),(\d+)\)", lambda found: FixedDecimal(int(found[1]), int(found[2]))),
    (r"(bigint|int|tinyint)", lambda found: WholeNumber(INTEGER_BITS[found[1]], "unsigned" in found.string)),
    (r"(text|mediumtext|longtext)$", lambda found: FreeText(TEXT_BYTE_LIMITS[found[1]])),
)


def column_type(declaration: str) -> ColumnType:
    for pattern, build in TYPE_READERS:
        found = re.match(pattern, declaration)
        if found:
            return build(found)
    return AnyValue()
