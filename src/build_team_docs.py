"""실제 메타데이터와 재검산 CSV에서 팀 프로젝트 상세 문서를 생성한다."""
from kream.reports import team_docs
from kream.settings import REPOSITORY

if __name__ == "__main__":
    team_docs.build(REPOSITORY)
