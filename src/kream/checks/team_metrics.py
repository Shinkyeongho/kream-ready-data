"""팀 발표의 기간·분모별 지표를 최종 CSV에서 다시 계산하고 원자료를 저장한다."""
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from kream.checks import published_figures as published
from kream.checks.logs import ExpectationLog
from kream.data.catalog import Catalog
from kream.data.export import Export
from kream.files import Clock, file_sha256, now_kst, write_csv, write_json
from kream.policy import (
    CLAIM_RESULT, GENERAL_PERIOD, OUTSOURCED_DEPARTMENT, REINSPECTION_PERIOD, SHORT_INSPECTION_MINUTES, WON_PER_EOK)
from kream.settings import Layout

DEPARTMENT = "INSPECTOR_DEPT_NM"
PRODUCT = "ITEM_STD_CODE"
SCOPE = {
    "general": "최종 Silver, REV_NO=1, 2022-01-01 이상 2026-09-01 미만, 현재 마스터 소속",
    "reinspection": "최종 Silver, REV_NO>=2, 2026-10-01 이상 2026-11-01 미만, 현재 마스터 소속",
    "latest_mix": "전체 최종 Silver 271787건의 개정 구분",
    "workload_mix": "유효 최초·재검수 작업 이력 291548건",
    "staff": "현재 정상 검수원 마스터 2960명. Y와 N 모두 포함"}


@dataclass(frozen=True)
class Cohorts:
    """같은 최종 상태라도 질문마다 분모가 다르다."""

    everything: pd.DataFrame
    general: pd.DataFrame
    reinspection: pd.DataFrame

    @classmethod
    def read(cls, export: Export) -> "Cohorts":
        frame = export.read("silver_inspection_join_ready")
        frame["REV_NO"] = frame.REV_NO.astype(int)
        frame["duration"] = pd.to_numeric(frame.INSP_DURATION_MIN)
        frame["claim"] = (frame.INSP_RESULT == CLAIM_RESULT).astype(int)
        frame["loss"] = frame.COMPENSATION_LOSS_KRW.map(Decimal)
        return cls(
            everything=frame,
            general=frame[(frame.REV_NO == 1) & _within(frame.INSP_DONE_DT, GENERAL_PERIOD)].copy(),
            reinspection=frame[(frame.REV_NO >= 2) & _within(frame.INSP_DONE_DT, REINSPECTION_PERIOD)].copy())


def _within(moments: pd.Series, period: tuple[str, str]) -> pd.Series:
    start, end = period
    return (moments >= start) & (moments < end)


