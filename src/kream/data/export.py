"""최종 내보내기 ZIP에서 테이블을 이름으로 꺼낸다."""
import io
import zipfile
from collections.abc import Iterator
from pathlib import Path
from types import TracebackType

import pandas as pd

from kream.data.catalog import Catalog
from kream.data.outfile import parse_lines

ORIGINAL_PREFIX = "kream_full_"
RERUN_PREFIX = "kream_repro_full_"


class Export:
    """원본 실행과 재실행은 파일 이름 앞부분만 다르다. 어느 쪽인지는 ZIP 내용으로 정한다."""

    def __init__(self, source: Path, catalog: Catalog) -> None:
        self.source = source
        self.catalog = catalog
        self._archive = zipfile.ZipFile(source)
        self._paths = {Path(name).name: name for name in self._archive.namelist() if name.endswith(".csv")}
        rerun = any(name.startswith(RERUN_PREFIX) for name in self._paths)
        self.prefix = RERUN_PREFIX if rerun else ORIGINAL_PREFIX

    def __enter__(self) -> "Export":
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None,
                 trace: TracebackType | None) -> None:
        self._archive.close()

    @property
    def files(self) -> dict[str, str]:
        """앞부분을 뗀 파일 이름 → ZIP 안의 파일 이름."""
        return {name.removeprefix(self.prefix): name for name in self._paths}

    def content(self, file: str) -> bytes:
        return self._archive.read(self._paths[file])

    def read(self, table: str) -> pd.DataFrame:
        columns = self.catalog.column_names(table)
        rows = list(self._rows(table))
        if any(len(row) != len(columns) for row in rows):
            raise ValueError("컬럼 수 불일치: " + table)
        return pd.DataFrame(rows, columns=columns, dtype="string")

    def records(self, table: str) -> Iterator[dict[str, str | None]]:
        """행이 많은 테이블을 한 줄씩 읽는다."""
        columns = self.catalog.column_names(table)
        for row in self._rows(table):
            yield dict(zip(columns, row))

    def _rows(self, table: str) -> Iterator[list[str | None]]:
        with self._archive.open(self._paths[self.prefix + table + ".csv"]) as stream:
            yield from parse_lines(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
