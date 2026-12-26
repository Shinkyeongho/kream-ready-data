"""실행 순서. sql/execution_order.txt에 적은 차례를 따른다."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Step:
    path: Path

    @property
    def number(self) -> str:
        """파일 이름 앞의 번호. 54A처럼 글자가 붙은 것도 있다."""
        return self.path.name.split("_", 1)[0]

    @property
    def stage(self) -> str:
        return self.path.parent.name


@dataclass(frozen=True)
class Plan:
    steps: tuple[Step, ...]

    @classmethod
    def read(cls, sql_folder: Path) -> "Plan":
        repro = sql_folder / "repro"
        lines = (sql_folder / "execution_order.txt").read_text(encoding="utf-8").split()
        listed = [repro / line for line in lines]
        found = set(repro.rglob("*.sql"))
        if len(listed) != len(set(listed)) or set(listed) != found:
            different = sorted(path.name for path in set(listed) ^ found)
            raise ValueError(f"execution_order.txt와 sql/repro의 파일이 다릅니다: {different or '같은 파일이 두 번 있음'}")
        return cls(tuple(Step(path) for path in listed))

    def between(self, first: str | None, last: str | None) -> "Plan":
        """first와 last 단계를 모두 포함한다."""
        numbers = [step.number for step in self.steps]
        for number in (first, last):
            if number is not None and number not in numbers:
                raise ValueError(f"{number}번 단계가 없습니다. 있는 번호: {' '.join(numbers)}")
        start = numbers.index(first) if first else 0
        end = numbers.index(last) + 1 if last else len(numbers)
        if start >= end:
            raise ValueError(f"{first}번이 {last}번보다 뒤에 있습니다.")
        return Plan(self.steps[start:end])
