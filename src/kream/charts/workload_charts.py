"""시간대·부서별 작업량, 월별 작업량, 예측과 실제, 예측 오차, 인력 시나리오."""
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd
from matplotlib import ticker
from matplotlib.figure import Figure

from kream.charts import style
from kream.charts.data import ChartData, expect, total

FIRST_INSPECTIONS = 262_833
OBSERVED_DAYS = 1_704
OBSERVED_MONTHS = 56
HOURS = list(range(24))
FORECAST_DAYS = range(7)

METHODS = {"RECENT_28_DAY_MEAN": "최근 28일 평균", "SAME_WEEKDAY_MEAN": "같은 요일 평균"}
METHOD_COLORS = {"RECENT_28_DAY_MEAN": style.BLUE, "SAME_WEEKDAY_MEAN": style.TEAL}
AVAILABLE_MINUTES = {240: style.RED, 360: style.BLUE, 480: style.TEAL}


def _continuous_first(workload: pd.DataFrame) -> pd.DataFrame:
    selected = workload[
        (workload["analysis_period"] == "CONTINUOUS_PERIOD") & (workload["event_type"] == "FIRST_INSPECTION")].copy()
    expect("연속 기간 최초 검수", int(selected["inspection_event_rows"].sum()), FIRST_INSPECTIONS)
    return selected


def _of_method(frame: pd.DataFrame, method: str) -> pd.DataFrame:
    return frame[frame["forecast_method"] == method]


def _date_labels(data: ChartData) -> list[str]:
    dates = sorted(data.tables["gold_workload_forecast_evaluation_v1"]["forecast_date"].unique())
    return [date[5:].replace("-", "/") for date in dates]


