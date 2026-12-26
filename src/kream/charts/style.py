"""그래프의 공통 모양: 색, 한글 글꼴, 제목과 설명 자리, 축과 막대의 숫자."""
from collections.abc import Callable, Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (화면 없이 그리도록 먼저 설정해야 한다)
from matplotlib import font_manager, ticker  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.container import BarContainer  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

BLUE = "#2457A6"
TEAL = "#148782"
AMBER = "#D79324"
RED = "#C95559"
PALE = "#BCCDDD"
INK = "#1B3048"
MUTED = "#586B80"
GRID = "#E4EAF1"

KOREAN_FONTS = ("NanumGothic", "Nanum Gothic", "Malgun Gothic", "AppleGothic", "Noto Sans CJK KR", "Noto Sans KR")


def use_korean_font() -> None:
    """글꼴 파일은 저장소에 넣지 않으므로 시스템에 설치된 한글 글꼴을 찾는다."""
    installed = {font.name for font in font_manager.fontManager.ttflist}
    family = next((name for name in KOREAN_FONTS if name in installed), None)
    if family is None:
        raise RuntimeError("한글 글꼴을 찾지 못했습니다. Nanum Gothic 등 한글 글꼴을 시스템에 설치한 뒤 다시 실행하세요.")
    plt.rcParams.update({
        "font.family": family, "font.size": 13, "axes.unicode_minus": False,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.labelcolor": MUTED, "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
        "axes.edgecolor": "#BDCAD7", "svg.fonttype": "path",
        "figure.facecolor": "white", "axes.facecolor": "white"})


def _figure(title: str, subtitle: str, source: str, note: str) -> Figure:
    figure = plt.figure(figsize=(16, 9))
    figure.text(.06, .945, title, fontsize=25, weight="bold", va="top")
    figure.text(.06, .888, subtitle, fontsize=13, color=MUTED, va="top")
    figure.text(.06, .085, note, fontsize=11, color=MUTED, va="top")
    figure.text(.06, .035, "자료: " + source, fontsize=9, color=MUTED, va="bottom")
    return figure


def single(title: str, subtitle: str, source: str, note: str,
           position: tuple[float, float, float, float] = (.12, .21, .79, .60)) -> tuple[Figure, Axes]:
    figure = _figure(title, subtitle, source, note)
    return figure, figure.add_axes(position)


def pair(title: str, subtitle: str, source: str, note: str) -> tuple[Figure, list[Axes]]:
    figure = _figure(title, subtitle, source, note)
    return figure, [figure.add_axes((.09 + index * .47, .23, .39, .54)) for index in range(2)]


def number_axis(axes: Axes, axis: str = "y") -> None:
    getattr(axes, axis + "axis").set_major_formatter(ticker.StrMethodFormatter("{x:,.0f}"))
    axes.grid(axis=axis, color=GRID, zorder=0)
    axes.set_axisbelow(True)


def label_bar_ends(axes: Axes, bars: BarContainer, texts: Iterable[str], gap: float, size: int) -> None:
    for bar, text in zip(bars, texts):
        axes.text(bar.get_width() + gap, bar.get_y() + bar.get_height() / 2, text, va="center", fontsize=size)


def label_bar_tops(axes: Axes, bars: BarContainer, values: Iterable[float],
                   text: Callable[[float], str], size: int) -> None:
    for bar, value in zip(bars, values):
        axes.annotate(
            text(value), (bar.get_x() + bar.get_width() / 2, bar.get_height()), xytext=(0, 8),
            textcoords="offset points", ha="center", fontsize=size)
