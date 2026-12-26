"""ID와 사번의 표기 차이 정규화: 공백 제거, 대문자, 전각 문자, 하이픈과 접두어."""
import re

import pandas as pd

SPACES = "[ \\t\\r\\n\u00a0\u200b\u3000]"
FULL_WIDTH = str.maketrans("０１２３４５６７８９ＡＣＴＫＲＭＩＮＳＰ＿", "0123456789ACTKRMINSP_")

# 근거가 확인된 표기만 되돌린다. 자릿수가 다른 값은 고치지 않는다.
REWRITES: dict[str, tuple[tuple[str, str], ...]] = {
    "INSP": ((r"^INSP-([0-9]{6})$", r"INSP_\1"), (r"^([0-9]{6})$", r"INSP_\1")),
    "KRM": ((r"^KRM-([0-9]{6})$", r"KRM\1"), (r"^([0-9]{6})$", r"KRM\1")),
    "CAT": ((r"^CAT-([0-9]{5})$", r"CAT_\1"),),
}


def normalize(values: pd.Series, family: str) -> pd.Series:
    cleaned = values.str.replace(SPACES, "", regex=True).str.upper().str.translate(FULL_WIDTH)
    for pattern, replacement in REWRITES.get(family, ()):
        cleaned = cleaned.str.replace(re.compile(pattern), replacement, regex=True)
    return cleaned
