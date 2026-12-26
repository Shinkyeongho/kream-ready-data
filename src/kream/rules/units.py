"""금액은 원, 소요시간은 분으로 바꾼다. 해석하지 못한 값은 사유를 함께 돌려준다."""
import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from kream.policy import MISSING_TOKENS, USD_TO_KRW

CONVERTED = "CONVERTED"
Reading = tuple[Decimal | None, str]


@dataclass(frozen=True)
class UnitRule:
    pattern: str
    convert: Callable[[str], Decimal | None]


@dataclass(frozen=True)
class UnitReader:
    """표기별 변환 규칙을 위에서부터 차례로 시도한다. 새 표기는 rules에 한 줄을 더한다."""

    unreadable: str
    rules: tuple[UnitRule, ...]
    rejected: Callable[[str], str | None]

    def __call__(self, value: str) -> Reading:
        reason = self.rejected(value)
        if reason:
            return None, reason
        for rule in self.rules:
            if re.fullmatch(rule.pattern, value):
                amount = rule.convert(value)
                if amount is not None:
                    return amount, CONVERTED
        return None, self.unreadable


def _won(value: str) -> Decimal | None:
    digits = value[:-1].replace(",", "")
    return Decimal(digits) if len(digits) <= 12 else None


def _is_missing(value: str) -> bool:
    return value.strip().upper() in MISSING_TOKENS


def _rejected_price(value: str) -> str | None:
    if _is_missing(value):
        return "MISSING_PRICE"
    return "NEGATIVE_PRICE" if re.fullmatch(r"-[0-9]+(?:\.[0-9]+)?", value) else None


def _rejected_duration(value: str) -> str | None:
    if value.strip() == "-999":
        return "SENTINEL_MINUS_999"
    return "MISSING_DURATION" if _is_missing(value) else None


read_price = UnitReader(
    unreadable="PRICE_FORMAT_OR_RANGE_REVIEW",
    rejected=_rejected_price,
    rules=(
        UnitRule(r"[0-9]{1,12}(?:\.[0-9]{1,4})?", Decimal),
        UnitRule(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)원", _won),
        UnitRule(r"[0-9]{1,12}(?:\.[0-9]{1,4})?만원", lambda value: Decimal(value[:-2]) * 10000),
        UnitRule(r"\$[0-9]{1,12}(?:\.[0-9]{1,4})?", lambda value: Decimal(value[1:]) * USD_TO_KRW),
    ))

read_duration = UnitReader(
    unreadable="DURATION_FORMAT_OR_RANGE_REVIEW",
    rejected=_rejected_duration,
    rules=(
        UnitRule(r"[0-9]{1,9}(?:\.[0-9]{1,4})?", Decimal),
        UnitRule(r"[0-9]{1,9}분\(min\)", lambda value: Decimal(value[:-6])),
        UnitRule(r"[0-9]{1,9}초\(sec\)", lambda value: Decimal(value[:-6]) / 60),
        UnitRule(r"[0-9]{1,9}s", lambda value: Decimal(value[:-1]) / 60),
    ))
