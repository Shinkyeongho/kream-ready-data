"""첨부 자료의 해시와, README 주요 주장에 연결한 재검산 근거를 기록한다."""
import zipfile
from pathlib import Path
from typing import Any

from kream.files import bytes_sha256, file_sha256, read_json, read_records, write_csv, write_json
from kream.reports.provided_images import PROVIDED_IMAGES
from kream.reports.templating import fill, read_template
from kream.settings import Layout

REPORT = "README_SOURCE_AUDIT.md"

# README에 적은 값. 결과 파일의 값이 달라지면 점검표를 만들지 않고 멈춘다.
DICTIONARY_ROWS = {
    "standard_words.csv": 149,
    "standard_terms.csv": 189,
    "standard_domains.csv": 43,
    "standard_codes.csv": 32,
    "column_standard_mapping.csv": 393,
}
PANDAS_CHECKS = 482
SOURCE_CHECKS = 13
SQL_METRICS = 8
EXPORTED_CSV_FILES = 29
IDENTICAL_EXPORTS = 27


def _expect(name: str, actual: object, expected: object) -> None:
    if actual != expected:
        raise ValueError(f"README 근거와 다릅니다. {name}: {actual} (기대값 {expected})")


def _compare_images(archive: Path, assets: Path) -> list[dict[str, Any]]:
    records = []
    with zipfile.ZipFile(archive) as images:
        members = {Path(name).name: name for name in reversed(images.namelist())}
        for image in PROVIDED_IMAGES:
            content = images.read(members[image.provided_name])
            _expect(f"제공 이미지 {image.asset}", (assets / image.asset).read_bytes() == content, True)
            records.append({
                "provided_name": image.provided_name, "readme_asset": image.asset,
                "sha256": bytes_sha256(content), "original_bytes_preserved": True})
    return records


def _recheck(layout: Layout) -> dict[str, Any]:
    dictionaries = {name: len(read_records(layout.dictionaries / name)) for name in DICTIONARY_ROWS}
    final = read_json(layout.reports / "pandas_verification_summary.json")
    bronze = read_json(layout.bronze_reports / "asis_audit_summary.json")
    team = read_json(layout.team_reports / "verification.json")
    forecast = read_json(layout.evidence / "forecast_verification.json")
    exports = read_json(layout.evidence / "export_comparison.json")

    _expect("표준 사전 행 수", dictionaries, DICTIONARY_ROWS)
    _expect("Pandas 검사 수", final["checks"], PANDAS_CHECKS)
    _expect("Pandas 검사 실패", final["failed_checks"], 0)
    _expect("원본 추적 검사 실패", bronze["source_failed_checks"], 0)
    _expect("SQL 진단과의 차이", bronze["sql_comparison_differences"], 0)
    _expect("운영 분석 검사 실패", team["failed_checks"], 0)
    _expect("예측 검사 실패", forecast["failed_checks"], 0)
    _expect("내보낸 CSV 수", exports["csv_count"], EXPORTED_CSV_FILES)
    _expect("바이트까지 같은 CSV 수", exports["byte_identical_count"], IDENTICAL_EXPORTS)
    return {
        "dictionary_counts": dictionaries,
        "pandas_checks": PANDAS_CHECKS,
        "source_checks": SOURCE_CHECKS,
        "sql_comparison_metrics": SQL_METRICS,
        "team_analysis_checks": len(team["checks"]),
        "forecast_checks": forecast["count"],
        "verification_source_sha256": final["source_sha256"],
        "team_analysis_source_sha256": team["source_sha256"],
        "exports_business_identical": IDENTICAL_EXPORTS,
        "failed_checks_in_rechecks": 0,
    }


def run(layout: Layout, presentation: Path, images: Path) -> dict[str, Any]:
    provided = _compare_images(images, layout.assets)
    write_csv(layout.evidence / "provided_assets.csv", provided)
    audit = {
        "pdf_sha256": file_sha256(presentation),
        "image_zip_sha256": file_sha256(images),
        "provided_images": len(provided),
        **_recheck(layout),
    }
    write_json(layout.evidence / "readme_audit.json", audit)
    (layout.evidence / REPORT).write_text(
        fill(read_template(REPORT).removesuffix("\n"), audit), encoding="utf-8")
    return audit
