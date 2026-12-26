"""그래프의 수치표와 설명은 저장소에 올린 것과 같고, 데이터가 다르면 그리지 않는다."""
import pytest

from kream.charts import book, style
from kream.charts.data import ChartData
from kream.settings import REPOSITORY

PIPELINE = REPOSITORY.root / "visualization/pipeline"


def test_chart_tables_and_guides_are_reproduced(tmp_path):
    book.build(PIPELINE / "data", tmp_path)
    committed = PIPELINE / "outputs"
    names = ["validation.json", "chart_index.json", "gallery.html", "발표_설명.md"]
    names += [f"chart_data/{chart.description.id}.csv" for chart in book.CHARTS]
    for name in names:
        assert (tmp_path / name).read_bytes() == (committed / name).read_bytes(), name
    for chart in book.CHARTS:
        for suffix in ("png", "svg"):
            assert (tmp_path / f"{chart.description.id}.{suffix}").stat().st_size > 10_000
    assert not list(tmp_path.glob("*.tmp.*"))


def _edit(layout, file: str, change) -> None:
    path = layout.root / "visualization/pipeline/data" / file
    path.write_text("".join(change(path.read_text(encoding="utf-8").splitlines(keepends=True))), encoding="utf-8")


def test_truncated_table_is_refused(layout):
    _edit(layout, "kream_full_gold_staffing_scenario_v1.csv", lambda lines: lines[:-1])
    with pytest.raises(ValueError, match="잘린 CSV"):
        ChartData(layout.root / "visualization/pipeline/data")


def test_changed_figures_are_not_drawn_with_the_old_description(layout):
    _edit(layout, "kream_full_gold_prediction_actual_daily_v1.csv",
          lambda lines: [lines[0].replace(",", ",9", 1), *lines[1:]])
    data = ChartData(layout.root / "visualization/pipeline/data")
    with pytest.raises(ValueError, match="평가 기간 실제 검수"):
        book.CHARTS[5].draw(data)


def test_missing_korean_font_is_explained(monkeypatch):
    monkeypatch.setattr(style, "KOREAN_FONTS", ("없는 글꼴",))
    with pytest.raises(RuntimeError, match="한글 글꼴"):
        style.use_korean_font()
