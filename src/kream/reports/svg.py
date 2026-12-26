"""상자와 화살표로 된 모델 그림, 가로 막대그래프를 SVG 글자로 만든다."""
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from kream.reports.html import escape

SVG_FONT = "NanumGothic,Malgun Gothic,sans-serif"
INK = "#203249"
BLUE = "#2457a6"


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    width: int
    height: int
    lines: tuple[str, ...]


@dataclass(frozen=True)
class Arrow:
    start: str
    end: str
    label: str
    dashed: bool = False


@dataclass(frozen=True)
class Diagram:
    boxes: Mapping[str, Box]
    arrows: tuple[Arrow, ...]
    height: int

    def to_svg(self) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {self.height}" role="img">'
            '<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto">'
            '<path d="M0,0 L0,6 L9,3 z" fill="#647b96"/></marker></defs>'
            + "".join(self._arrow(arrow) for arrow in self.arrows)
            + "".join(_box(box) for box in self.boxes.values())
            + "</svg>")

    def _arrow(self, arrow: Arrow) -> str:
        start, end = self.boxes[arrow.start], self.boxes[arrow.end]
        if start.y == end.y:  # 나란히 있으면 옆면끼리, 아니면 아래에서 위로 잇는다.
            x1, y1 = start.x + start.width, start.y + start.height / 2
            x2, y2 = end.x, end.y + end.height / 2
        else:
            x1, y1 = start.x + start.width / 2, start.y + start.height
            x2, y2 = end.x + end.width / 2, end.y
        dash = 'stroke-dasharray="7 5"' if arrow.dashed else ""
        return (
            f'<path d="M{x1},{y1} L{x2},{y2}" stroke="#647b96" stroke-width="2" fill="none" '
            f'marker-end="url(#arrow)" {dash}/>'
            f'<text x="{(x1 + x2) / 2 + 8}" y="{(y1 + y2) / 2 - 8}" font-size="14" fill="#38506b">'
            f"{escape(arrow.label)}</text>")


def _box(box: Box) -> str:
    texts = "".join(
        f'<text x="{box.x + 14}" y="{box.y + 27 + index * 23}" font-family="{SVG_FONT}" '
        f'font-size="{16 if index == 0 else 13}" fill="{INK}">{escape(line)}</text>'
        for index, line in enumerate(box.lines))
    return (
        f'<rect x="{box.x}" y="{box.y}" width="{box.width}" height="{box.height}" rx="9" '
        f'fill="#edf3fc" stroke="{BLUE}"/>{texts}')


def bar_chart(label: str, title: str, note: str, bars: Iterable[tuple[str, int]]) -> str:
    bars = list(bars)
    longest = max(value for _, value in bars) or 1
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 400" role="img" aria-label="{label}">'
        '<rect width="1100" height="400" fill="#fff"/>'
        f'<text x="30" y="35" font-size="22" fill="{INK}" font-family="{SVG_FONT}">{title}</text>']
    for index, (name, value) in enumerate(bars):
        y, width = 75 + index * 55, value / longest * 620
        parts.append(
            f'<text x="30" y="{y + 24}" font-size="16" fill="{INK}" font-family="{SVG_FONT}">{escape(name)}</text>'
            f'<rect x="260" y="{y}" width="{width}" height="35" rx="3" fill="{BLUE}"/>'
            f'<text x="{270 + width}" y="{y + 24}" font-size="16" fill="{INK}">{value:,}</text>')
    parts.append(
        f'<text x="30" y="380" font-size="15" fill="#586b80" font-family="{SVG_FONT}">{note}</text></svg>')
    return "".join(parts)
