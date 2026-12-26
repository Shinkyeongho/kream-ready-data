"""발표 자료에 적은 수치. 재계산한 값이 이 값과 같아야 한다."""
from dataclasses import dataclass


@dataclass(frozen=True)
class GeneralRisk:
    claims: int
    amount_eok: str


@dataclass(frozen=True)
class ReinspectionRisk:
    rows: int
    claims: int
    amount_eok: str


GENERAL_ROWS = 243454
REINSPECTION_ROWS = 21656

GENERAL_RISK = {
    "외주야간검수팀": GeneralRisk(633, "59.20"),
    "스니커즈검수1팀": GeneralRisk(445, "36.11"),
    "명품백감정팀": GeneralRisk(327, "27.40"),
    "스니커즈검수2팀": GeneralRisk(313, "22.99"),
    "클레임재검수팀": GeneralRisk(212, "17.10"),
    "스트릿의류검수팀": GeneralRisk(217, "17.02"),
    "럭셔리워치감정팀": GeneralRisk(167, "12.51"),
    "테크레고검수팀": GeneralRisk(132, "10.55"),
}
REINSPECTION_RISK = {
    "스니커즈검수1팀": ReinspectionRisk(4804, 3753, "298.88"),
    "스니커즈검수2팀": ReinspectionRisk(3733, 2903, "223.50"),
    "명품백감정팀": ReinspectionRisk(3012, 2353, "188.31"),
    "외주야간검수팀": ReinspectionRisk(2448, 1928, "152.69"),
    "스트릿의류검수팀": ReinspectionRisk(2655, 2063, "146.93"),
    "럭셔리워치감정팀": ReinspectionRisk(1766, 1378, "126.06"),
    "테크레고검수팀": ReinspectionRisk(1637, 1263, "98.26"),
    "클레임재검수팀": ReinspectionRisk(1601, 1255, "99.95"),
}
SNEAKERS_REINSPECTION_RATE_PCT = (
    ("SNK1_REINSPECTION_RATE", "스니커즈검수1팀", 78.12), ("SNK2_REINSPECTION_RATE", "스니커즈검수2팀", 77.77))

OUTSOURCED_UNDER10_PCT = 93.65
OTHERS_UNDER10_PCT = 28.78
OBSERVED_MODELS_PER_TEAM = 19

HEADCOUNT = {
    "스니커즈검수1팀": 641, "스니커즈검수2팀": 491, "명품백감정팀": 411, "스트릿의류검수팀": 387,
    "외주야간검수팀": 387, "럭셔리워치감정팀": 232, "테크레고검수팀": 221, "클레임재검수팀": 190,
}
INSPECTOR_ROWS = 2960

WORK_EVENTS = 291548
FIRST_WORK_EVENTS = 269892
REINSPECTION_WORK_EVENTS = 21656

RECEIVED_ROWS = 335000
EXCLUDED_DUPLICATES = 9598
EXCLUDED_SUPERSEDED = 19761
SQL_CHECK_STATUS = (("SQL_QUALITY_PASS", "PASS", 14), ("SQL_NOT_CHECKED", "NOT_CHECKED", 1),
                    ("SQL_RECORDED_DIFFERENCE", "RECORDED_DIFFERENCE", 1))


@dataclass(frozen=True)
class ForecastInput:
    records: int = 8173
    minutes: str = "126839"
    days: int = 28
    first_day: str = "2026-08-04"
    last_day: str = "2026-08-31"
    actual_records: int = 2012
    actual_minutes: str = "30443"


FORECAST_INPUT = ForecastInput()
