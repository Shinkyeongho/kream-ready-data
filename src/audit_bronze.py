"""공급 원본의 오염과 정제 결과의 적용 근거를 독립적으로 대조한다."""
import argparse
import json
from pathlib import Path

from kream.checks.source import audit
from kream.settings import REPOSITORY

DETAILS = {"metrics", "checks", "sql_comparison"}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--final-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=REPOSITORY.bronze_reports)
    options = parser.parse_args()
    summary = audit.run(options.raw_dir, options.final_zip, options.output, REPOSITORY)
    print(json.dumps({key: value for key, value in summary.items() if key not in DETAILS}, ensure_ascii=False))
