"""원본 CSV 진단 기록(reports/bronze)으로 만드는 AS-IS 보고서."""
from collections import Counter
from typing import Any

from kream.files import read_json, read_records
from kream.reports.html import cards, escape, record_table, render, report_page, table
from kream.reports.svg import bar_chart
from kream.settings import Layout

TITLE = "KREAM AS-IS 프로파일링 보고서"
FILE_NAME = "asis_profiling_report.html"
INDEX_LINK = f'<p><a href="{FILE_NAME}">원본 AS-IS 프로파일링과 SQL 대조 보고서 열기</a></p>'
SOURCE_CARDS = ((5, "공급 원본 파일"), (674_232, "전체 파일 물리 행"), (49, "업무 컬럼"), (335_000, "검수 원천 행"))
RERUN_COMMANDS = """\
python src/profile_bronze.py --raw-dir "원본폴더" --output "reports/bronze"
python src/audit_bronze.py --raw-dir "원본폴더" --final-zip "KREAM_Final_Data_Full_20261015.zip"
python src/build_documents.py"""


def _contamination(audit: dict[str, Any]) -> dict[str, int]:
    """진단 기록에는 한 건 이상 나온 오염만 있으므로, 없는 오염은 0건으로 센다."""
    rows = Counter({(item["column_name"], item["issue"]): item["rows"] for item in audit["metrics"]})
    return {
        "conflict_rows": audit["conflict_rows"],
        "done_before_inbound": rows["DATETIME", "DONE_BEFORE_INBOUND"],
        "extracted_before_done": rows["DATETIME", "EXTRACTED_BEFORE_DONE"],
        "missing_price": rows["TRADE_PRICE_KRW", "MISSING_PRICE"],
        "negative_price": rows["TRADE_PRICE_KRW", "NEGATIVE_PRICE"],
        "duration_sentinel": rows["INSP_DURATION_MIN", "SENTINEL_MINUS_999"],
        "nonstandard_name": rows["ITEM_NM", "NOT_EXACT_STANDARD_NAME"],
        "nonstandard_active": audit["nonstandard_active_rows"],
    }


def _chart(audit: dict[str, Any], counts: dict[str, int]) -> str:
    return bar_chart(
        label="원본 주요 진단 항목별 행 수",
        title="원본 검수 335,000행의 주요 진단 항목",
        note="항목 간 중첩 가능. 상품명 불일치는 복구 가능 후보를 포함하며 모두 격리 대상인 것은 아니다.",
        bars=[
            ("동일 개정 충돌", counts["conflict_rows"]),
            ("시간 역전", audit["time_order_error_rows"]),
            ("금액 결측·음수", counts["missing_price"] + counts["negative_price"]),
            ("소요시간 -999", counts["duration_sentinel"]),
            ("상품명 표준명 불일치", counts["nonstandard_name"])])


def _standard_gap(layout: Layout) -> str:
    path = layout.bronze_reports / "asis_to_be_column_gap.csv"
    if not path.exists():
        return ""
    return render("asis_standard_gap.html", {"gap_rows": record_table({
        "파일": "source_file", "컬럼": "column_name", "목표 타입": "target_type",
        "검사한 비결측 행": "nonnull_checked_rows", "타입·형식 차이": "target_type_format_difference_rows",
        "업무 도메인 차이": "business_domain_difference_rows", "대상 형식": "target_format",
        "허용값·형식": "business_domain"}, read_records(path))})


def _body(layout: Layout, audit: dict[str, Any], counts: dict[str, int], chart: str) -> str:
    bronze = layout.bronze_reports
    return render("asis_profiling_report.html", {
        **counts,
        "executed_at": escape(audit["executed_at_kst"]),
        "pandas_version": escape(audit["pandas_version"]),
        "cards": cards((f"{value:,}", label) for value, label in SOURCE_CARDS),
        "source_files": table(
            ["원본 CSV", "행 수", "명세 건수와 차이", "컬럼 수", "추가 완전 중복 행"],
            [[row["file"], f"{int(row['rows']):,}", row["row_difference"], row["columns"], row["exact_duplicate_rows"]]
             for row in read_records(bronze / "source_manifest.csv")]),
        "chart": chart,
        "column_profiles": record_table({
            "파일": "file", "컬럼": "column", "전체 행": "rows", "빈 값": "blank_rows",
            "문자열 결측 표현": "literal_missing_rows", "원문 고유값": "raw_distinct_values",
            "최대 길이": "max_char_length", "앞뒤 공백": "outer_space_rows",
            "문자 해석 오류": "replacement_character_rows"}, read_records(bronze / "asis_column_profile.csv")),
        "standard_gap": _standard_gap(layout),
        "keys": record_table({
            "파일": "file", "식별자": "key_column", "원문 고유키": "raw_distinct_keys",
            "정규화 후 고유키": "normalized_distinct_keys",
            "표기 변환 후보 행": "normalization_changed_rows"}, read_records(bronze / "asis_key_profile.csv")),
        "active_values": table(
            ["원본 재직 값", "원본 행 수", "정책상 표준값"],
            [[repr(row["raw_active_yn"]), row["rows"], row["standard_active_yn"]]
             for row in read_records(bronze / "active_status_profile.csv")]),
        "compared_metrics": audit["sql_comparison_metrics"],
        "different_metrics": audit["sql_comparison_differences"],
        "sql_comparison": record_table({
            "지표": "metric", "Pandas 직접 진단": "pandas_value",
            "기존 SQL 진단": "previous_sql_value", "차이": "difference"}, audit["sql_comparison"]),
        "source_checks": record_table({
            "검사": "check", "검사 행·필드 수": "checked_rows", "위반 수": "failed_rows",
            "판정": "status", "검사 정의": "definition"}, audit["checks"]),
        "fallback_ids": f"{audit['fallback_to_revision1_rows']:,}",
        "commands": RERUN_COMMANDS,
    })


def _link_from_index(layout: Layout) -> None:
    path = layout.reports / "index.html"
    text = path.read_text(encoding="utf-8")
    if FILE_NAME not in text:
        path.write_text(text.replace("</h1>", "</h1>" + INDEX_LINK, 1), encoding="utf-8")


def build(layout: Layout) -> None:
    audit = read_json(layout.bronze_reports / "asis_audit_summary.json")
    counts = _contamination(audit)
    chart = _chart(audit, counts)
    (layout.reports / "asis_diagnosis.svg").write_text(chart, encoding="utf-8")
    (layout.reports / FILE_NAME).write_text(
        report_page(TITLE, "asis.css", _body(layout, audit, counts, chart)), encoding="utf-8")
    _link_from_index(layout)
    print("AS-IS 보고서 작성 완료")
