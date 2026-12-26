"""기존 최종 ZIP과 재실행 ZIP의 업무 CSV 및 실행 메타데이터 차이를 구분한다."""
import argparse
from pathlib import Path

from kream.checks import export_comparison
from kream.settings import REPOSITORY

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--repro", type=Path, required=True)
    options = parser.parse_args()
    report = export_comparison.run(options.original, options.repro, REPOSITORY)
    print("CSV", report["csv_count"], "byte-identical", report["byte_identical_count"])
