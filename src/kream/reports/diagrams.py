"""TO-BE 모델 그림 네 장의 상자와 화살표."""
from kream.reports.svg import Arrow, Box, Diagram


CONCEPTUAL = Diagram(
    boxes={
        "receipt": Box(350, 15, 330, 90, (
            "원본 수신과 보존",
            "물리 행 ID와 원본 파일 추적",
            "검수 원천·조인 통합본은 별도 보존")),
        "rules": Box(350, 165, 330, 90, (
            "표준 사전과 품질 규칙",
            "마스터 참조·단위·시각·충돌 검사",
            "사전·합의 정책에 근거해 분류")),
        "valid": Box(40, 330, 290, 90, (
            "정상 최종 상태",
            "각 검수 ID의 최고 유효 개정",
            "위험 분석의 기준")),
        "q": Box(410, 330, 290, 90, (
            "격리와 감사",
            "오류 행과 근거를 함께 보존",
            "동일 개정 충돌은 양쪽 격리")),
        "ex": Box(780, 330, 290, 90, (
            "제외 이력",
            "동일 내용 중복과 과거 유효 개정",
            "과거 유효 개정은 작업량에 활용")),
        "gold": Box(40, 510, 660, 90, (
            "분석과 예측",
            "최종 상태의 위험 분석 / 유효 작업 이력의 작업량 분석",
            "예측 시각 경계 및 평가 구간을 분리")),
    },
    arrows=(
        Arrow("receipt", "rules", "진단"),
        Arrow("rules", "valid", "통과"),
        Arrow("rules", "q", "규칙 위반"),
        Arrow("rules", "ex", "중복·이전 개정"),
        Arrow("valid", "gold", "최종 상태"),
        Arrow("ex", "gold", "유효 작업 이력", dashed=True),
    ),
    height=630)

LOGICAL = Diagram(
    boxes={
        "emp": Box(20, 20, 290, 90, (
            "검수원",
            "식별자: 사번",
            "직원 1 : 검수 N")),
        "category": Box(760, 20, 340, 90, (
            "카테고리",
            "식별자: 카테고리 코드",
            "카테고리 1 : 검수 N")),
        "inspection": Box(330, 220, 420, 105, (
            "검수 최종 상태",
            "식별자: 검수 ID",
            "개정 번호·상품 코드·상위 참조·시각",
            "하나의 ID에는 최종 유효 행 한 건")),
        "dict": Box(20, 425, 300, 90, (
            "표준 코드 사전",
            "식별자: 사전 ID",
            "조회 키: 코드 유형 + 표준 코드")),
        "view": Box(440, 425, 550, 90, (
            "검수 조회용 결합 데이터",
            "식별자: 검수 ID + 개정 번호",
            "검수 1 : 결합 데이터 1 / 이름·부서·배상금 재구성")),
    },
    arrows=(
        Arrow("emp", "inspection", "사번 참조"),
        Arrow("category", "inspection", "상위 참조"),
        Arrow("inspection", "view", "동일 검수·개정"),
        Arrow("dict", "view", "상품 코드·결과 코드 대조", dashed=True),
    ),
    height=550)

CORE = Diagram(
    boxes={
        "emp": Box(20, 20, 345, 92, (
            "silver_inspector_master",
            "PK EMP_NO",
            "UNIQUE source_bronze_row_id")),
        "cat": Box(740, 20, 360, 92, (
            "silver_category_parent_lookup",
            "PK CAT_ID",
            "UNIQUE source_bronze_row_id")),
        "fact": Box(285, 220, 550, 115, (
            "silver_inspection",
            "PK (INSP_ID, REV_NO) / UNIQUE INSP_ID",
            "FK INSPECTOR_EMP_NO → EMP_NO",
            "FK PARENT_CAT_ID → CAT_ID")),
        "joined": Box(285, 430, 550, 92, (
            "silver_inspection_join_ready",
            "PK (INSP_ID, REV_NO) / UNIQUE INSP_ID",
            "FK (INSP_ID, REV_NO) → silver_inspection")),
    },
    arrows=(
        Arrow("emp", "fact", "참조"),
        Arrow("cat", "fact", "참조"),
        Arrow("fact", "joined", "같은 최종 검수"),
    ),
    height=555)

FORECAST = Diagram(
    boxes={
        "f": Box(30, 25, 470, 100, (
            "gold_workload_forecast_v1",
            "PK (forecast_method, forecast_date)",
            "날짜와 예측 방법별 한 행")),
        "s": Box(620, 25, 470, 100, (
            "gold_staffing_scenario_v1",
            "PK (forecast_method, forecast_date, scenario_name)",
            "FK (forecast_method, forecast_date) → 예측")),
    },
    arrows=(
        Arrow("f", "s", "1 : N"),
    ),
    height=155)

# 파일 이름: 그림
DIAGRAM_FILES = {
    "conceptual.svg": CONCEPTUAL,
    "logical.svg": LOGICAL,
    "physical_core.svg": CORE,
    "physical_forecast.svg": FORECAST,
}
