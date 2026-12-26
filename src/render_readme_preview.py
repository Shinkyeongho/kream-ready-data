"""README를 오프라인 HTML로 미리 보기 위한 보조 코드. markdown-it-py가 필요하다."""
from kream.reports import readme
from kream.settings import REPOSITORY

if __name__ == "__main__":
    readme.build(REPOSITORY)
