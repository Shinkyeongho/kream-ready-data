"""마크다운 문서의 상대 링크·이미지와 README의 설명 범위를 확인한다."""
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from kream.files import write_json
from kream.reports.markdown_parser import parser
from kream.settings import Layout

EXTERNAL = ("http:", "https:", "mailto:", "data:")
IMAGE_TAG = re.compile(r"<img[^>]+src=[\"']([^\"']+)")
ANCHOR = re.compile(r"<a\s+id=[\"']([^\"']+)")
CHINESE = re.compile("[\u3400-\u4dbf\u4e00-\u9fff]")

# 문서 틀(templates)의 링크는 완성된 문서가 놓일 docs/ 기준이라 여기서 확인하지 않는다.
SKIPPED_FOLDERS = {"__pycache__", "templates", ".venv"}

# 이 저장소는 팀이 함께 만든 범위만 설명한다. 개인 심화 내용에 나오는 낱말은 README에 쓰지 않는다.
OUT_OF_SCOPE_WORDS = ("Delta", "Spark", "risk_priority", "LOSS_PER_MINUTE", "70.30", "sandbox:")


def _targets(text: str) -> Iterator[str]:
    """마크다운 링크와 그림, HTML img 태그가 가리키는 저장소 안의 위치."""
    attributes = {"link_open": "href", "image": "src"}
    found = [
        child.attrGet(attributes[child.type])
        for token in parser().parse(text) for child in token.children or []
        if child.type in attributes]
    for target in found + IMAGE_TAG.findall(text):
        if target and not target.startswith(EXTERNAL):
            yield target


def _link_issues(path: Path, target: str, text: str, name: str) -> Iterator[dict[str, Any]]:
    link, _, fragment = target.partition("#")
    resolved = (path.parent / unquote(link)).resolve() if link else path.resolve()
    if not resolved.exists():
        yield {"file": name, "missing": target}
    if fragment and resolved == path.resolve() and fragment not in ANCHOR.findall(text):
        yield {"file": name, "missing_anchor": fragment}
    if CHINESE.search(text):
        yield {"file": name, "unsupported_characters": True}


def check(root: Path) -> dict[str, Any]:
    links, issues = 0, []
    for path in root.rglob("*.md"):
        if SKIPPED_FOLDERS & set(path.relative_to(root).parts):
            continue
        text = path.read_text(encoding="utf-8")
        for target in _targets(text):
            links += 1
            issues.extend(_link_issues(path, target, text, str(path.relative_to(root))))
    readme = (root / "README.md").read_text(encoding="utf-8")
    issues.extend({"scope_violation": word} for word in OUT_OF_SCOPE_WORDS if word in readme)
    return {"checked_markdown_links": links, "issues": issues, "passed": not issues}


def run(layout: Layout) -> dict[str, Any]:
    report = check(layout.root)
    write_json(layout.evidence / "document_checks.json", report)
    return report
