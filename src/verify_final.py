"""최종 OUTFILE ZIP을 Pandas로 읽어 표준·키·참조·업무 규칙을 재검증한다. 실패가 있으면 종료 코드 1."""
import argparse
import json
from pathlib import Path

from kream.checks import final
from kream.settings import REPOSITORY

DETAILS = {"scope", "quality_snapshot", "per_table_rows"}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    summary = final.run(parser.parse_args().source, REPOSITORY)
    print(json.dumps({key: value for key, value in summary.items() if key not in DETAILS}, ensure_ascii=False))
    raise SystemExit(1 if summary["failed_checks"] > 0 else 0)
