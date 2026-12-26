"""검사 결과를 모으는 기록장. 기록 방식이 같은 검사끼리 하나를 함께 쓴다."""
from typing import Any


class RuleLog:
    """최종 결과의 테이블·컬럼별 규칙 검사. 실패해도 끝까지 검사하고 건수를 남긴다."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.domains: list[dict[str, str]] = []

    def add(self, table: str, column: str, rule: str, checked: int, failed: int, definition: str) -> None:
        checked, failed = int(checked), int(failed)
        status = "PASS" if failed == 0 and checked else "NO_VALUES" if not checked else "FAIL"
        self.rows.append({
            "table_name": table, "column_name": column, "rule_id": rule, "checked_rows": checked,
            "failed_rows": failed,
            "compliance_pct": round(100 * (checked - failed) / checked, 8) if checked else None,
            "status": status, "definition": definition})

    def add_domain(self, table: str, column: str, rule: str, allowed: str, source: str) -> None:
        self.domains.append({"table_name": table, "column_name": column, "domain_rule": rule,
                             "allowed_values": allowed, "source": source})


class SourceLog:
    """원본 물리 행과 정제 결과의 대조."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def add(self, name: str, checked: int, failed: int, definition: str) -> None:
        self.rows.append({"check": name, "checked_rows": int(checked), "failed_rows": int(failed),
                          "status": "PASS" if failed == 0 else "FAIL", "definition": definition})


class ExpectationLog:
    """발표·예측 수치의 재계산. 기대값과 다르면 바로 멈춘다."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def equal(self, name: str, actual: object, expected: object) -> None:
        row = {"check": name, "actual": str(actual), "expected": str(expected), "passed": actual == expected}
        self.rows.append(row)
        if not row["passed"]:
            raise AssertionError(row)

    @property
    def failed(self) -> int:
        return sum(not row["passed"] for row in self.rows)
