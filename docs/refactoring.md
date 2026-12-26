# 리팩토링 기록

KREAM 검수 데이터 표준화 팀 프로젝트(`f16ad5d`)를 신경호가 다시 정리한 기록입니다. 팀 프로젝트에서 신경호는 데이터베이스 전체를 맡아 SQL을 모두 작성했고, 표준 사전, ERD, 프로젝트 문서, Python 검증 코드도 작성했습니다. Pandas 통계와 시각화 코드, 발표자료는 다른 팀원이 만들었습니다. 이 정리에서는 저장소 전체의 구조를 다뤘습니다.

먼저 계산식, 판정 기준, 보고서의 글과 숫자, SQL의 내용은 그대로 두고 구조만 바꿨습니다. 그다음 확인하다 찾은 문제 4가지를 [따로 고쳤습니다](#fixes). 코드 작성과 시험 실행에는 Claude를 사용했습니다.

| 영역 | 항목 | 이전 (`f16ad5d`) | 이후 (`47b7dea`) |
| --- | --- | --- | --- |
| Python | 파일 | 15개, `src/` 바로 아래에 14개 | 77개, 역할별 폴더 9개 |
| | 가장 긴 함수 | 235줄 (`make_charts`) | 37줄 |
| | 가장 긴 파일 | 371줄 (`make_charts.py`) | 222줄 |
| | 120자가 넘는 줄 | 227줄 (가장 긴 줄 1,707자) | 없음 |
| | 문장을 두 개 이상 쓴 줄 | 238줄 | 없음 |
| | 줄 수 | 951줄 | 3,913줄 |
| SQL | 재현 파일 85개 | 한 폴더 | 단계별 폴더 7개 |
| | 실행 | Workbench에서 하나씩 | 명령 하나로 순서대로 (하나씩 실행도 가능) |
| 시험 | 자동 시험 | 없음 | 95개 (`68c4c70`) |

Python 줄 수가 는 것은 한 줄에 이어 쓴 문장을 한 줄에 하나씩 풀어 썼고, SQL 실행 도구와 발표 통계 명령을 새로 더했기 때문입니다. 팀이 만든 발표 통계 원본(`analysis/pandas_presentation/original/`)과 시험 코드는 이 숫자에 넣지 않았습니다. 시험은 문제 4가지를 고친 뒤의 숫자입니다.

## 정리한 기준

1. 여러 곳에 적힌 값은 한 곳에 이름을 붙여 둔다.
2. 같은 일을 하는 코드는 함수 하나로 모은다.
3. 폴더는 역할로 나눈다.
4. 자주 바뀔 부분은 표나 밖에서 넣어 주는 값으로 빼서, 늘어나거나 바뀌어도 계산하는 코드는 고치지 않게 한다.

## Python

`src/*.py`는 명령을 받는 짧은 파일이고, 실제 일은 `src/kream/`이 합니다. 명령 이름과 인자는 이전과 같습니다.

```text
src/
├── audit_bronze.py, verify_final.py …  # 명령 15개
└── kream/
    ├── settings.py     # 저장소 안의 폴더 위치
    ├── policy.py       # 배상 배수, 환율, 분석 기간, 허용 코드
    ├── files.py        # 결과 파일 읽고 쓰기(UTF-8)
    ├── data/           # 원본 CSV, 최종 내보내기 ZIP, 컬럼 메타데이터 읽기
    ├── rules/          # 값 하나를 해석하는 규칙: ID, 금액, 시간, 시각, 타입
    ├── checks/         # 원본 진단, 최종 결과 재검증, 발표 수치 재계산
    │   ├── final/      #   최종 결과 검사 482개
    │   └── source/     #   원본 행과 정제 결과 대조
    ├── reports/        # HTML 보고서, 문서, 모델 그림. 긴 글은 templates/
    ├── charts/         # 발표용 그래프 9개
    ├── presentation/   # 발표 통계 10개
    └── sql/            # 재현 SQL 실행 도구
```

- **값에 이름 붙이기**: 배상금 3배, 환율 1,350원, 분석 기간, 허용 코드처럼 여러 검사에 흩어져 있던 기준값을 [`policy.py`](../src/kream/policy.py)에 모았습니다. 발표 자료에 적은 수치는 [`checks/published_figures.py`](../src/kream/checks/published_figures.py)에 따로 뒀습니다. 재계산한 값을 이 수치와 비교합니다.
- **같은 코드 모으기**: 헤더가 없고 NULL을 `\N`으로 적는 MySQL 내보내기 파일을 읽는 코드가 세 곳에 따로 있었습니다. [`data/outfile.py`](../src/kream/data/outfile.py) 하나를 검사와 그래프가 함께 씁니다.
- **값 해석 규칙**: 전각 문자와 하이픈이 섞인 사번, "만원"과 "초"처럼 단위가 섞인 값, 시간대가 다른 시각을 읽는 규칙을 [`rules/`](../src/kream/rules)로 떼어 냈습니다. 파일을 읽지 않는 함수라 값 하나씩 시험할 수 있습니다.
- **검사 표**: 최종 결과의 업무 규칙은 [`checks/final/business.py`](../src/kream/checks/final/business.py)의 `BUSINESS_CHECKS`, 원본 대조는 [`checks/source/tracing.py`](../src/kream/checks/source/tracing.py)의 `SOURCE_CHECKS`에 차례로 적었습니다. 검사를 더할 때는 함수를 만들어 이 표에 넣습니다.
- **글과 코드 나누기**: 보고서와 문서의 글이 파이썬 문자열 안에 한 줄로 들어 있었습니다. 글은 [`reports/templates/`](../src/kream/reports/templates)의 HTML과 마크다운으로 옮기고, 코드는 표와 숫자만 채웁니다.
- **그래프 표**: 그래프 9개를 그리던 함수 하나(235줄)를 그래프마다 함수 하나로 나눴습니다. [`charts/book.py`](../src/kream/charts/book.py)의 `CHARTS`에 그리는 함수와 제목, 해석, 범위를 함께 적습니다.
- **발표 통계**: 전달받은 원본 파일 11개는 그대로 보관하고, 같은 계산을 [`presentation/statistics.py`](../src/kream/presentation/statistics.py)에 정리했습니다. 원본에는 입력 경로가 코드에 적혀 있었습니다. `python src/presentation_stats.py --input 파일 --stat 01 04`처럼 입력과 통계를 명령에서 고릅니다.
- **밖에서 넣는 것**: 결과를 쓸 폴더(`Layout`), 현재 시각(`Clock`), SQL을 실행할 곳(`SqlClient`)을 인자로 받습니다. 그래서 시험할 때 저장된 보고서를 건드리지 않고, MySQL 없이도 실행 순서를 확인할 수 있습니다.

## SQL

85개 파일을 단계별 폴더로 나눴습니다. 파일 이름은 그대로이고, 내용은 아래의 [고친 문제](#fixes) 때문에 65번 하나만 바뀌었습니다.

| 폴더 | 번호 | 하는 일 |
| --- | --- | --- |
| `01_bronze_load` | 00~07 | 환경 확인, 원본 테이블 생성, 적재, 건수 확인 |
| `02_asis_diagnosis` | 08~38 | 정제 전 품질 진단 |
| `03_silver_masters` | 39~45 | 정상 사전, 검수원, 카테고리 |
| `04_inspection_checks` | 46~54E | 검수 통합 검사와 분류 차이 조사 |
| `05_silver_inspection` | 55~65 | 정상·격리·제외, 재조인, 품질 결과 |
| `06_gold_analysis` | 66~75 | 분석 집계, 작업량 예측과 평가 |
| `07_export` | 76~81 | 구조 목록과 최종 내보내기 |

SQL에는 스키마 이름과 Windows 서버의 폴더가 적혀 있어, 다른 환경에서 실행하려면 파일마다 고쳐야 했습니다. [`src/run_sql.py`](../src/run_sql.py)는 파일을 고치지 않고 실행할 때만 스키마와 폴더를 바꿔 넣습니다. 순서는 [`sql/execution_order.txt`](../sql/execution_order.txt)를 따릅니다. 사용법은 [실행 안내](REPRODUCE.md#한-번에-실행하기)에 있습니다.

작업 이력인 `sql/archive/`는 옮기거나 고치지 않았습니다. 65번에서 바꾼 내용은 `sql/change_log.json`에 더했습니다.

## 같은 결과인지 확인한 방법

원본 CSV는 저장소에 올리지 않습니다. 그래서 두 번에 나눠 확인했습니다. 먼저 가상 원본으로 정상 입력과 망가뜨린 입력을 함께 비교했고, 그다음 실제 원본 335,000행으로 처음부터 끝까지 실행했습니다.

### 실제 원본으로 확인

팀 프로젝트에서 받은 원본 CSV 5개(SHA-256이 [원본 목록](../reports/bronze/source_manifest.csv)과 같음)를 새 실행 도구로 처리하고, 2026-10-15에 저장한 결과와 비교했습니다. 문제 4가지를 고친 코드(`dfd6016`)로 실행했습니다.

| 영역 | 비교한 것 | 결과 |
| --- | --- | --- |
| SQL | 85단계를 실행해 내보낸 CSV 29개와 [10월 15일 결과의 SHA-256](../evidence/export_comparison.json) | 27개는 파일이 완전히 같음. 2개는 실행 시각만 다르고, 시각을 그때 값으로 바꾸면 해시까지 같음 |
| 검사 | 최종 결과 482개, 원본 대조 13개, 발표 수치 68개, 예측 114개 | 실패 0개 |
| 진단·검증 파일 | 새로 만든 파일과 저장소에 있던 파일 | 실행 시각과 입력 ZIP의 해시를 빼고 같음 |
| 발표 통계 | 정상 검수 271,787행으로 실행한 원본 파일 11개와 새 명령의 화면 출력 | 같음 |

파일별 해시와 환경은 [실행 기록](../evidence/refactoring_real_data_check.json)에 있습니다. SQL은 시험용 MySQL 8.4.13(CPU 4개, 버퍼 풀 5GB)에서 8분쯤 걸렸고, 느린 조회 3개는 건너뛰었습니다.

### 가상 원본으로 확인

같은 컬럼과 오염 유형(표기 차이, 섞인 단위, 중복, 개정 충돌 등)을 가진 **가상 원본**을 만들어, 원본 코드의 결과를 먼저 기록하고 정리한 코드(`47b7dea`)의 결과와 비교했습니다.

| 영역 | 비교한 것 | 결과 |
| --- | --- | --- |
| Python 명령 | 정상 입력과 망가뜨린 입력 38가지의 결과 파일, 화면 출력, 종료 코드 | 37가지는 같음. 1가지는 아래 설명 |
| 그래프 | PNG와 SVG 9개씩 | 파일이 바이트까지 같음 |
| 저장된 보고서와 문서 | 저장소에 올라 있던 HTML, 마크다운, SVG를 다시 생성 | 같음 |
| 발표 통계 | 원본 파일 11개의 화면 출력 | 같음 |
| SQL | MySQL 8.4.13에서 가상 원본 1,003행과 33,489행을 적재부터 내보내기까지 실행 | 85단계의 화면 출력이 같고, 내보낸 파일은 실행 시각과 스키마 이름만 다름 (느린 조회 3개는 1,003행으로만 비교) |

다른 1가지는 보고서를 만들 수 없는 입력을 넣었을 때의 오류 문구입니다. 이전에는 "하위 프로그램이 실패했다"고만 나왔고, 지금은 빠진 항목의 이름이 바로 나옵니다. 멈추는 곳과 이유는 같습니다.

### 자동 시험

코드를 올릴 때마다 [GitHub Actions](../.github/workflows/tests.yml)가 두 가지를 확인합니다.

- **Python 3.10과 3.12**: 규칙, 검사, 보고서, 그래프, 발표 통계가 기록해 둔 결과와 같은지 (93개)
- **MySQL 8.4**: 가상 원본을 85단계로 처리한 결과가 기록과 같은지, 그 결과가 Python 검사 482개와 원본 대조 13개를 통과하는지 (2개)

```bash
pip install -r requirements-test.txt
python -m pytest
```

그래프 시험에는 나눔고딕 같은 한글 글꼴이 필요합니다. MySQL이 연결되지 않으면 MySQL 시험 2개는 건너뜁니다.

시험이 실수를 찾는지도 확인했습니다. 단위 환산, 배상 배수, 기간 경계, 집계 순서, SQL 폴더 등 57곳에 일부러 실수를 넣었습니다. 처음에는 원본 대조처럼 정상 결과로만 시험하던 곳의 실수를 놓쳤습니다. 망가뜨린 결과로도 시험하도록 보강했고, 지금은 57가지를 모두 찾습니다.

### 확인하지 못한 것

- Windows와 MySQL Workbench에서는 실행하지 않았습니다. 확인한 환경은 Linux, Python 3.10과 3.12, MySQL 8.4.13입니다.
- 느린 조회 3개(25-2, 25-3, 30-4)는 실제 원본으로 실행하지 않았습니다.
- 발표 통계에 원래 쓴 정제 CSV는 받지 못해, 최종 결과의 조회용 테이블을 입력으로 썼습니다.

<a id="fixes"></a>
## 확인하다 찾아 고친 문제

모두 원본(`f16ad5d`)에도 있던 문제이고, 다른 데이터를 넣었을 때 나타납니다. 구조 변경과 섞지 않으려고 정리를 끝낸 뒤 문제마다 커밋을 나눠 고쳤습니다. 저장소에 올라 있는 결과 수치는 바뀌지 않습니다(실제 원본으로 확인).

| 어디 | 문제 | 고친 뒤 | 커밋 |
| --- | --- | --- | --- |
| 원본 대조 (`audit_bronze.py`) | 소수 여덟째 자리까지 저장한 검수시간을 넷째 자리로 반올림해 비교. 484초(8.06666667분)처럼 나누어떨어지지 않으면 맞는 값도 실패로 셈 | 컬럼 메타데이터에 적힌 자릿수로 비교 | `6402470` |
| 원본 진단 보고서 (`build_asis_report.py`) | 원본에 금액 결측 같은 오염이 한 건도 없으면 오류로 멈춤 | 0건으로 표시 | `c460b83` |
| 최종 검사 (`verify_final.py`) | 숫자 칸에 글자나 NULL이 있으면 오류로 멈춰 어느 칸이 잘못됐는지 남지 않음 | 그 칸을 실패로 세고 끝까지 검사 | `1a157bb` |
| SQL 65번 | 상대팀과 비교하는 문장에 정상·제외·격리 건수가 숫자로 적혀 있어, 다른 데이터로 실행해도 같은 문장이 나옴 | 테이블에서 센 건수로 문장을 만듦 | `68c4c70` |

**확인한 방법**: 문제마다 고치기 전 코드에서 실패하는 시험을 먼저 만들고, 고친 뒤 통과하는지 봤습니다. 그다음 위의 Python 비교를 다시 실행했습니다. 가상 원본 33,489행에서 검수시간 124건이 잘못 실패로 나오던 것이 0건이 됐고, 남은 차이는 이 표의 내용뿐입니다.

## 그대로 둔 것

- **정제 규칙과 판정 기준**: 팀이 정한 기준 그대로입니다.
- **SQL의 스키마 이름과 Windows 폴더**: 파일에는 그대로 있습니다. Workbench에서 이전처럼 하나씩 실행할 수 있습니다.
- **발표 통계 원본 11개**: 전달받은 기록이라 고치지 않았습니다.
- **[`evidence/package_manifest.json`](../evidence/package_manifest.json)**: 처음 업로드한 묶음(`f16ad5d`)의 파일 목록과 해시입니다. 옮기거나 고친 파일은 이 목록과 다릅니다.
- **SQL과 Python에 따로 구현한 단위·시각 해석**: 서로 독립적으로 계산해 비교하려는 것이라 하나로 합치지 않았습니다.

## 옛 파일과 새 위치

`src/`의 명령 파일은 이름이 같습니다. 안에 있던 코드는 아래로 옮겼습니다.

| 이전 파일 | 지금 위치 (`src/kream/`) |
| --- | --- |
| `profile_bronze.py` | `checks/bronze_profile.py`, `data/raw_files.py` |
| `profile_standard_gap.py` | `checks/standard_gap.py` |
| `audit_bronze.py` | `checks/source/`, `rules/` |
| `verify_final.py` | `checks/final/`, `rules/column_types.py`, `data/` |
| `verify_team_analysis.py` | `checks/team_metrics.py`, `checks/published_figures.py` |
| `verify_forecast.py` | `checks/forecast.py` |
| `verify_export_comparison.py` | `checks/export_comparison.py` |
| `check_docs.py` | `checks/documents.py` |
| `build_asis_report.py` | `reports/asis_page.py`, `reports/templates/` |
| `build_documents.py` | `reports/model_pages.py`, `reports/diagrams.py`, `reports/svg.py`, `reports/templates/` |
| `build_team_docs.py` | `reports/team_docs.py`, `reports/templates/` |
| `build_evidence_audit.py` | `reports/source_audit.py`, `reports/provided_images.py` |
| `render_readme_preview.py` | `reports/readme.py` |
| `evidence_csv.py` | `data/outfile.py` (명령이 아니라서 `src/`에서는 뺌) |
| `visualization/pipeline/src/make_charts.py` | `charts/` |
| `sql/repro/*.sql` | `sql/repro/단계별 폴더/`에 같은 이름 |

새로 더한 명령은 `src/run_sql.py`와 `src/presentation_stats.py`입니다.
