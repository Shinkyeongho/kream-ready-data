"""계획한 단계를 하나씩 실행하고 단계별 화면 출력을 파일로 남긴다."""
import time
from collections.abc import Collection
from pathlib import Path

from kream.sql.client import SqlClient, SqlError
from kream.sql.plan import Plan, Step
from kream.sql.script import Target, without_queries

FIRST_STEP = "00"


def prepare(step: Step, target: Target, skipped: Collection[str]) -> str:
    return target.apply(without_queries(step.path.read_text(encoding="utf-8"), skipped))


def refuse_used_schema(client: SqlClient, schema: str) -> None:
    """이미 만든 결과를 다시 만들거나 섞지 않도록, 처음부터 실행할 때는 빈 스키마만 받는다."""
    output = client.run(
        "SELECT CONCAT('tables=', COUNT(*)) AS existing FROM information_schema.tables "
        f"WHERE table_schema = '{schema}';")
    if "tables=0" not in output:
        raise SqlError(
            f"{schema} 스키마에 이미 테이블이 있습니다. 다른 이름을 --schema로 주거나, "
            "이어서 실행하려면 --from으로 시작할 단계를 적어 주세요.")


def run(plan: Plan, target: Target, client: SqlClient, logs: Path, skipped: Collection[str] = ()) -> None:
    if plan.steps[0].number == FIRST_STEP:
        refuse_used_schema(client, target.schema)
    logs.mkdir(parents=True, exist_ok=True)
    for step in plan.steps:
        started = time.monotonic()
        try:
            output = client.run(prepare(step, target, skipped))
        except SqlError as error:
            raise SqlError(f"{step.stage}/{step.path.name}에서 멈췄습니다. {error}") from error
        (logs / f"{step.path.stem}.txt").write_text(output, encoding="utf-8")
        print(f"{step.stage}/{step.path.stem}  {time.monotonic() - started:.1f}초", flush=True)
