"""sql/execution_order.txt의 순서대로 재현 SQL을 실행한다. SQL 파일은 고치지 않는다."""
import argparse
import shlex
from pathlib import Path

from kream.settings import REPOSITORY
from kream.sql import runner
from kream.sql.client import MysqlClient, SqlError
from kream.sql.plan import Plan
from kream.sql.script import SUPERSEDED_QUERIES, WRITTEN_FOLDER, WRITTEN_SCHEMA, Target


def parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", default=WRITTEN_SCHEMA, help="새로 만들 스키마 이름")
    parser.add_argument("--input-dir", default=WRITTEN_FOLDER, help="MySQL 서버에서 본 원본 CSV 폴더")
    parser.add_argument("--output-dir", default=WRITTEN_FOLDER, help="MySQL 서버에서 본 결과 CSV 폴더")
    parser.add_argument("--from", dest="first", metavar="번호", help="시작할 단계. 예: 26")
    parser.add_argument("--to", dest="last", metavar="번호", help="마지막 단계. 예: 54E")
    parser.add_argument("--client", default="mysql", help='mysql 명령. 예: "mysql --login-path=local"')
    parser.add_argument("--logs", type=Path, default=REPOSITORY.root / "data/exports/sql-logs")
    parser.add_argument(
        "--all-queries", action="store_true",
        help=f"느려서 다음 단계가 대신한 조회({', '.join(SUPERSEDED_QUERIES)})도 실행")
    parser.add_argument("--dry-run", action="store_true", help="실행하지 않고 순서만 보여 준다")
    return parser.parse_args()


def main() -> None:
    options = parse()
    try:
        plan = Plan.read(REPOSITORY.root / "sql").between(options.first, options.last)
        target = Target(options.schema, options.input_dir, options.output_dir)
        if options.dry_run:
            print("\n".join(f"{step.stage}/{step.path.name}" for step in plan.steps))
            return
        skipped = () if options.all_queries else tuple(SUPERSEDED_QUERIES)
        runner.run(plan, target, MysqlClient(shlex.split(options.client)), options.logs, skipped)
    except (SqlError, ValueError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
