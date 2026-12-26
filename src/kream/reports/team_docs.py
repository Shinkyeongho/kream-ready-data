"""docs/의 정제 정책, 모델, 운영 분석 문서. 표는 메타데이터와 재계산한 CSV에서 만든다."""
from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any

import pandas as pd

from kream.data.catalog import Catalog
from kream.files import read_json
from kream.policy import WON_PER_EOK
from kream.reports.markdown import table
from kream.reports.provided_images import PROVIDED_IMAGES
from kream.reports.templating import fill, read_template
from kream.settings import Layout

Tables = dict[str, str]


def processing_rules(layout: Layout) -> Tables:
    rules = read_json(layout.metadata / "processing_rules.json")
    definitions = read_json(layout.metadata / "field_definitions.json")
    return {"rules": table(
        ["컬럼·대상", "의미", "처리 규칙"],
        [(column, definitions.get(column, ""), rule) for column, rule in rules.items()])}


def model(layout: Layout) -> Tables:
    catalog = Catalog(layout)
    # 복합키는 컬럼마다 한 행씩 기록돼 있어 제약조건 하나로 묶어서 센다.
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in catalog.constraints:
        groups[item["table_name"], item["constraint_name"], item["constraint_type"]].append(item)
    counts = Counter(constraint_type for _, _, constraint_type in groups)
    return {
        "constraint_counts": table(["유형", "개수"], [*counts.items(), ["합계", len(groups)]]),
        "tables": table(
            ["테이블", "역할", "목적"],
            [(item["table_name"], item["table_role"], item["table_purpose"]) for item in catalog.tables]),
        "constraints": table(
            ["테이블", "제약 이름", "유형", "컬럼", "참조 또는 검사식"],
            [(*key, *_constraint_text(items)) for key, items in sorted(groups.items())]),
    }


def _constraint_text(items: list[dict[str, Any]]) -> tuple[str, str]:
    ordered = sorted(items, key=lambda item: int(item["column_position"] or 0))
    columns = ", ".join(item["column_name"] or "" for item in ordered)
    references = ", ".join(
        f"{item['referenced_table'] or ''}.{item['referenced_column'] or ''}"
        for item in items if item["referenced_table"])
    return columns, references or items[0]["check_clause"] or ""


def analysis(layout: Layout) -> Tables:
    def risk(file_name: str, headers: list[str]) -> str:
        rows = pd.read_csv(layout.team_reports / file_name).itertuples()
        return table(headers, [(
            row.INSPECTOR_DEPT_NM, f"{row.inspection_rows:,}", f"{row.claim_rows:,}",
            f"{float(row.compensation_krw) / float(WON_PER_EOK):.2f}", f"{row.claim_rate_pct:.4f}") for row in rows])

    short = pd.read_csv(layout.team_reports / "general_duration_under10.csv").itertuples()
    return {
        "general_risk": risk(
            "general_department_risk.csv",
            ["부서", "검수", "가품 오판정 코드", "산식 배상액(억원)", "판정 비율(%)"]),
        "reinspection_risk": risk(
            "reinspection_department_risk.csv",
            ["부서", "재검수", "오판정 확인 코드", "산식 배상액(억원)", "비율(%)"]),
        "short_inspections": table(
            ["부서", "일반 검수", "10분 미만", "비중(%)"],
            [(row.INSPECTOR_DEPT_NM, f"{row.rows:,}", f"{row.under10:,}", f"{row.under10_pct:.4f}")
             for row in short]),
        "gallery": "".join(
            f"### {number:02d}. {image.title}\n\n![{image.title}](../assets/{image.asset})\n\n{image.note}\n\n"
            f"[재계산 원자료](../reports/team_analysis/{image.data})\n\n"
            for number, image in enumerate(PROVIDED_IMAGES, 1)),
    }


# 문서 이름: 표를 만드는 함수. 글은 templates/에 같은 이름으로 있다.
DOCUMENTS: dict[str, Callable[[Layout], Tables]] = {
    "PROCESSING_RULES.md": processing_rules,
    "MODEL.md": model,
    "ANALYSIS.md": analysis,
}


def build(layout: Layout) -> None:
    for name, tables in DOCUMENTS.items():
        text = fill(read_template(name).removesuffix("\n"), tables(layout))
        (layout.docs / name).write_text(text, encoding="utf-8")
    print("처리 규칙·모델·운영 분석 문서 생성 완료")
