"""팀 발표의 기간·분모별 지표를 최종 CSV에서 다시 계산하고 원자료를 저장한다."""
import argparse
from pathlib import Path

from kream.checks import team_metrics
from kream.files import to_json
from kream.settings import REPOSITORY

DETAILS = {"checks", "staff"}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    report = team_metrics.run(parser.parse_args().source, REPOSITORY)
    print(to_json({key: value for key, value in report.items() if key not in DETAILS}))
    print("checks", len(report["checks"]))
