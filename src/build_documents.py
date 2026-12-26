"""실제 메타데이터와 실행 결과로 표준 사전·모델링 명세·검증 보고서를 만든다."""
from kream.reports import model_pages
from kream.settings import REPOSITORY

if __name__ == "__main__":
    model_pages.build(REPOSITORY)
