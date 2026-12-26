"""내보낸 결과의 숫자 칸을 읽는다."""
import re
from decimal import Decimal

NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def to_number(value: object) -> Decimal | None:
    """NULL이거나 숫자로 읽을 수 없으면 None."""
    return Decimal(value) if isinstance(value, str) and NUMBER.fullmatch(value) else None


def outside(value: object, low: int, high: int | None = None) -> bool:
    """범위를 벗어났는지 본다. 읽을 수 없는 값은 범위 안이라고 확인할 수 없으므로 벗어난 것으로 센다."""
    number = to_number(value)
    return number is None or number < low or (high is not None and number > high)
