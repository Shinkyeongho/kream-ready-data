"""발표 통계 10개를 계산해 출력한다. 입력 CSV와 계산할 통계를 명령에서 고른다."""
import argparse
from pathlib import Path

from kream.presentation.data import PresentationData
from kream.presentation.statistics import STATISTICS

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(f"{number}  {item.title}" for number, item in STATISTICS.items()))
    parser.add_argument("--input", type=Path, required=True, help="검수·검수원·카테고리를 합친 정제 CSV")
    parser.add_argument("--stat", nargs="+", choices=STATISTICS, default=list(STATISTICS), metavar="번호")
    options = parser.parse_args()
    data = PresentationData.read(options.input)
    for number in options.stat:
        for result in STATISTICS[number].compute(data):
            print(result)