def hour_department(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    selected = _continuous_first(data.tables["gold_inspection_workload_hourly_v1"])
    days = selected["done_date_kst"].nunique()
    expect("관측 일수", days, OBSERVED_DAYS)
    matrix = selected.pivot_table(
        index="department_name", columns="done_hour_kst",
        values="inspection_event_rows", aggfunc="sum", fill_value=0)
    matrix = matrix.reindex(columns=HOURS, fill_value=0).astype(float) / days
    matrix = matrix.loc[matrix.sum(axis=1).sort_values(ascending=False).index]
    figure, axes = style.single(
        "시간대·부서별 완료 작업량을 구분", "2022-01-01~2026-08-31 · 정상 최초 검수 262,833건 / 관측 1,704일",
        "gold_inspection_workload_hourly_v1",
        "검수 완료 시각 기준입니다. 현재 마스터 부서를 사용하며 실제 출근·가동률·대기 주문량을 뜻하지 않습니다.",
        position=(.19, .24, .65, .53))
    image = axes.imshow(matrix.to_numpy(), aspect="auto", cmap="Blues", vmin=0)
    axes.set_xticks(HOURS, [str(hour) for hour in HOURS])
    axes.set_xlabel("검수 완료 시간대 (KST)")
    axes.set_yticks(list(range(len(matrix))), matrix.index)
    figure.colorbar(image, ax=axes, fraction=.04, pad=.025, label="일평균 완료 건수")
    return figure, matrix.rename_axis("부서").reset_index()


def monthly_workload(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    selected = _continuous_first(data.tables["gold_inspection_workload_daily_v1"])
    selected["월"] = selected["done_date_kst"].str[:7]
    monthly = selected.groupby("월", as_index=False).agg(최초검수건수=("inspection_event_rows", "sum"))
    expect("관측 월 수", len(monthly), OBSERVED_MONTHS)
    figure, axes = style.single(
        "연속 관측 기간의 월별 최초 검수 작업량", "2022년 1월~2026년 8월 · 월별 실제 관측 합계",
        "gold_inspection_workload_daily_v1",
        "월별 일수 차이를 포함한 합계입니다. 2010 고립 기록, 9월 부분 월과 10월 재검수는 이 그림에서 분리했습니다.")
    counts = monthly["최초검수건수"].astype(float)
    axes.plot(range(len(monthly)), counts, color=style.BLUE, linewidth=2, marker="o", markersize=3)
    ticks = sorted({*range(0, len(monthly), 6), len(monthly) - 1})
    axes.set_xticks(ticks, monthly["월"].iloc[ticks], rotation=30, ha="right")
    axes.set_ylim(0, counts.max() * 1.2)
    axes.set_ylabel("최초 검수 건수")
    style.number_axis(axes)
    return figure, monthly


def forecast_actual(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    evaluation = data.tables["gold_workload_forecast_evaluation_v1"]
    actual = data.tables["gold_prediction_actual_daily_v1"]
    expect("예측 평가 행", len(evaluation), 14)
    expect("평가 기간 실제 검수", int(actual["actual_inspection_rows"].sum()), 2_012)
    expect("평가 기간 실제 소요시간", total(actual["actual_duration_min"]), Decimal(30_443))
    figure, panels = style.pair(
        "다음 7일의 실제값과 예측값 비교", "입력: 2026-08-04~08-31 / 평가: 2026-09-01~09-07 · 최초 검수",
        "gold_workload_forecast_evaluation_v1",
        "기준일 이후 추출된 입력 6행은 제외했습니다. EXTRACTED_AT은 실제 수신 시각과 구분하며 한 주 평가 결과입니다.")
    measures = (("inspection_rows", "검수 건수"), ("duration_min", "소요시간 합계 (분)"))
    for axes, (measure, label) in zip(panels, measures):
        by_method = {method: _of_method(evaluation, method).sort_values("forecast_date") for method in METHODS}
        observed = by_method["RECENT_28_DAY_MEAN"][f"actual_{measure}"].astype(float)
        axes.plot(FORECAST_DAYS, observed, label="실제값", color=style.INK, marker="o", linewidth=2.5)
        for method, rows in by_method.items():
            axes.plot(
                FORECAST_DAYS, rows[f"predicted_{measure}"].astype(float), label=METHODS[method],
                color=METHOD_COLORS[method], linestyle="--", marker="s", markersize=4, linewidth=1.8)
        axes.set_xticks(FORECAST_DAYS, _date_labels(data))
        axes.set_ylabel(label)
        axes.set_ylim(bottom=0)
        style.number_axis(axes)
        axes.legend(fontsize=10, loc="lower left")
    return figure, evaluation


def _check_wape(summary: pd.DataFrame, evaluation: pd.DataFrame) -> None:
    """요약 테이블의 WAPE를 날짜별 오차에서 다시 계산해 확인한다."""
    measures = (
        ("inspection_wape_pct", "inspection_abs_error", "actual_inspection_rows"),
        ("duration_wape_pct", "duration_abs_error_min", "actual_duration_min"))
    for _, row in summary.iterrows():
        rows = _of_method(evaluation, row["forecast_method"])
        for wape, error, observed in measures:
            computed = total(rows[error]) * 100 / total(Decimal(str(value)) for value in rows[observed])
            expect(
                f"{row['forecast_method']} {wape}", row[wape],
                computed.quantize(Decimal(".0001"), rounding=ROUND_HALF_UP))


def forecast_error(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    summary = data.tables["gold_workload_forecast_summary_v1"]
    summary = summary.set_index("forecast_method").loc[list(METHODS)].reset_index()
    _check_wape(summary, data.tables["gold_workload_forecast_evaluation_v1"])
    figure, panels = style.pair(
        "건수와 소요시간에서 우수한 방법이 다름", "WAPE = 절대 오차 합계 / 실제값 합계 × 100 · 낮을수록 오차가 작음",
        "gold_workload_forecast_summary_v1",
        "건수는 같은 요일 평균, 소요시간은 최근 28일 평균의 오차가 작았습니다. 한 주 평가로 일반 성능을 확정하지 않습니다.")
    measures = (("inspection_wape_pct", "검수 건수 WAPE (%)"), ("duration_wape_pct", "소요시간 WAPE (%)"))
    for axes, (column, label) in zip(panels, measures):
        values = summary[column].astype(float)
        bars = axes.bar(list(METHODS.values()), values, color=list(METHOD_COLORS.values()), width=.5)
        axes.set_ylabel(label)
        axes.set_ylim(0, max(values) * 1.3)
        style.number_axis(axes)
        style.label_bar_tops(axes, bars, values, lambda value: f"{value:.4f}%", size=16)
    return figure, summary


def staffing_scenarios(data: ChartData) -> tuple[Figure, pd.DataFrame]:
    staff = data.tables["gold_staffing_scenario_v1"]
    expect("인력 시나리오 행", len(staff), 42)
    expect("한 명당 가용 시간", set(staff["available_minutes_per_person"].astype(int)), set(AVAILABLE_MINUTES))
    figure, panels = style.pair(
        "한 명의 검수 가능 시간에 따라 필요 인원이 달라짐", "최초 검수 예측 소요시간 / 가정한 한 명의 가용 시간 → 올림",
        "gold_staffing_scenario_v1",
        "240·360·480분은 실제 근무시간이 아닌 가정입니다. 재검수·교대·휴가·담당 자격을 반영한 채용 계획이 아닙니다.")
    for axes, (method, name) in zip(panels, METHODS.items()):
        rows = _of_method(staff, method)
        for minutes, color in AVAILABLE_MINUTES.items():
            scenario = rows[rows["available_minutes_per_person"] == minutes].sort_values("forecast_date")
            axes.plot(
                FORECAST_DAYS, scenario["estimated_required_people"].astype(int), marker="o",
                label=f"한 명당 {minutes}분 가정", color=color, linewidth=2)
        axes.set_title(name, fontsize=15)
        axes.set_ylim(0, 23)
        axes.set_xticks(FORECAST_DAYS, _date_labels(data))
        axes.set_ylabel("필요 인원 추정 (명)")
        axes.yaxis.set_major_locator(ticker.MultipleLocator(5))
        style.number_axis(axes)
        axes.legend(fontsize=10, loc="lower left")
    return figure, staff
