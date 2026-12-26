"""저장소 안의 폴더 위치. 시험에서는 다른 폴더를 넣어 실제 결과 파일을 건드리지 않는다."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Layout:
    root: Path

    @property
    def metadata(self) -> Path:
        return self.root / "metadata"

    @property
    def dictionaries(self) -> Path:
        return self.root / "dictionaries"

    @property
    def reports(self) -> Path:
        return self.root / "reports"

    @property
    def bronze_reports(self) -> Path:
        return self.reports / "bronze"

    @property
    def team_reports(self) -> Path:
        return self.reports / "team_analysis"

    @property
    def evidence(self) -> Path:
        return self.root / "evidence"

    @property
    def docs(self) -> Path:
        return self.root / "docs"

    @property
    def assets(self) -> Path:
        return self.root / "assets"


REPOSITORY = Layout(Path(__file__).resolve().parents[2])
