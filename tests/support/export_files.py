"""시험용 내보내기 ZIP 만들기. 값을 MySQL OUTFILE 형식으로 적는다."""
import random
import zipfile
from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal
from pathlib import Path

from kream.data.catalog import MANIFEST_TABLE, Catalog
from kream.data.outfile import parse_lines

PREFIX = "kream_repro_full_"
KEY_COLUMNS = {"INSP_ID", "REV_NO", "EMP_NO", "CAT_ID", "STD_CODE", "CODE_TYPE", "DICT_ID"}
DAMAGED_CELLS = 3
Row = list[str | None]


def encode(value: object) -> str:
    if value is None:
        return r"\N"
    if isinstance(value, (int, Decimal)):
        return str(value)
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def to_outfile(rows: Iterable[Iterable[object]]) -> str:
    return "".join(",".join(encode(value) for value in row) + "\n" for row in rows)


def write_zip(target: Path, tables: Mapping[str, str], prefix: str = PREFIX) -> Path:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for table, content in tables.items():
            archive.writestr(f"export/{prefix}{table}.csv", content)
    return target


def read_zip(source: Path) -> dict[str, list[Row]]:
    with zipfile.ZipFile(source) as archive:
        return {
            Path(name).stem.removeprefix(PREFIX):
                list(parse_lines(archive.read(name).decode("utf-8").splitlines()))
            for name in sorted(archive.namelist())}


def _is_number(column_type: str) -> bool:
    return column_type.startswith(("decimal", "int", "bigint", "tinyint"))


def _missing(rng: random.Random, values: list[str | None], index: int, column_type: str) -> str | None:
    return values[index] if _is_number(column_type) else rng.choice((None, ""))


def _out_of_range(rng: random.Random, values: list[str | None], index: int, column_type: str) -> str | None:
    if _is_number(column_type):
        return rng.choice(("-1", "-7", "99999999999999999999999", "0", "101"))
    if column_type.startswith("date"):
        return rng.choice(("2026-13-45", "2026-02-30 10:00:00", "2027-01-01 00:00:00", "2001-01-01"))
    return (values[index] or "") + "길" * rng.choice((1, 400))


def _swapped(rng: random.Random, values: list[str | None], index: int, column_type: str) -> str | None:
    return rng.choice(values)


DAMAGES = {"missing": _missing, "out_of_range": _out_of_range, "swapped": _swapped}


def damage(source: Path, target: Path, kind: str, catalog: Catalog) -> Path:
    """열마다 칸 세 개를 망가뜨려 검사 규칙의 실패 경로를 지나게 한다. 행을 잇는 키는 그대로 둔다."""
    rng, change = random.Random(kind), DAMAGES[kind]
    tables = read_zip(source)
    for table, rows in tables.items():
        if table == MANIFEST_TABLE:
            continue
        for index, column in enumerate(catalog.columns_of(table)):
            values = [row[index] for row in rows]
            for number in rng.sample(range(len(rows)), min(len(rows), DAMAGED_CELLS)):
                if column["column_name"] not in KEY_COLUMNS:
                    rows[number][index] = change(rng, values, number, column["column_type"])
    return write_zip(target, {table: to_outfile(rows) for table, rows in tables.items()})


def lose_quarantine(source: Path, target: Path) -> Path:
    """격리한 검수 행을 모두 뺀다."""
    return _rewrite(source, target, {"quarantine_inspection": lambda rows: []})


def flip_active(source: Path, target: Path, catalog: Catalog) -> Path:
    """정상 검수원 세 명의 재직 여부를 뒤집는다."""
    index = catalog.column_names("silver_inspector_master").index("ACTIVE_YN")

    def flipped(rows: list[Row]) -> list[Row]:
        return [
            [*row[:index], "N" if row[index] == "Y" else "Y", *row[index + 1:]] if number < DAMAGED_CELLS else row
            for number, row in enumerate(rows)]
    return _rewrite(source, target, {"silver_inspector_master": flipped})


def replace_cells(source: Path, target: Path, catalog: Catalog, cells: Mapping[tuple[str, str], str | None]) -> Path:
    """{(테이블, 컬럼): 새 값}으로 테이블 첫 행의 칸을 바꾼다."""
    tables = read_zip(source)
    for (table, column), value in cells.items():
        tables[table][0][catalog.column_names(table).index(column)] = value
    return write_zip(target, {table: to_outfile(rows) for table, rows in tables.items()})


def _rewrite(source: Path, target: Path, changes: Mapping[str, Callable[[list[Row]], list[Row]]]) -> Path:
    return write_zip(target, {
        table: to_outfile(changes[table](rows) if table in changes else rows)
        for table, rows in read_zip(source).items()})
