"""첨부 자료의 해시와 README 주요 주장에 연결한 재검산 근거를 기록한다."""
import argparse
from pathlib import Path

from kream.reports import source_audit
from kream.settings import REPOSITORY

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    options = parser.parse_args()
    print("근거 점검표 작성 완료", source_audit.run(REPOSITORY, options.pdf, options.images))
