from pathlib import Path

import pandas as pd

from cb_qmt_ai.data.repository import DataRepository


def test_repository_writes_and_reads_csv(tmp_path: Path) -> None:
    repository = DataRepository(tmp_path)
    frame = pd.DataFrame([{"symbol": "110001", "close": 101.2}])

    repository.write_csv("processed/sample.csv", frame)
    loaded = repository.read_csv("processed/sample.csv")

    assert loaded.to_dict("records") == [{"symbol": "110001", "close": 101.2}]
