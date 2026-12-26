"""MySQL OUTFILE 해석과 내보내기 ZIP 읽기."""
import pytest

from kream.data.export import Export
from kream.data.outfile import parse_line
from support.export_files import read_zip, to_outfile, write_zip


@pytest.mark.parametrize(("line", "values"), [
    (r'\N,"","NULL"', [None, "", "NULL"]),
    (r'"a,b","따옴표 \" 안","역슬래시 \\"', ["a,b", '따옴표 " 안', "역슬래시 \\"]),
    (r'"두 줄\n값","탭\t값",12.50', ["두 줄\n값", "탭\t값", "12.50"]),
    ("1,", ["1", ""]),
    ('"끝"\r\n', ["끝"]),
])
def test_null_empty_and_escaped_text_are_different(line, values):
    assert parse_line(line) == values


def test_broken_line_is_refused():
    with pytest.raises(ValueError, match="구분자"):
        parse_line('"a"b')


def test_missing_column_is_refused(export_sample, catalog, tmp_path):
    tables = read_zip(export_sample)
    tables["silver_product_std_dict"][0].pop()
    broken = write_zip(tmp_path / "broken.zip", {name: to_outfile(rows) for name, rows in tables.items()})
    with Export(broken, catalog) as export, pytest.raises(ValueError):
        export.read("silver_product_std_dict")
