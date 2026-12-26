"""값 하나를 해석하는 규칙: 식별자, 금액, 소요시간, 시각, 컬럼 타입."""
from decimal import Decimal

import pandas as pd
import pytest

from kream.rules.column_types import column_type
from kream.rules.identifiers import normalize
from kream.rules.timestamps import to_kst
from kream.rules.units import CONVERTED, read_duration, read_price


@pytest.mark.parametrize(("family", "raw", "expected"), [
    ("INSP", " INSP_000123 ", "INSP_000123"),
    ("INSP", "ＩＮＳＰ＿００００１２", "INSP_000012"),
    ("INSP", "insp-000123", "INSP_000123"),
    ("INSP", "000123", "INSP_000123"),
    ("INSP", "00123", "00123"),
    ("KRM", "KRM-000007", "KRM000007"),
    ("CAT", "CAT-00017", "CAT_00017"),
    ("CAT", "00017", "00017"),
])
def test_identifier_is_restored_only_when_the_rule_is_known(family, raw, expected):
    assert normalize(pd.Series([raw]), family).item() == expected


@pytest.mark.parametrize(("raw", "amount", "status"), [
    ("150000", Decimal(150000), CONVERTED),
    ("150,000원", Decimal(150000), CONVERTED),
    ("15.5만원", Decimal(155000), CONVERTED),
    ("$100.00", Decimal(135000), CONVERTED),
    ("N/A", None, "MISSING_PRICE"),
    (" ", None, "MISSING_PRICE"),
    ("-150000", None, "NEGATIVE_PRICE"),
    ("15,00원", None, "PRICE_FORMAT_OR_RANGE_REVIEW"),
    ("1234567890123원", None, "PRICE_FORMAT_OR_RANGE_REVIEW"),
    ("약 십만원", None, "PRICE_FORMAT_OR_RANGE_REVIEW"),
])
def test_price_becomes_won_or_a_reason(raw, amount, status):
    assert read_price(raw) == (amount, status)


@pytest.mark.parametrize(("raw", "minutes", "status"), [
    ("12", Decimal(12), CONVERTED),
    ("12분(min)", Decimal(12), CONVERTED),
    ("90초(sec)", Decimal("1.5"), CONVERTED),
    ("120s", Decimal(2), CONVERTED),
    ("-999", None, "SENTINEL_MINUS_999"),
    ("NULL", None, "MISSING_DURATION"),
    ("-5", None, "DURATION_FORMAT_OR_RANGE_REVIEW"),
])
def test_duration_becomes_minutes_or_a_reason(raw, minutes, status):
    assert read_duration(raw) == (minutes, status)


def test_only_utc_marked_time_is_shifted_to_korean_time():
    raw = pd.Series([
        "2026-08-31T15:00:00Z", "20260901000000", "2026/09/01 00:00:00", "2026.09.01 00:00:00",
        "2026-09-01 00:00:00", "2026-13-01 00:00:00", "어제"])
    moments = to_kst(raw)
    assert (moments[:5] == pd.Timestamp("2026-09-01")).all()
    assert moments[5:].isna().all()


@pytest.mark.parametrize(("declaration", "accepted", "rejected"), [
    ("varchar(3)", ["가나다", ""], ["가나다라"]),
    ("tinyint", ["-128", "127"], ["-129", "128", "1.0", ""]),
    ("int unsigned", ["0", "4294967295"], ["-1", "4294967296"]),
    ("decimal(5,2)", ["999.99", "-1.5"], ["1000", "1.234", "1e2"]),
    ("date", ["2024-02-29"], ["2026-02-29", "2026-2-1"]),
    ("datetime", ["2026-10-31 23:59:59"], ["2026-10-31", "2026-10-31 24:00:00"]),
    ("json", ["{}"], []),
])
def test_column_type_checks_shape_length_and_range(declaration, accepted, rejected):
    result = column_type(declaration).accepts(pd.Series(accepted + rejected))
    assert result.tolist() == [True] * len(accepted) + [False] * len(rejected)
