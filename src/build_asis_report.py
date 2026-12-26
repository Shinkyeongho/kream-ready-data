"""원본 CSV의 실제 Pandas 실행 결과로 AS-IS 보고서를 만든다."""
from kream.reports import asis_page
from kream.settings import REPOSITORY

if __name__ == "__main__":
    asis_page.build(REPOSITORY)
