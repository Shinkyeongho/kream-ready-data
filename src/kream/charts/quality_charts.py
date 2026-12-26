"""분류 건수, 상품별 배상금, 개정 집단, 상대팀 기준과의 차이."""
from decimal import Decimal

import pandas as pd
from matplotlib.figure import Figure

from kream.charts import style
from kream.charts.data import RECEIVED_ROWS, ChartData, expect, total
from kream.policy import WON_PER_EOK

TOP_PRODUCTS = 10
LABEL_LENGTH = 28
SUPPLIER_KEYS = ["SILVER", "EXCLUDED", "QUARANTINE"]
COHORTS = (
    ("최초 개정 최종 상태\n연속 관측 기간", "FIRST_REVISION_FINAL", "CONTINUOUS_PERIOD"),
    ("재검수 개정 최종 상태\n10월 집중 처리 기간", "REINSPECTION_FINAL", "REINSPECTION_BATCH_PERIOD"),
)


def disposition(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    points = data.disposition
    figure, axes = style.single(
        "335,000행을 정상·제외·격리로 분류", "검수 원천 기준 · 조인 통합본을 더해 중복 집계하지 않음",
        "내보내기 기준 목록 / 검수 원천 분류",
        "Excluded에는 동일 중복과 정상 이전 개정이 포함됩니다. 분류 비율을 오염률로 해석하지 않습니다.")
    shown = points.iloc[::-1]
    bars = axes.barh(shown["분류"], shown["건수"], color=[style.RED, style.AMBER, style.BLUE], height=.52)
    axes.set_xlim(0, RECEIVED_ROWS)
    axes.set_xlabel("행 수")
    style.number_axis(axes, "x")
    texts = [f"{rows:,}행  ({share:.2f}%)" for rows, share in zip(shown["건수"], shown["비율_pct"])]
    style.label_bar_ends(axes, bars, texts, gap=3500, size=15)
    return figure, points


def product_loss(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    products = data.tables["gold_product_risk_summary_v1"]
    expect("상품 집계 정상 검수", int(products["inspection_rows"].sum()), 271_787)
    expect("상품 집계 가품 오판정", int(products["fake_pass_claim_rows"].sum()), 19_414)
    expect("상품 집계 배상금", total(products["compensation_loss_krw"]), Decimal("154502066956.5000"))
    top = products.sort_values("compensation_loss_krw", ascending=False).head(TOP_PRODUCTS).copy()
    # 합계는 Decimal로 확인하고, 그림에 넣을 때만 억 원 단위 실수로 바꾼다.
    top["배상금_억원"] = top["compensation_loss_krw"].map(lambda won: float(won / WON_PER_EOK))
    figure, axes = style.single(
        "배상금 부담은 고가 상품에 집중", "최종 유효 검수 271,787건 · 배상금 상위 10개 상품",
        "gold_product_risk_summary_v1",
        "배상금은 가품 오판정 거래가의 3배입니다. 총액 순위는 오류 빈도 순위와 다릅니다. 레고는 정상 관측 없음.",
        position=(.34, .20, .56, .62))
    shown = top.iloc[::-1]
    names = [
        name if len(name) <= LABEL_LENGTH else name[:LABEL_LENGTH - 1] + "…"
        for name in shown["standard_item_name"]]
    bars = axes.barh(names, shown["배상금_억원"], color=style.BLUE, height=.64)
    axes.set_xlim(0, max(top["배상금_억원"]) * 1.18)
    axes.set_xlabel("배상금 합계 (억 원)")
    style.number_axis(axes, "x")
    style.label_bar_ends(axes, bars, [f"{value:,.1f}" for value in shown["배상금_억원"]], gap=2, size=12)
    return figure, top


def revision_cohorts(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    summary = data.tables["gold_risk_cross_summary_v1"]
    rows = []
    for label, revision, period in COHORTS:
        cohort = summary[(summary["final_revision_type"] == revision) & (summary["analysis_period"] == period)]
        inspections, claims = int(cohort["inspection_rows"].sum()), int(cohort["fake_pass_claim_rows"].sum())
        rows.append({"집단": label, "건수": inspections, "가품오판정": claims, "비율_pct": claims / inspections * 100})
    points = pd.DataFrame(rows)
    expect("집단별 검수 건수", list(points["건수"]), [243_454, 21_656])
    figure, (counts, rates) = style.pair(
        "전체 비율만 보면 집단 차이가 가려짐", "최종 개정 유형과 분석 기간을 구분한 관측 결과",
        "gold_risk_cross_summary_v1",
        "기간과 대상 선택 과정이 다릅니다. 재검수의 효과나 직원 역량에 대한 인과관계는 확인하지 않았습니다.")
    panels = (
        (counts, "건수", "검수 건수", 300_000, lambda value: f"{value:,.0f}건"),
        (rates, "비율_pct", "가품 오판정 비율 (%)", 100, lambda value: f"{value:.4f}%"),
    )
    for axes, column, label, limit, text in panels:
        bars = axes.bar(points["집단"], points[column], color=[style.TEAL, style.RED], width=.5)
        axes.set_ylabel(label)
        axes.set_ylim(0, limit)
        style.number_axis(axes)
        style.label_bar_tops(axes, bars, points[column], text, size=15)
    return figure, points


def supplier_comparison(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    points = pd.DataFrame({
        "분류": data.disposition["분류"],
        "상대팀_기준": [data.notes["supplier_counts"][key] for key in SUPPLIER_KEYS],
        "현재_결과": data.disposition["건수"]})
    points["차이_현재_기준"] = points["현재_결과"] - points["상대팀_기준"]
    figure, axes = style.single(
        "전체 건수는 같지만 분류별 기준 건수와 차이 존재", "상대팀 Q2 답변의 기준과 현재 명세서·확정 정책 적용 결과 비교",
        "상대팀 Q2 답변 / 내보내기 기준 목록",
        "기준을 맞추기 위해 임의로 정상 처리하지 않았습니다. 상대팀의 행별 분류·정제 SQL이 없어 원인은 확정하지 않았습니다.")
    rows = list(range(len(points)))
    axes.barh([row + .18 for row in rows], points["상대팀_기준"], height=.32, color=style.PALE, label="상대팀 기준")
    axes.barh([row - .18 for row in rows], points["현재_결과"], height=.32, color=style.BLUE, label="현재 결과")
    axes.set_yticks(rows, points["분류"])
    axes.invert_yaxis()
    axes.set_xlim(0, RECEIVED_ROWS)
    axes.set_xlabel("행 수")
    style.number_axis(axes, "x")
    axes.legend(loc="lower right")
    for row, (supplier, current, difference) in enumerate(
            zip(points["상대팀_기준"], points["현재_결과"], points["차이_현재_기준"])):
        axes.text(float(max(supplier, current)) + 4500, row, f"차이 {difference:+,}행", va="center", fontsize=14)
    return figure, points
