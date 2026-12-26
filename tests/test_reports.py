"""보고서와 문서를 다시 만들면 저장소에 올린 파일과 한 글자도 다르지 않아야 한다."""
import re
import subprocess
import sys

import pytest

from kream.checks import documents
from kream.files import read_json, write_json
from kream.reports import asis_page, diagrams, html, model_pages, source_audit, svg, team_docs, templating
from kream.settings import REPOSITORY


def test_report_pages_are_reproduced(layout):
    names = [page.file_name for page in model_pages.PAGES]
    names += [*diagrams.DIAGRAM_FILES, asis_page.FILE_NAME, "asis_diagnosis.svg"]
    for name in names:
        (layout.reports / name).unlink()
    model_pages.build(layout)
    for name in names:
        assert (layout.reports / name).read_bytes() == (REPOSITORY.reports / name).read_bytes(), name


def test_asis_report_is_reproduced_without_the_optional_gap_table(layout):
    asis_page.build(layout)
    complete = (layout.reports / asis_page.FILE_NAME).read_text(encoding="utf-8")
    (layout.bronze_reports / "asis_to_be_column_gap.csv").unlink()
    asis_page.build(layout)
    shorter = (layout.reports / asis_page.FILE_NAME).read_text(encoding="utf-8")
    assert "TO-BE 표준 차이 진단" in complete and "TO-BE 표준 차이 진단" not in shorter


def test_team_documents_are_reproduced(layout):
    for name in team_docs.DOCUMENTS:
        (layout.docs / name).unlink()
    team_docs.build(layout)
    for name in team_docs.DOCUMENTS:
        assert (layout.docs / name).read_bytes() == (REPOSITORY.docs / name).read_bytes(), name


def test_changed_evidence_stops_the_source_audit(layout):
    path = layout.reports / "pandas_verification_summary.json"
    changed = path.read_text(encoding="utf-8").replace('"failed_checks": 0', '"failed_checks": 1')
    path.write_text(changed, encoding="utf-8")
    with pytest.raises(ValueError, match="Pandas 검사 실패: 1"):
        source_audit._recheck(layout)


def test_values_from_data_cannot_become_markup():
    assert html.table(["<b>"], [["a & b", None]]) == (
        '<div class="scroll"><table><thead><tr><th>&lt;b&gt;</th></tr></thead>'
        "<tbody><tr><td>a &amp; b</td><td></td></tr></tbody></table></div>")


def test_template_refuses_a_missing_value():
    with pytest.raises(KeyError):
        templating.fill("총 $rows건", {})


def test_arrow_joins_sides_when_boxes_are_level():
    boxes = {"a": svg.Box(0, 0, 100, 40, ("가",)), "b": svg.Box(200, 0, 100, 40, ("나",)),
             "c": svg.Box(0, 200, 100, 40, ("다",))}
    drawing = svg.Diagram(boxes, (svg.Arrow("a", "b", "옆"), svg.Arrow("a", "c", "아래", dashed=True)), 300).to_svg()
    assert 'd="M100,20.0 L200,20.0"' in drawing
    assert 'd="M50.0,40 L50.0,200"' in drawing and drawing.count("stroke-dasharray") == 1


def test_repository_documents_have_no_broken_links():
    assert documents.check(REPOSITORY.root)["issues"] == []


def test_document_check_reports_each_problem(layout):
    (layout.docs / "bad.md").write_text(
        "[없는 파일](no/such.md) [없는 자리](#nowhere) [바깥](https://example.com)", encoding="utf-8")
    with (layout.root / "README.md").open("a", encoding="utf-8") as readme:
        readme.write("\nSpark\n")
    report = documents.run(layout)
    assert {"file": "docs/bad.md", "missing": "no/such.md"} in report["issues"]
    assert {"file": "docs/bad.md", "missing_anchor": "nowhere"} in report["issues"]
    assert {"scope_violation": "Spark"} in report["issues"]
    assert not report["passed"]


def test_reports_do_not_need_the_preview_library():
    """markdown-it-py는 requirements.txt에 없으므로 보고서와 팀 문서는 그것 없이도 만들어져야 한다."""
    script = "import sys; sys.modules['markdown_it'] = None; import kream.reports.model_pages, kream.reports.team_docs"
    subprocess.run([sys.executable, "-c", script], check=True, cwd=REPOSITORY.root / "src")


def test_asis_report_shows_zero_for_a_clean_source(layout):
    """진단 기록에는 한 건 이상 나온 오염만 적힌다. 적히지 않은 오염은 0건이다."""
    path = layout.bronze_reports / "asis_audit_summary.json"
    clean = {"metrics": [], "conflict_rows": 0, "time_order_error_rows": 0, "nonstandard_active_rows": 0}
    write_json(path, read_json(path) | clean)
    asis_page.build(layout)
    chart = (layout.reports / "asis_diagnosis.svg").read_text(encoding="utf-8")
    assert re.findall(r">([\d,]+)</text>", chart) == ["0"] * 5
    assert re.search(r"금액 결측 표현\D+0\D", (layout.reports / asis_page.FILE_NAME).read_text(encoding="utf-8"))
