"""Runs features.sql and returns one row per business, plus each business's 12 months."""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

SQL = (Path(__file__).parent / "features.sql").read_text("utf-8")


def measure(bank: pd.DataFrame, gst: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    with duckdb.connect() as con:
        con.register("bank", bank)
        con.register("gst", gst)
        con.execute(SQL)
        # The database adds in parallel, so the last tiny digits can change from run to run. Rounding makes results repeatable.
        f = con.sql("FROM features").df().round(6)
        m = con.sql("FROM months ORDER BY biz, month").df().round(4)
    ids = f.biz.to_numpy()
    where = np.searchsorted(ids, m.biz)
    grid = {}
    for name in ("sales", "costs", "goods"):
        grid[name] = np.zeros((len(ids), 12))
        grid[name][where, m.month] = m[name]
    grid["gst"] = gst.sort_values(["biz", "month"]).sales.to_numpy(float).reshape(len(ids), 24)
    return f, grid
