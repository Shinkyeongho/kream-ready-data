"""README를 브라우저에서 오프라인으로 볼 수 있는 HTML로 바꾼다."""
from kream.reports.html import document
from kream.reports.markdown_parser import parser
from kream.settings import Layout

TITLE = "KREAM 팀 프로젝트 README"


def build(layout: Layout) -> None:
    content = parser().render((layout.root / "README.md").read_text(encoding="utf-8"))
    (layout.root / "README_preview.html").write_text(
        document(TITLE, "readme_preview.css", content), encoding="utf-8")
    print("HTML preview generated")
