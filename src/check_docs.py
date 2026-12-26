"""상대 링크·이미지·팀 범위와 숫자 근거의 기본 일관성을 확인한다."""
import json

from kream.checks import documents
from kream.settings import REPOSITORY

if __name__ == "__main__":
    report = documents.run(REPOSITORY)
    print(json.dumps(report, ensure_ascii=False))
    raise SystemExit(0 if report["passed"] else 1)