class ResultTables:
    """재계산한 표를 reports/team_analysis에 같은 형식으로 저장한다."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, table: pd.DataFrame, index: bool = True) -> None:
        write_csv(self.folder / f"{name}.csv", table, index=index)

    def save_with_share(self, counts: pd.DataFrame, counts_name: str, share_name: str) -> None:
        """건수 표와, 한 행의 합을 100으로 본 구성비 표를 함께 저장한다."""
        self.save(counts_name, counts)
        self.save(share_name, counts.div(counts.sum(axis=1), axis=0) * 100)


@dataclass(frozen=True)
class Analysis:
    export: Export
    cohorts: Cohorts
    tables: ResultTables
    log: ExpectationLog


def run(source: Path, layout: Layout, clock: Clock = now_kst) -> dict[str, Any]:
    log = ExpectationLog()
    tables = ResultTables(layout.team_reports)
    with Export(source, Catalog(layout)) as export:
        analysis = Analysis(export, Cohorts.read(export), tables, log)
        for step in STEPS:
            step(analysis)
    report = _report(source, analysis, clock)
    write_json(layout.team_reports / "verification.json", report)
    return report


def _department_risk(analysis: Analysis) -> None:
    """발표 1·4번 그림: 부서별 오판정 건수와 산식 배상액."""
    cohorts, log = analysis.cohorts, analysis.log
    general, reinspection = risk_by_department(cohorts.general), risk_by_department(cohorts.reinspection)
    analysis.tables.save("general_department_risk", general)
    analysis.tables.save("reinspection_department_risk", reinspection)
    log.equal("GENERAL_COHORT_ROWS", len(cohorts.general), published.GENERAL_ROWS)
    log.equal("REINSPECTION_COHORT_ROWS", len(cohorts.reinspection), published.REINSPECTION_ROWS)
    for department, risk in published.GENERAL_RISK.items():
        log.equal("FIG01_CLAIMS_" + department, int(general.loc[department, "claim_rows"]), risk.claims)
        log.equal("FIG01_AMOUNT_" + department, _eok(general, department), risk.amount_eok)
    for department, risk in published.REINSPECTION_RISK.items():
        log.equal("FIG04_ROWS_" + department, int(reinspection.loc[department, "inspection_rows"]), risk.rows)
        log.equal("FIG04_CLAIMS_" + department, int(reinspection.loc[department, "claim_rows"]), risk.claims)
        log.equal("FIG04_AMOUNT_" + department, _eok(reinspection, department), risk.amount_eok)
    for check, department, rate in published.SNEAKERS_REINSPECTION_RATE_PCT:
        log.equal(check, round(float(reinspection.loc[department, "claim_rate_pct"]), 2), rate)


def risk_by_department(frame: pd.DataFrame) -> pd.DataFrame:
    table = frame.groupby(DEPARTMENT).agg(
        inspection_rows=("INSP_ID", "size"), claim_rows=("claim", "sum"), compensation_krw=("loss", "sum"))
    table["claim_rate_pct"] = table.claim_rows / table.inspection_rows * 100
    return table


def _eok(risk: pd.DataFrame, department: str) -> str:
    return f"{risk.loc[department, 'compensation_krw'] / WON_PER_EOK:.2f}"


def _durations(analysis: Analysis) -> None:
    """발표 2번 그림: 10분 미만 비중과 소요시간 분포."""
    general = analysis.cohorts.general
    short = general.assign(short=(general.duration < SHORT_INSPECTION_MINUTES).astype(int))
    table = short.groupby(DEPARTMENT).agg(rows=("INSP_ID", "size"), under10=("short", "sum"))
    table["under10_pct"] = table.under10 / table.rows * 100
    analysis.tables.save("general_duration_under10", table)
    analysis.log.equal("OUTSOURCE_UNDER10_PCT", round(_short_pct(general, True), 2), published.OUTSOURCED_UNDER10_PCT)
    analysis.log.equal("OTHER_UNDER10_PCT", round(_short_pct(general, False), 2), published.OTHERS_UNDER10_PCT)
    analysis.tables.save("general_duration_distribution",
                         general.groupby(DEPARTMENT).duration.describe(percentiles=[.25, .5, .75]))


def _short_pct(general: pd.DataFrame, outsourced: bool) -> float:
    group = general[(general[DEPARTMENT] == OUTSOURCED_DEPARTMENT) == outsourced]
    return float((group.duration < SHORT_INSPECTION_MINUTES).mean() * 100)


def _products(analysis: Analysis) -> None:
    """발표 3번 그림: 상품·부서별 오판정률. 같은 표를 groupby로 한 번 더 계산해 대조한다."""
    general, log = analysis.cohorts.general, analysis.log
    counts = pd.crosstab(general[PRODUCT], general[DEPARTMENT])
    claims = pd.crosstab(general[PRODUCT], general[DEPARTMENT], values=general.claim, aggfunc="sum")
    claims = claims.fillna(0).astype(int)
    analysis.tables.save("product_department_counts", counts)
    analysis.tables.save("product_department_claims", claims)
    analysis.tables.save("product_department_error_rate_pct", claims / counts * 100)
    analysis.tables.save("product_department_share_pct", counts.div(counts.sum(axis=0), axis=1) * 100)
    log.equal("ALL_TEAMS_19_OBSERVED_MODELS",
              bool(((counts > 0).sum() == published.OBSERVED_MODELS_PER_TEAM).all()), True)
    log.equal("PRODUCT_COUNTS_MATCH_GENERAL", int(counts.to_numpy().sum()), len(general))
    again = general.groupby([PRODUCT, DEPARTMENT]).agg(n=("INSP_ID", "size"), claims=("claim", "sum"))
    again = again.unstack(DEPARTMENT)
    log.equal("HEATMAP_COUNTS_SECOND_CALCULATION", bool(again["n"].equals(counts)), True)
    log.equal("HEATMAP_CLAIMS_SECOND_CALCULATION", bool(again["claims"].equals(claims)), True)


def _staff(analysis: Analysis) -> None:
    """발표 6·7번 그림: 등록 인원과 직급 구성."""
    inspectors = analysis.export.read("silver_inspector_master")
    analysis.log.equal("CURRENT_MASTER_ROWS", len(inspectors), published.INSPECTOR_ROWS)
    staff = pd.crosstab(inspectors.DEPT_NM, inspectors.POSITION_NM)
    analysis.tables.save_with_share(staff, "department_position_counts", "department_position_share_pct")
    for department, headcount in published.HEADCOUNT.items():
        analysis.log.equal("FIG06_HEADCOUNT_" + department, int(staff.loc[department].sum()), headcount)


def _revision_mix(analysis: Analysis) -> None:
    """발표 5번 그림: 현재 상태의 개정 구성과, 실제 작업 이력의 구성은 분모가 다르다."""
    everything = analysis.cohorts.everything
    latest = pd.crosstab(everything[DEPARTMENT], everything.REV_NO)
    latest.columns = ["FIRST" if int(revision) == 1 else "REINSPECTION" for revision in latest.columns]
    analysis.tables.save_with_share(latest, "latest_revision_mix_counts", "latest_revision_mix_pct")

    hourly = analysis.export.read("gold_inspection_workload_hourly_v1")
    hourly["inspection_event_rows"] = hourly.inspection_event_rows.astype(int)
    work = hourly.pivot_table(index="department_name", columns="event_type", values="inspection_event_rows",
                              aggfunc="sum", fill_value=0)
    analysis.tables.save_with_share(work, "valid_workload_mix_counts", "valid_workload_mix_pct")
    analysis.log.equal("VALID_WORK_EVENT_ROWS", int(work.to_numpy().sum()), published.WORK_EVENTS)
    analysis.log.equal("FIRST_WORK_ROWS", int(work.FIRST_INSPECTION.sum()), published.FIRST_WORK_EVENTS)
    analysis.log.equal("REINSPECTION_WORK_ROWS", int(work.REINSPECTION.sum()), published.REINSPECTION_WORK_EVENTS)


def _row_accounting(analysis: Analysis) -> None:
    quarantined = analysis.export.read("quarantine_inspection")
    excluded = analysis.export.read("excluded_inspection")
    analysis.log.equal("ROW_ACCOUNTING", len(analysis.cohorts.everything) + len(quarantined) + len(excluded),
                       published.RECEIVED_ROWS)
    reasons = excluded.primary_reason.value_counts()
    analysis.log.equal("EXCLUDED_DUPLICATE", int(reasons["IDENTICAL_DUPLICATE"]), published.EXCLUDED_DUPLICATES)
    analysis.log.equal("EXCLUDED_SUPERSEDED", int(reasons["SUPERSEDED_VALID_REVISION"]), published.EXCLUDED_SUPERSEDED)


def _sql_quality(analysis: Analysis) -> None:
    quality = analysis.export.read("data_quality_check_results_v1")
    analysis.tables.save("sql_quality_snapshot", quality, index=False)
    status = quality.check_status.value_counts().to_dict()
    for check, name, expected in published.SQL_CHECK_STATUS:
        analysis.log.equal(check, int(status.get(name, 0)), expected)


# 이 순서가 verification.json의 검사 순서다.
STEPS: tuple[Callable[[Analysis], None], ...] = (
    _department_risk, _durations, _products, _staff, _revision_mix, _row_accounting, _sql_quality)


def _report(source: Path, analysis: Analysis, clock: Clock) -> dict[str, Any]:
    cohorts, log = analysis.cohorts, analysis.log
    return {
        "executed_at_kst": clock().isoformat(),
        "source_sha256": file_sha256(source),
        "checks": log.rows,
        "failed_checks": log.failed,
        "scope": SCOPE,
        "general_rows": len(cohorts.general),
        "general_claims": int(cohorts.general.claim.sum()),
        "reinspection_rows": len(cohorts.reinspection),
        "reinspection_claims": int(cohorts.reinspection.claim.sum()),
        "outsource_under10_pct": _short_pct(cohorts.general, True),
        "other_under10_pct": _short_pct(cohorts.general, False),
        "staff": published.HEADCOUNT}
