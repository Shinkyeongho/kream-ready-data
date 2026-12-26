"""마크다운 해석. markdown-it-py는 README 미리보기와 문서 점검에만 필요하다(requirements-preview.txt)."""
from markdown_it import MarkdownIt


def parser() -> MarkdownIt:
    return MarkdownIt("commonmark", {"html": True}).enable("table")
