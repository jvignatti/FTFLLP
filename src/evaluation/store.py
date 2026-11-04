"""Evaluation writes go to eval_* tables only."""
from __future__ import annotations

import pandas as pd


def write_eval_matches(iter_id: str, matches: pd.DataFrame, asset_ids: dict[int, int]) -> None:
    from src.storage.postgis import connect
    with connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM eval_matches WHERE iter_id=%s", (iter_id,))
        for m in matches.itertuples():
            aid = asset_ids.get(int(m.asset_key)) if pd.notna(m.asset_key) else None
            cur.execute("INSERT INTO eval_matches (iter_id, split, stage, gt_id, asset_id, distance_m, outcome) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (iter_id, m.split, m.stage, m.gt_id, aid,
                         None if pd.isna(m.distance_m) else float(m.distance_m), m.outcome))
