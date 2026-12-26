"""검증된 KREAM CSV를 읽어 발표용 그래프와 수치표를 만든다.

DB 연결과 원본 수정 없이 실행한다. 그리는 코드는 저장소 src/kream/charts에 있다.
"""
import argparse
import sys
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE.parents[1] / "src"))

from kream.charts import book  # noqa: E402  (위에서 찾을 폴더를 먼저 알려 줘야 한다)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="KREAM 발표용 시각화 생성")
    parser.add_argument("--data-dir", type=Path, default=PIPELINE / "data")
    parser.add_argument("--output-dir", type=Path, default=PIPELINE / "outputs")
    options = parser.parse_args()
    book.build(options.data_dir.resolve(), options.output_dir.resolve())
