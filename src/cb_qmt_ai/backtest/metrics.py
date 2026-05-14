from __future__ import annotations

import pandas as pd


def total_return(equity_curve: pd.DataFrame) -> float:
    start = float(equity_curve["equity"].iloc[0])
    end = float(equity_curve["equity"].iloc[-1])
    return (end - start) / start if start else 0.0

