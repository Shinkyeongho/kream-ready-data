"""팀 발표에 쓴 시각화 10개. 제공받은 이름, 저장소의 이름, 재계산한 원자료를 한곳에서 관리한다."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ProvidedImage:
    provided_name: str
    asset: str
    title: str
    data: str
    note: str


PROVIDED_IMAGES = (
    ProvidedImage(
        "01___.png", "01_general_department_risk.png",
        "일반 검수 부서별 위험", "general_department_risk.csv",
        "일반 검수 기간·REV_NO=1. 산식 배상액과 판정 코드 건수"),
    ProvidedImage(
        "02___.png", "02_duration_distribution.png",
        "검수 소요시간 분포", "general_duration_distribution.csv",
        "일반 검수. 상자그림은 분포이며 시간과 오류의 인과를 입증하지 않음"),
    ProvidedImage(
        "03___.png", "03_product_department_error.png",
        "상품·부서별 일반 검수 오판정률", "product_department_error_rate_pct.csv",
        "상품·부서별 오판정 코드 건수 / 해당 상품·부서 검수 건수 × 100"),
    ProvidedImage(
        "04___.png", "04_reinspection_department_risk.png",
        "재검수 부서별 배상 위험과 오판정 확인", "reinspection_department_risk.csv",
        "2026.10월 재검수. 재검수 자체의 오류율과 구분"),
    ProvidedImage(
        "05__1_2_.png", "05_first_reinspection_mix.png",
        "최초·재검수 구성비", "latest_revision_mix_pct.csv",
        "왼쪽은 현재 상태, 오른쪽은 유효 작업 이력. 오른쪽 CSV는 valid_workload_mix_pct.csv"),
    ProvidedImage(
        "06___.png", "06_department_headcount.png",
        "팀별 등록 인원과 직급", "department_position_counts.csv",
        "마스터의 비재직자도 포함. 실제 출근·근무 인원과 구분"),
    ProvidedImage(
        "07___.png", "07_position_composition.png",
        "팀별 직급 구성비", "department_position_share_pct.csv",
        "부서별 직급 인원 / 해당 부서 등록 인원 × 100"),
    ProvidedImage(
        "08___.png", "08_product_department_counts.png",
        "팀별 상품 검수 건수", "product_department_counts.csv",
        "일반 검수 범위의 상품·부서 교차 건수"),
    ProvidedImage(
        "09___.png", "09_product_department_share.png",
        "팀별 상품 구성비", "product_department_share_pct.csv",
        "각 상품 건수 / 해당 부서 전체 일반 검수 건수 × 100. 열 합계 100%"),
    ProvidedImage(
        "10___.png", "10_department_product_profiles.png",
        "팀별 상품 구성 비교", "product_department_share_pct.csv",
        "09번과 같은 범위를 부서별 패널로 표시"),
)
