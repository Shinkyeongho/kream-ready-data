"""통계 10개의 계산. 각 함수는 화면에 보일 표나 문장을 순서대로 내보낸다."""
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pandas as pd

from kream.policy import CLAIM_RESULT, OUTSOURCED_DEPARTMENT, SHORT_INSPECTION_MINUTES, WON_PER_EOK
from kream.presentation.data import PresentationData

DEPARTMENT = "INSPECTOR_DEPT_NM"
POSITION = "INSPECTOR_POSITION_NM"
ITEM = "ITEM_NM"
DURATION = "INSP_DURATION_MIN"

# 발표 그래프에 놓은 순서.
DEPARTMENT_ORDER = [
    "스니커즈검수1팀", "스니커즈검수2팀", "명품백감정팀", "스트릿의류검수팀",
    OUTSOURCED_DEPARTMENT, "럭셔리워치감정팀", "테크레고검수팀", "클레임재검수팀"]
POSITION_ORDER = ["주니어검수원", "일반검수원", "선임검수원", "책임감정사", "수석감정사", "파트장", "팀장"]


def _claims(results: pd.Series) -> int:
    return (results == CLAIM_RESULT).sum()


def _under_limit_pct(durations: pd.Series) -> float:
    return ((durations < SHORT_INSPECTION_MINUTES).mean() * 100).round(2)


def _risk_by_department(frame: pd.DataFrame, count_name: str, rate_name: str) -> pd.DataFrame:
    """부서별 검수 건수, 오판정 건수, 산식 배상액. 배상액이 큰 부서부터 정렬한다."""
    risk = frame.groupby(DEPARTMENT).agg(**{
        count_name: ("INSP_ID", "count"),
        "오판건수": ("INSP_RESULT", _claims),
        "배상위험_원": ("COMPENSATION_LOSS_KRW", "sum")}).reset_index()
    risk["배상위험_억원"] = (risk["배상위험_원"] / float(WON_PER_EOK)).round(2)
    risk[rate_name] = (risk["오판건수"] / risk[count_name] * 100).round(2)
    return risk.sort_values(by="배상위험_억원", ascending=False)


def _share_pct(frame: pd.DataFrame, index: str, columns: str, normalize: str = "index") -> pd.DataFrame:
    return pd.crosstab(frame[index], frame[columns], normalize=normalize) * 100


def outsourced_risk(data: PresentationData) -> Iterator[object]:
    risk = _risk_by_department(data.first_inspections, "총검수건수", "오판정률(%)").reset_index(drop=True)
    yield risk[[DEPARTMENT, "오판건수", "배상위험_억원", "오판정률(%)", "총검수건수"]]


def outsourced_duration(data: PresentationData) -> Iterator[object]:
    frame = data.first_inspections
    outsourced = frame[DEPARTMENT] == OUTSOURCED_DEPARTMENT
    yield (
        f"10분 미만 검수 비중 -> 외주야간팀: {_under_limit_pct(frame[outsourced][DURATION])}%, "
        f"타 부서: {_under_limit_pct(frame[~outsourced][DURATION])}%")
    yield frame.groupby(DEPARTMENT)[DURATION].agg(
        최소값="min",
        Q1_25=lambda durations: durations.quantile(0.25).round(1),
        중앙값_50="median",
        Q3_75=lambda durations: durations.quantile(0.75).round(1),
        최대값="max",
        비중_10분미만=_under_limit_pct,
    ).reset_index().sort_values(by="중앙값_50", ascending=False).reset_index(drop=True)


def reinspection_risk(data: PresentationData) -> Iterator[object]:
    risk = _risk_by_department(data.second_inspections, "재검수건수", "오판율(%)")
    yield risk[[DEPARTMENT, "재검수건수", "오판건수", "오판율(%)", "배상위험_억원"]]


def reinspection_burden(data: PresentationData) -> Iterator[object]:
    latest = _share_pct(data.latest_states, DEPARTMENT, "REV_NO")
    latest.columns = ["1차_비중(%)", "2차_비중(%)"]
    workload = _share_pct(data.inspections, DEPARTMENT, "REV_NO")
    workload.columns = ["1차_작업량(%)", "2차_작업량(%)"]
    yield pd.concat([latest.round(2), workload.round(2)], axis=1)


def item_specialization(data: PresentationData) -> Iterator[object]:
    frame = data.first_inspections
    yield "=== 8개 부서별 검수 총 건수 ==="
    yield frame[DEPARTMENT].value_counts()
    yield "=== 팀별 상품 검수 구성비(%) 상위 품목 ==="
    yield _share_pct(frame, DEPARTMENT, ITEM).round(2).T


def item_claim_rate(data: PresentationData) -> Iterator[object]:
    frame = data.first_inspections.assign(IS_CLAIM=lambda rows: rows["INSP_RESULT"] == CLAIM_RESULT)
    rate = frame.pivot_table(index=ITEM, columns=DEPARTMENT, values="IS_CLAIM", aggfunc="mean") * 100
    yield rate.round(2)[DEPARTMENT_ORDER]


def headcount(data: PresentationData) -> Iterator[object]:
    staff = pd.crosstab(data.inspectors[DEPARTMENT], data.inspectors[POSITION])[POSITION_ORDER]
    staff["등록인원(명)"] = staff.sum(axis=1)
    yield staff.sort_values(by="등록인원(명)", ascending=False)


def position_share(data: PresentationData) -> Iterator[object]:
    share = _share_pct(data.inspectors, DEPARTMENT, POSITION)[POSITION_ORDER]
    share["총인원"] = data.inspectors.groupby(DEPARTMENT)["INSPECTOR_EMP_NO"].count()
    yield share.sort_values(by="총인원", ascending=False).drop(columns="총인원").round(1)


def item_counts(data: PresentationData) -> Iterator[object]:
    counts = data.first_inspections.pivot_table(
        index=ITEM, columns=DEPARTMENT, values="INSP_ID", aggfunc="count")[DEPARTMENT_ORDER]
    counts["전체합계"] = counts.sum(axis=1)
    yield counts.sort_values(by="전체합계", ascending=False).drop(columns="전체합계")


def item_share(data: PresentationData) -> Iterator[object]:
    frame = data.first_inspections
    share = _share_pct(frame, ITEM, DEPARTMENT, normalize="columns")[DEPARTMENT_ORDER]
    yield share.loc[frame[ITEM].value_counts().index].round(1)


@dataclass(frozen=True)
class Statistic:
    title: str
    compute: Callable[[PresentationData], Iterator[object]]


# 원본 파일 번호: 통계. 새 통계는 함수를 만들고 여기에 한 줄을 더한다.
STATISTICS = {
    "01": Statistic("과제 1. 외주팀 품질 위험: 부서별 배상 위험", outsourced_risk),
    "02": Statistic("과제 1. 외주팀 품질 위험: 검수 소요시간", outsourced_duration),
    "03": Statistic("과제 2. 스니커즈팀 재검수 부담: 부서별 배상 위험", reinspection_risk),
    "04": Statistic("과제 2. 스니커즈팀 재검수 부담: 최신 상태와 작업량", reinspection_burden),
    "05": Statistic("과제 3. 품목 전문화", item_specialization),
    "06": Statistic("부록 1. 상품별 오판정률", item_claim_rate),
    "07": Statistic("부록 2. 팀별 인원과 직급", headcount),
    "08": Statistic("부록 3. 팀별 직급 구성비", position_share),
    "09": Statistic("부록 4. 상품별 검수 대상 건수", item_counts),
    "10": Statistic("부록 5. 상품 구성비", item_share),
}
