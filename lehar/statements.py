"""Turns year 1 into what a lender would actually receive: bank entries and monthly GST sales.

Field names follow the Account Aggregator deposit schema (type, mode, amount, currentBalance, narration). The secret
reason for an entry is dropped here: the lender must work it out from the narration and the other party."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lehar.world import YEAR, World, live, sales, season

# secret reason -> type, mode, narration, which other party
LOOKS = {"sale": ("CREDIT", "UPI", "UPI SETTLEMENT", 0), "cash": ("CREDIT", "CASH", "CASH DEPOSIT", 0), "buyer": ("CREDIT", "FT", "NEFT CR", 1),
         "supplier": ("DEBIT", "FT", "NEFT DR SUPPLIER", 2), "rent": ("DEBIT", "FT", "RENT", 3), "wages": ("DEBIT", "FT", "SALARY", 0),
         "emi": ("DEBIT", "OTHERS", "NACH EMI", 4), "bounce": ("DEBIT", "OTHERS", "RETURN CHARGES INSUFFICIENT FUNDS", 0),
         "family": ("DEBIT", "UPI", "UPI SELF", 0), "ring_in": ("CREDIT", "FT", "NEFT CR", 5), "ring_out": ("DEBIT", "FT", "NEFT DR", 5),
         "friend_in": ("CREDIT", "FT", "NEFT CR", 6), "friend_out": ("DEBIT", "FT", "NEFT DR", 6)}
KINDS = list(LOOKS)


def year_one(w: World):
    """Lives through year 1 and returns (closing cash, bank entries, GST sales)."""
    rows = []

    def record(day, kind, amount, balance):
        who = np.flatnonzero(amount > 1)
        if len(who):
            shown = np.full(len(who), 590.0) if kind == "bounce" else amount[who]
            rows.append((who.astype("i4"), np.full(len(who), day, "i2"), np.full(len(who), KINDS.index(kind), "i1"), shown, balance[who]))
    end = live(w, 0, YEAR, record=record)
    biz, day, kind, amount, balance = (np.concatenate(c) for c in zip(*rows))
    bank = pd.DataFrame({"biz": biz, "n": np.arange(len(biz)), "day": day, "amount": amount.round(2), "balance": balance.round(2)})
    for i, name in enumerate(("type", "mode", "narration")):
        options = sorted({v[i] for v in LOOKS.values()})
        bank[name] = pd.Categorical.from_codes(np.array([options.index(LOOKS[k][i]) for k in KINDS])[kind], options)
    bank["party"] = np.array([LOOKS[k][3] for k in KINDS])[kind]
    return end["cash"], bank, gst(w)


def gst(w: World) -> pd.DataFrame:
    """Sales reported each month for 24 months: the year before the statement, then the statement year."""
    b = w.b
    r = np.random.default_rng(int(w.luck["spread"][0, 0] * 1e9))
    this = sales(w)[:, :12]
    shape = season(w)[:, :12]
    before = b["base"][:, None] * shape * (1 + b["growth"])[:, None] ** ((np.arange(12) - 23.5) / 12) * np.exp(r.normal(0, 1, shape.shape) * b["wobble"][:, None] * .8)
    share = (1 - b["buyer"]) * (b["banked"] + (1 - b["banked"]) * b["under"]) + b["buyer"]
    both = np.concatenate([before, this], 1) * share[:, None]
    return pd.DataFrame({"biz": np.repeat(np.arange(w.n), 24), "month": np.tile(np.arange(-12, 12), w.n), "sales": both.ravel().round(0)})
