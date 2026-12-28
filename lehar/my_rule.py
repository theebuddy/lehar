"""Your own rule. A business that matches it goes to a person, never straight to a loan.

`f` is a table with one row per business. Its columns are listed at the end of features.sql, for example
buyer_share, growth, low_days, cash_share and returns_12m. Return True for the rows a person should look at.
Chapter 16 of the course shows how to write one and test it."""
import pandas as pd

WHY = "Write here, in one sentence, why a person should look at this business."


def my_rule(f) -> pd.Series:
    return pd.Series(False, index=f.index)
