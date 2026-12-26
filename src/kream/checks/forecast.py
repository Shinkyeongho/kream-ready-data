"""입력 기간·예측·평가 오차·가용시간 시나리오를 원자료에서 독립 검산한다."""
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

from kream.checks.logs import ExpectationLog
from kream.checks.published_figures import FORECAST_INPUT, ForecastInput
from kream.data.catalog import Catalog
from kream.data.export import Export
from kream.files import write_json
from kream.policy import PREDICTION_CUTOFF_KST
from kream.settings import Layout

RECENT_MEAN = "RECENT_28_DAY_MEAN"
TABLES = {
    "records": "gold_prediction_input_record_v1", "daily": "gold_prediction_input_daily_v1",
    "actual": "gold_prediction_actual_daily_v1", "forecast": "gold_workload_forecast_v1",
    "summary": "gold_workload_forecast_summary_v1", "evaluation": "gold_workload_forecast_evaluation_v1",
    "staffing": "gold_staffing_scenario_v1"}


def run(source: Path, layout: Layout, expected: ForecastInput = FORECAST_INPUT) -> ExpectationLog:
    with Export(source, Catalog(layout)) as export:
        tables = {name: export.read(table) for name, table in TABLES.items()}
    log = ExpectationLog()
    _check_input(tables, expected, log)
    _check_predictions(tables["daily"], tables["forecast"], log)
    _check_errors(tables, log)
    _check_staffing(tables["staffing"], log)
    write_json(layout.evidence / "forecast_verification.json",
               {"checks": log.rows, "failed_checks": log.failed, "count": len(log.rows)})
    return log


def _total(values: pd.Series) -> Decimal:
    return sum(values.map(Decimal))


def _rounded(value: Decimal) -> Decimal:
    return value.quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)


def _check_input(tables: dict[str, pd.DataFrame], expected: ForecastInput, log: ExpectationLog) -> None:
    records, daily, actual = tables["records"], tables["daily"], tables["actual"]
    log.equal("INPUT_RECORDS", len(records), expected.records)
    log.equal("INPUT_MINUTES", _total(records.duration_min), Decimal(expected.minutes))
    log.equal("INPUT_DAYS", len(daily), expected.days)
    log.equal("TRAINING_START", daily.inspection_date.min(), expected.first_day)
    log.equal("TRAINING_END", daily.inspection_date.max(), expected.last_day)
    late = (records.insp_done_dt_kst > PREDICTION_CUTOFF_KST) | (records.extracted_at_kst > PREDICTION_CUTOFF_KST)
    log.equal("CUTOFF", int(late.sum()), 0)
    log.equal("ACTUAL_RECORDS", sum(actual.actual_inspection_rows.map(int)), expected.actual_records)
    log.equal("ACTUAL_MINUTES", _total(actual.actual_duration_min), Decimal(expected.actual_minutes))


def _check_predictions(daily: pd.DataFrame, forecast: pd.DataFrame, log: ExpectationLog) -> None:
    weekday = pd.to_datetime(daily.inspection_date).dt.dayofweek
    for row in forecast.itertuples():
        same_day = weekday == pd.Timestamp(row.forecast_date).dayofweek
        base = daily if row.forecast_method == RECENT_MEAN else daily[same_day]
        name = row.forecast_method + "_" + row.forecast_date
        log.equal(name + "_COUNT", Decimal(row.predicted_inspection_rows),
                  _rounded(_total(base.inspection_rows) / len(base)))
        log.equal(name + "_MINUTES", Decimal(row.predicted_duration_min),
                  _rounded(_total(base.total_duration_min) / len(base)))


def _check_errors(tables: dict[str, pd.DataFrame], log: ExpectationLog) -> None:
    actual = tables["actual"].set_index("inspection_date")
    summary = tables["summary"]
    for method, rows in tables["evaluation"].groupby("forecast_method"):
        for row in rows.itertuples():
            name = method + "_" + row.forecast_date
            log.equal(name + "_ACTUAL_COUNT", int(row.actual_inspection_rows),
                      int(actual.loc[row.forecast_date, "actual_inspection_rows"]))
            log.equal(name + "_ACTUAL_MINUTES", Decimal(row.actual_duration_min),
                      Decimal(actual.loc[row.forecast_date, "actual_duration_min"]))
        stored = summary[summary.forecast_method == method].iloc[0]
        count_error = _absolute_error(rows.predicted_inspection_rows, rows.actual_inspection_rows)
        time_error = _absolute_error(rows.predicted_duration_min, rows.actual_duration_min)
        log.equal(method + "_COUNT_WAPE", Decimal(stored.inspection_wape_pct),
                  _rounded(count_error / _total(rows.actual_inspection_rows) * 100))
        log.equal(method + "_TIME_WAPE", Decimal(stored.duration_wape_pct),
                  _rounded(time_error / _total(rows.actual_duration_min) * 100))
        log.equal(method + "_COUNT_MAE", Decimal(stored.inspection_mae), _rounded(count_error / len(rows)))
        log.equal(method + "_TIME_MAE", Decimal(stored.duration_mae_min), _rounded(time_error / len(rows)))


def _absolute_error(predicted: pd.Series, actual: pd.Series) -> Decimal:
    return sum(abs(Decimal(a) - Decimal(b)) for a, b in zip(predicted, actual))


def _check_staffing(staffing: pd.DataFrame, log: ExpectationLog) -> None:
    for row in staffing.itertuples():
        people = Decimal(row.predicted_duration_min) / Decimal(row.available_minutes_per_person)
        log.equal(row.forecast_method + "_" + row.forecast_date + "_" + row.scenario_name,
                  int(row.estimated_required_people), int(people.to_integral_value(rounding=ROUND_CEILING)))
