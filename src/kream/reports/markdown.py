"""마크다운 문서의 표."""
from collections.abc import Iterable


def _cell(value: object) -> str:
    return str("" if value is None else value).replace("|", " / ").replace("\n", " ")


def table(headers: list[str], rows: Iterable[Iterable[object]]) -> str:
    lines = [headers, ["---"] * len(headers), *([_cell(cell) for cell in row] for row in rows)]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)
