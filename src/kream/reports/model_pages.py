"""표준 사전, TO-BE 모델, Pandas 검증 보고서. 메타데이터와 검증 기록에서 표를 만든다."""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from kream.data.catalog import Catalog
from kream.files import read_json, read_records
from kream.reports import asis_page, diagrams
from kream.reports.html import cards, escape, record_table, render, report_page, table
from kream.settings import Layout

DICTIONARIES = {
    "standard_words.csv": "표준 단어",
    "standard_terms.csv": "표준 용어",
    "standard_domains.csv": "타입 도메인",
    "business_domains.csv": "업무 허용값과 형식",
    "standard_codes.csv": "공식 코드",
    "column_standard_mapping.csv": "전체 컬럼 대응표",
}
DICTIONARY_CARDS = {
    "standard_words.csv": "표준 단어",
    "standard_terms.csv": "표준 용어",
    "standard_domains.csv": "타입 도메인",
    "standard_codes.csv": "공식 코드 행",
    "column_standard_mapping.csv": "컬럼 매핑",
}


def standard_dictionary(layout: Layout) -> str:
    dictionaries = {name: read_records(layout.dictionaries / name) for name in DICTIONARIES}
    return render("standard_dictionary.html", {
        "cards": cards((len(dictionaries[name]), label) for name, label in DICTIONARY_CARDS.items()),
        "rules": table(
            ["컬럼·대상", "확정 처리"], read_json(layout.metadata / "processing_rules.json").items()),
        "dictionaries": "".join(
            _dictionary_section(name, title, dictionaries[name]) for name, title in DICTIONARIES.items()),
    })


def _dictionary_section(file_name: str, title: str, rows: list[dict[str, str]]) -> str:
    return (
        f'<h2>{title}</h2><p><a href="../dictionaries/{file_name}">{file_name}</a></p>'
        f"<details><summary>전체 {len(rows)}개 보기</summary>"
        f"{table(rows[0], (row.values() for row in rows))}</details>")


def to_be_model(layout: Layout) -> str:
    catalog = Catalog(layout)
    definitions = read_json(layout.metadata / "field_definitions.json")
    foreign_keys = [item for item in catalog.constraints if item["constraint_type"] == "FOREIGN KEY"]
    return render("to_be_model.html", {
        "conceptual_diagram": diagrams.CONCEPTUAL.to_svg(),
        "logical_diagram": diagrams.LOGICAL.to_svg(),
        "core_diagram": diagrams.CORE.to_svg(),
        "forecast_diagram": diagrams.FORECAST.to_svg(),
        "foreign_keys": record_table({
            "참조 테이블": "table_name", "컬럼": "column_name",
            "대상": "referenced_table", "대상 컬럼": "referenced_column"}, foreign_keys),
        "tables": "".join(_table_section(catalog, item, definitions) for item in catalog.tables),
    })


def _table_section(catalog: Catalog, item: dict[str, Any], definitions: dict[str, str]) -> str:
    name = item["table_name"]
    columns = [{**column, "definition": definitions[column["column_name"]]} for column in catalog.columns_of(name)]
    constraints = [{**rule, "target": _constraint_target(rule)} for rule in catalog.constraints_of(name)]
    return (
        f"<details><summary>{escape(name)} · {len(columns)}개 컬럼</summary><p>{escape(item['table_purpose'])}</p>"
        + record_table({
            "컬럼": "column_name", "타입": "column_type", "NULL 허용": "is_nullable",
            "키": "column_key", "설명": "definition"}, columns)
        + record_table({
            "제약명": "constraint_name", "종류": "constraint_type",
            "컬럼": "column_name", "참조·조건": "target"}, constraints)
        + "</details>")


def _constraint_target(rule: dict[str, Any]) -> str | None:
    if rule["constraint_type"] == "FOREIGN KEY":
        return f"{rule['referenced_table']}.{rule['referenced_column']}"
    return rule["check_clause"]


def validation_report(layout: Layout) -> str:
    summary = read_json(layout.reports / "pandas_verification_summary.json")
    return render("validation_report.html", {
        "pandas_version": escape(summary["pandas_version"]),
        "executed_at": escape(summary["executed_at_kst"]),
        "cards": cards([
            (summary["tables"], "검사 테이블"), (summary["columns"], "검사 컬럼"),
            (summary["checks"], "실행 항목"), (summary["failed_checks"], "실패 항목")]),
        "checked_rows": f"{summary['checked_rule_row_evaluations']:,}",
        "failed_rows": f"{summary['failed_rule_row_evaluations']:,}",
        "compliance": f"{summary['standard_compliance_pct']:.2f}",
        "table_rows": table(["테이블", "물리 행 수"], summary["per_table_rows"].items()),
        "quality_snapshot": record_table({
            "검사": "check_id", "상태": "check_status", "검사 행": "checked_rows",
            "실패 행": "failed_rows", "설명": "check_description"}, summary["quality_snapshot"]),
        "source_sha256": escape(summary["source_sha256"]),
    })


def index(layout: Layout) -> str:
    return render("index.html")


@dataclass(frozen=True)
class Page:
    file_name: str
    title: str
    body: Callable[[Layout], str]


# 보고서를 더할 때는 본문을 만드는 함수를 쓰고 여기에 한 줄을 더한다.
PAGES = (
    Page("standard_dictionary.html", "AI 데이터 표준 사전", standard_dictionary),
    Page("to_be_model.html", "AI Ready TO-BE 모델링 명세", to_be_model),
    Page("validation_report.html", "Pandas 표준 준수·적합성 검증 보고서", validation_report),
    Page("index.html", "KREAM 필수 산출물 보완 자료", index),
)


def build(layout: Layout, pages: tuple[Page, ...] = PAGES) -> None:
    for name, diagram in diagrams.DIAGRAM_FILES.items():
        (layout.reports / name).write_text(diagram.to_svg(), encoding="utf-8")
    for page in pages:
        (layout.reports / page.file_name).write_text(
            report_page(page.title, "documents.css", page.body(layout)), encoding="utf-8")
    print("표준 사전·모델링·검증 보고서 생성 완료")
    if (layout.bronze_reports / "asis_audit_summary.json").exists():
        asis_page.build(layout)
