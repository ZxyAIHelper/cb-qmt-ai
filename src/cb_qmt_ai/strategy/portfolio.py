from __future__ import annotations

import pandas as pd

from cb_qmt_ai.strategy.scoring import score_candidates


def select_portfolio(frame: pd.DataFrame, top_n: int) -> pd.DataFrame:
    scored = score_candidates(frame)
    return scored.sort_values("score").head(top_n).reset_index(drop=True)

