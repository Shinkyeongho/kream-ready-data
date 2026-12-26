"""정리한 발표 통계가 보관한 원본 파일의 화면 출력과 같은지 확인한다."""
import runpy

import pandas as pd
import pytest

from kream.data.export import Export
from kream.presentation.data import PresentationData
from kream.presentation.statistics import STATISTICS
from kream.settings import REPOSITORY

ORIGINALS = REPOSITORY.root / "analysis/pandas_presentation/original"


@pytest.fixture(scope="module")
def joined(published_sample, catalog, tmp_path_factory) -> pd.DataFrame:
    """발표 수치와 합계가 같은 가상 행. 원본이 요구하는 상품명, 사번, 직급을 붙인다."""
    with Export(published_sample, catalog) as export:
        frame = export.read("silver_inspection_join_ready").sample(40_000, random_state=1).reset_index(drop=True)
    positions = ["주니어검수원", "일반검수원", "선임검수원", "책임감정사", "수석감정사", "파트장", "팀장"]
    frame["ITEM_NM"] = "상품 " + frame["ITEM_STD_CODE"]
    frame["INSPECTOR_EMP_NO"] = [f"KRM{number * 7 % 2_960:06d}" for number in range(len(frame))]
    frame["INSPECTOR_POSITION_NM"] = [positions[number * 7 % 2_960 % len(positions)] for number in range(len(frame))]
    # 재검수한 검수의 이전 개정을 더해야 최신 상태와 작업량이 달라진다.
    earlier = frame[frame["REV_NO"] == "2"].head(500).assign(REV_NO="1", INSP_RESULT="PASS")
    path = tmp_path_factory.mktemp("joined") / "joined.csv"
    pd.concat([frame, earlier]).to_csv(path, index=False)
    return pd.read_csv(path, low_memory=False)


@pytest.mark.parametrize("number", STATISTICS)
def test_statistic_prints_the_same_as_the_original(number, joined, monkeypatch, capsys):
    monkeypatch.setattr(pd, "read_csv", lambda *args, **options: joined.copy())
    runpy.run_path(str(next(ORIGINALS.glob(f"{number}_*.py"))))
    expected = capsys.readouterr().out
    for result in STATISTICS[number].compute(PresentationData(joined)):
        print(result)
    assert capsys.readouterr().out == expected
