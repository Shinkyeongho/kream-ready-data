"""공급받은 원본 CSV 다섯 개를 변경 없이 읽어 AS-IS 품질을 진단한다."""
import argparse
import json
from pathlib import Path

from kream.checks import bronze_profile

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("reports/bronze"))
    options = parser.parse_args()
    print(json.dumps(bronze_profile.run(options.raw_dir, options.output), ensure_ascii=False))
