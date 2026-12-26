"""입력 기간·예측·평가 오차·가용시간 시나리오를 원자료에서 독립 검산한다."""
import argparse
from pathlib import Path

from kream.checks import forecast
from kream.settings import REPOSITORY

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    log = forecast.run(parser.parse_args().source, REPOSITORY)
    print("forecast checks", len(log.rows), "failed", log.failed)
