"""결과 파일을 같은 형식으로 읽고 쓴다. 한글이 있으므로 항상 UTF-8을 쓴다."""
import csv
import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

Clock = Callable[[], datetime]
KST = timezone(timedelta(hours=9))


def now_kst() -> datetime:
    return datetime.now(KST)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def write_json(path: Path, value: Any) -> None:
    path.write_text(to_json(value), encoding="utf-8")


def read_records(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: pd.DataFrame | list[dict[str, Any]], index: bool = False) -> None:
    pd.DataFrame(rows).to_csv(path, index=index, encoding="utf-8-sig")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def bytes_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
