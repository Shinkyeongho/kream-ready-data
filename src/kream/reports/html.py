"""HTML 보고서의 공통 조각: 표, 숫자 카드, 페이지 틀."""
import html
from collections.abc import Iterable, Mapping
from itertools import groupby
from typing import Any

from kream.reports.templating import fill, read_template


def escape(value: object) -> str:
    return html.escape("" if value is None else str(value))


def table(headers: Iterable[object], rows: Iterable[Iterable[object]]) -> str:
    head = "".join(f"<th>{escape(header)}</th>" for header in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def record_table(columns: Mapping[str, str], records: Iterable[Mapping[str, Any]]) -> str:
    """columns = {화면에 보일 제목: 레코드의 키}"""
    return table(columns, ([record[key] for key in columns.values()] for record in records))


def cards(items: Iterable[tuple[object, str]]) -> str:
    inner = "".join(f'<div class="card"><b>{value}</b>{label}</div>' for value, label in items)
    return f'<div class="cards">{inner}</div>'


def render(template: str, values: dict[str, object] | None = None) -> str:
    """HTML 조각 틀을 채운다. '| 칸 | 칸 |'으로 적은 줄은 이어진 만큼 표 하나가 된다."""
    parts = []
    for is_table, lines in groupby(read_template(template).splitlines(), lambda line: line.startswith("|")):
        if is_table:
            header, *rows = [line.strip("| ").split(" | ") for line in lines]
            parts.append(table(header, rows))
        else:
            parts.extend(lines)
    return fill("".join(parts), values or {})


def stylesheet(name: str) -> str:
    return "".join(read_template(name).splitlines())


def document(title: str, style: str, content: str) -> str:
    return (
        '<!doctype html><html lang="ko"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width">'
        f"<title>{escape(title)}</title><style>{stylesheet(style)}</style><main>{content}</main></html>")


def report_page(title: str, style: str, body: str) -> str:
    return document(
        title, style, f'<a href="index.html">전체 안내</a><h1>{escape(title)}</h1>{body}')
