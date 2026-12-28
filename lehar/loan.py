"""Instalment plans, and what a loan would do to a business's cash month by month."""
from __future__ import annotations

import numpy as np

from lehar.world import RATE

MONTHLY = RATE / 12
PRESENT = (1 + MONTHLY) ** -np.arange(1, 13)     # what a rupee paid in month 1..12 is worth today
CAREFUL = .10                                    # expect 10% less profit on goods than last year
REAL_SEASON = .30                               # the weakest three months must be this far below average to count as a season
LEAST, MOST = .3, 2.2                            # a shaped instalment stays between 30% and 220% of the average


def forecast(f, grid) -> np.ndarray:
    """Money left each month next year: same calendar month last year, moved by GST growth, then made careful."""
    grow = 1 + np.clip(f.growth.to_numpy(), -.4, .15)
    earned = (grid["sales"] - grid["goods"]) * (grow * (1 - CAREFUL))[:, None]
    return earned - (grid["costs"] - grid["goods"]) - f.family_need.to_numpy()[:, None]


def has_season(grid) -> np.ndarray:
    """True when the weakest three months bring in at least 30% less than usual, and the same three months were also weak
    the year before. One bad quarter is not a season."""
    def three(x):
        return np.stack([x[:, [k, (k + 1) % 12, (k + 2) % 12]].mean(1) for k in range(12)], 1) / x.mean(1, keepdims=True)
    now, before = three(grid["sales"]), three(grid["gst"][:, :12])
    weakest = now.argmin(1)
    return (now.min(1) <= 1 - REAL_SEASON) & (before[np.arange(len(now)), weakest] <= 1 - REAL_SEASON * 2 / 3)


def equal_plan(loan) -> np.ndarray:
    return np.repeat((loan / PRESENT.sum())[:, None], 12, axis=1)


def fit_weights(left) -> np.ndarray:
    """How a year of instalments should be spread so it follows the money. Averages 1."""
    weight = np.clip(left / np.maximum(left.mean(1, keepdims=True), 1), LEAST, MOST)
    return weight / weight.mean(1, keepdims=True)


def shaped_plan(loan, left) -> np.ndarray:
    """Pays more in strong months and less in weak ones. Costs the same in today's money as equal instalments."""
    weight = fit_weights(left)
    return weight * (loan / (weight * PRESENT).sum(1))[:, None]


def cash_path(f, left, plan) -> np.ndarray:
    """Expected cash just after each instalment, counting only money earned in earlier months."""
    before = np.concatenate([np.zeros((len(left), 1)), np.cumsum(left, 1)[:, :-1]], 1)
    return f.usual_balance.to_numpy()[:, None] + before - np.cumsum(plan, 1)


def if_late(left, months=2) -> np.ndarray:
    """The same year with every strong spell starting `months` late. It counts only the loss: money that arrives later
    than planned is not relied on, because last season's extra has often been spent already."""
    return np.minimum(left, np.roll(left, months, axis=1))


def balance_owed(loan, plan) -> np.ndarray:
    """Principal still owed at the start of each month."""
    owed, out = loan.astype(float).copy(), []
    for k in range(12):
        out.append(owed.copy())
        owed = np.maximum(owed * (1 + MONTHLY) - plan[:, k], 0)
    return np.array(out).T
