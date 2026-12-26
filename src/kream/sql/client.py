"""SQL을 실행하는 곳. 시험에서는 MySQL 없이 같은 모양의 다른 객체를 넣는다."""
import subprocess
from collections.abc import Sequence
from typing import Protocol


class SqlError(RuntimeError):
    pass


class SqlClient(Protocol):
    def run(self, script: str) -> str:
        """SQL을 실행하고 화면 출력을 돌려준다. 실패하면 SqlError를 낸다."""


class MysqlClient:
    """mysql 명령을 쓴다. 비밀번호는 받지 않으므로 mysql의 로그인 경로나 옵션 파일에 저장해 둔다."""

    def __init__(self, command: Sequence[str]) -> None:
        self._command = [*command, "--default-character-set=utf8mb4", "--table"]

    def run(self, script: str) -> str:
        try:
            result = subprocess.run(self._command, input=script.encode("utf-8"), capture_output=True)
        except FileNotFoundError as error:
            raise SqlError(f"{self._command[0]} 명령을 찾지 못했습니다. --client로 mysql의 위치를 알려 주세요.") from error
        if result.returncode:
            raise SqlError(result.stderr.decode("utf-8", errors="replace").strip())
        return result.stdout.decode("utf-8")
