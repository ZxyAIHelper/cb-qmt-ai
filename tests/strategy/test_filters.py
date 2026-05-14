import pandas as pd

from cb_qmt_ai.strategy.filters import apply_basic_filters


def test_apply_basic_filters_removes_redeem_and_illiquid_rows() -> None:
    frame = pd.DataFrame(
        [
            {"symbol": "110001", "amount": 5_000_000, "redeem_status": "正常"},
            {"symbol": "110002", "amount": 100_000, "redeem_status": "正常"},
            {"symbol": "110003", "amount": 5_000_000, "redeem_status": "强赎提示"},
        ]
    )

    result = apply_basic_filters(frame, min_amount=1_000_000)

    assert result["symbol"].tolist() == ["110001"]
