r"""헤더가 없는 MySQL OUTFILE CSV를 해석한다.

SQL NULL은 \N, 빈 문자열은 "", 글자 NULL은 "NULL"로 저장되므로 세 값을 구분한다.
"""
import re
from collections.abc import Iterable, Iterator

FIELD = re.compile(r'"(?:\\.|[^"\\])*"|[^,\r\n]*')
ESCAPED = re.compile(r"\\(.)")
ESCAPES = {"0": "\0", "b": "\b", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a"}
SQL_NULL = r"\N"


def parse_line(line: str) -> list[str | None]:
    line = line.rstrip("\r\n")
    values: list[str | None] = []
    position = 0
    while True:
        match = FIELD.match(line, position)
        if match is None:
            raise ValueError("CSV 필드를 해석할 수 없습니다.")
        values.append(_value(match.group()))
        end = match.end()
        if end == len(line):
            return values
        if line[end] != ",":
            raise ValueError("CSV 구분자가 올바르지 않습니다.")
        position = end + 1


def parse_lines(lines: Iterable[str]) -> Iterator[list[str | None]]:
    return (parse_line(line) for line in lines)


def _value(raw: str) -> str | None:
    if raw == SQL_NULL:
        return None
    text = raw[1:-1] if raw.startswith('"') else raw
    return ESCAPED.sub(lambda found: ESCAPES.get(found[1], found[1]), text) if "\\" in text else text
