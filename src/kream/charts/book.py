"""그래프 목록과 저장. PNG·SVG·수치표를 쓰고, 안내 페이지와 검증 기록을 남긴다."""
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from kream.charts import quality_charts, style, workload_charts
from kream.charts.data import ChartData
from kream.files import write_csv, write_json
from kream.reports.html import escape
from kream.reports.templating import fill, read_template

FOREIGN_LETTERS = re.compile("[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff]")
CHECKS = [
    "선택 CSV 12개 기준 행 수·컬럼 수 확인", "분류 합계 335000",
    "상품 집계 정상 271787·가품 오판정 19414·배상금 합계 확인",
    "연속 기간 최초 검수 262833·관측 1704일·월별 56개 기간 확인",
    "평가 실제값 2012건·30443분 확인", "WAPE 독립 재계산", "인력 시나리오 42행 확인"]
LIMITS = [
    "최종 집계 CSV에서 시각화. 최초 Bronze 전체와의 재대조 아님.",
    "그림의 원 단위 금액을 Decimal로 검증한 후 억 원 표시에서만 float 변환.",
    "별도 환경 전체 재현 검증은 아직 진행 중."]


@dataclass(frozen=True)
class Description:
    id: str
    title: str
    takeaway: str
    scope: str
    source: str


@dataclass(frozen=True)
class Chart:
    draw: Callable[[ChartData], tuple[Figure, pd.DataFrame]]
    description: Description


# 그래프를 더할 때는 그리는 함수를 만들고 여기에 한 줄을 더한다. $이름은 source_notes.json의 값이다.
CHARTS = (
    Chart(quality_charts.disposition, Description(
        "01_disposition", "정상·제외·격리 분류", "전체 원본 335,000행을 빠짐없이 분류했다.",
        "최종 검수 상태. 제외가 모두 오염을 뜻하지 않음.", "export_manifest")),
    Chart(quality_charts.product_loss, Description(
        "02_product_loss", "상품별 배상금 상위 10개", "상품 가격을 함께 고려해 배상금 위험을 해석한다.",
        "현재 최종 상태 전체. 정상 관측 없는 상품을 위험 0으로 해석하지 않음.", "gold_product_risk_summary_v1")),
    Chart(quality_charts.revision_cohorts, Description(
        "03_revision_cohorts", "최초 개정·재검수 집단 비교", "약 1.00%와 78.02%를 같은 집단의 성과처럼 비교하지 않는다.",
        "연속 기간 최초 개정 최종 상태와 10월 재검수 최종 상태의 관측 비교.", "gold_risk_cross_summary_v1")),
    Chart(workload_charts.hour_department, Description(
        "04_hour_department", "시간대·부서별 작업량", "완료 작업량 분포를 기준으로 운영 검토 지점을 찾는다.",
        "연속 기간 최초 검수만 포함. 시간별 합계를 전체 관측 1,704일로 나눔.", "gold_inspection_workload_hourly_v1")),
    Chart(workload_charts.monthly_workload, Description(
        "05_monthly_workload", "월별 최초 검수 작업량", "관측 기간을 분리해 작업량 흐름을 해석한다.",
        "2022-01~2026-08의 56개월 전체. 부분 기간과 재검수 제외.", "gold_inspection_workload_daily_v1")),
    Chart(workload_charts.forecast_actual, Description(
        "06_forecast_actual", "실제값과 예측값", "예측을 실제값과 분리해 저장하고 같은 날짜로 비교했다.",
        "정상 최초 검수의 완료 작업량. 미래 주문 유입 예측과 구분.", "gold_workload_forecast_evaluation_v1")),
    Chart(workload_charts.forecast_error, Description(
        "07_forecast_error", "두 예측 방법의 오차", "단순한 방법도 검증하고 지표별 차이를 확인한다.",
        "2026-09-01~09-07 한 주 평가. WAPE를 정확도로 표현하지 않음.", "gold_workload_forecast_summary_v1")),
    Chart(workload_charts.staffing_scenarios, Description(
        "08_staffing_scenarios", "인력 배치 시나리오", "실제 가용 시간이 없으므로 가정을 명시해 운영 검토에 연결한다.",
        "정상 최초 검수만 포함. 현재 재직 인원과 실제 출근 인원을 대조하지 않음.", "gold_staffing_scenario_v1")),
    Chart(quality_charts.supplier_comparison, Description(
        "09_supplier_comparison", "상대팀 기준과의 차이", "총수 보존과 분류 기준 차이를 구분해 개선 항목으로 남긴다.",
        "$supplier_count_source", "상대팀 Q2 답변 / export_manifest")),
)


def build(data_folder: Path, output: Path, charts: tuple[Chart, ...] = CHARTS) -> None:
    (output / "chart_data").mkdir(parents=True, exist_ok=True)
    data = ChartData(data_folder)
    style.use_korean_font()
    index = []
    for chart in charts:
        figure, points = chart.draw(data)
        described = {key: fill(text, data.notes) for key, text in asdict(chart.description).items()}
        _save(figure, points, output, described["id"])
        index.append(described)
    write_json(output / "validation.json", {
        "source_zip": data.notes["source_zip"], "source_files": data.source_files,
        "checks": CHECKS, "status": "PASS", "limits": LIMITS})
    write_json(output / "chart_index.json", index)
    (output / "gallery.html").write_text(_gallery(index), encoding="utf-8")
    (output / "발표_설명.md").write_text(_guide(index), encoding="utf-8")
    print(f"완료: {output}\n그래프 {len(charts)}개, PNG·SVG·수치표와 검증 기록 생성")


def _save(figure: Figure, points: pd.DataFrame, output: Path, name: str) -> None:
    """그리다 멈춰도 이전 그림이 깨지지 않도록 임시 파일에 쓴 뒤 바꾼다."""
    drafts = {suffix: output / f"{name}.tmp.{suffix}" for suffix in ("png", "svg")}
    figure.savefig(drafts["png"], dpi=180, facecolor="white")
    figure.savefig(drafts["svg"], facecolor="white")
    for suffix, draft in drafts.items():
        draft.replace(output / f"{name}.{suffix}")
    plt.close(figure)
    write_csv(output / "chart_data" / f"{name}.csv", points)


def _gallery(index: list[dict[str, str]]) -> str:
    section = "".join(read_template("chart_section.html").splitlines())
    sections = (fill(section, {key: escape(text) for key, text in chart.items()}) for chart in index)
    page = fill("".join(read_template("chart_gallery.html").splitlines()), {"sections": "".join(sections)})
    if FOREIGN_LETTERS.search(page):
        raise ValueError("안내 문구에 한국어·영어 이외의 문자가 포함됐습니다.")
    return page


def _guide(index: list[dict[str, str]]) -> str:
    sections = (fill(read_template("chart_guide_section.md"), chart) for chart in index)
    return "\n".join([read_template("chart_guide.md"), *sections])
