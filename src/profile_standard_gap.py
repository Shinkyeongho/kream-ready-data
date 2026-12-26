"""원본 49개 컬럼과 TO-BE의 타입·업무 도메인 사이의 차이를 계수한다."""
import argparse
from pathlib import Path

from kream.checks import standard_gap
from kream.settings import REPOSITORY

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=REPOSITORY.bronze_reports)
    options = parser.parse_args()
    standard_gap.run(options.raw_dir, options.output, REPOSITORY)
    print("전체 49개 컬럼의 TO-BE 표준 차이 진단 완료")
