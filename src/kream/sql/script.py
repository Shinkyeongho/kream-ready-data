"""SQL 파일 한 개를 실행할 곳에 맞게 바꾼다."""
import re
from collections.abc import Collection
from dataclasses import dataclass

WRITTEN_SCHEMA = "kream_project_repro"
WRITTEN_FOLDER = "C:/ProgramData/MySQL/MySQL Server 8.4/Uploads/"
FILE_CLAUSE = re.compile(r"\b(INFILE|OUTFILE)(\s+)'" + re.escape(WRITTEN_FOLDER))
SCHEMA_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
QUERY_HEADER = re.compile(r"^-- 작업 (\w+-\d+):", re.MULTILINE)

# 느려서 다음 단계가 대신한 조회. {뺄 조회: 같은 내용을 확인하는 조회}
SUPERSEDED_QUERIES = {"25-2": "26-6", "25-3": "26-7", "30-4": "31-4"}


@dataclass(frozen=True)
class Target:
    """SQL을 실행할 스키마와, MySQL 서버가 원본 CSV를 읽고 결과 CSV를 쓰는 폴더."""

    schema: str = WRITTEN_SCHEMA
    input_folder: str = WRITTEN_FOLDER
    output_folder: str = WRITTEN_FOLDER

    def __post_init__(self) -> None:
        if not SCHEMA_NAME.fullmatch(self.schema):
            raise ValueError(f"스키마 이름은 영문자로 시작하고 영문자·숫자·밑줄만 씁니다: {self.schema}")
        for folder in (self.input_folder, self.output_folder):
            if "'" in folder or "\\" in folder:
                raise ValueError(f"폴더에는 따옴표와 역슬래시를 쓸 수 없습니다. / 로 적어 주세요: {folder}")

    def apply(self, script: str) -> str:
        folders = {"INFILE": self.input_folder, "OUTFILE": self.output_folder}
        script = FILE_CLAUSE.sub(
            lambda found: f"{found[1]}{found[2]}'{folders[found[1]].rstrip('/')}/", script)
        return script.replace(WRITTEN_SCHEMA, self.schema)


def without_queries(script: str, numbers: Collection[str]) -> str:
    """'-- 작업 25-2:'처럼 번호를 적은 조회 가운데 numbers에 있는 것을 뺀다."""
    starts = [found.start() for found in QUERY_HEADER.finditer(script)]
    blocks = [script[start:end] for start, end in zip([0, *starts], [*starts, len(script)])]
    kept = []
    for block in blocks:
        header = QUERY_HEADER.match(block)
        if header is None or header[1] not in numbers:
            kept.append(block)
    return "".join(kept)
