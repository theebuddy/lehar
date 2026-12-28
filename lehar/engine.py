"""The credit policy: how much to lend, on which plan, and why."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from lehar.loan import cash_path, equal_plan, has_season, if_late, shaped_plan
from lehar.model import LOOPS, inputs
from lehar.my_rule import my_rule

STEPS = np.arange(1.0, .19, -.05).round(2)      # offers tried, as a share of what was asked
SMALLEST_SHARE, SMALLEST_LOAN = .3, 50_000      # below this an offer isn't useful, so it is a "no"


@dataclass
class Offer:
    loan: np.ndarray       # 0 when nothing is offered
    plan: np.ndarray
    shaped: np.ndarray
    risk: np.ndarray
    refer: np.ndarray      # a person must look first


def needs_person(f) -> np.ndarray:
    """Money going round in circles, or GST sales far below bank sales. Never decided by the model alone."""
    return ((f.circular_times >= LOOPS) & (f.circular_share > .05) | (f.gst_to_bank < .6) | my_rule(f)).to_numpy()


def risk(model, f, grid, left, loan, plan) -> np.ndarray:
    return model.predict_proba(inputs(f, grid, left, loan, plan))[:, 1]


class Menu:
    """Every offer we could make each applicant, scored once. `choose` then picks one for any cut-off."""
    def __init__(self, model, f, grid, left, asked):
        self.asked, self.refer = np.asarray(asked, float), needs_person(f)
        outgo = (f.avg_costs + f.family_need).to_numpy()
        self.season = has_season(grid)
        self.rows = []
        for step in STEPS[STEPS >= SMALLEST_SHARE]:
            loan = np.floor(self.asked * step / 5000) * 5000
            row = dict(step=step, loan=loan, ok=~self.refer & (loan >= SMALLEST_LOAN))
            safe = np.maximum(loan, 1)
            for name, plan in (("equal", equal_plan(safe)), ("shaped", shaped_plan(safe, left))):
                row[name] = dict(plan=plan, risk=risk(model, f, grid, left, safe, plan), late=cash_path(f, if_late(left), plan).min(1) / outgo, low=cash_path(f, left, plan).min(1) / outgo)
            self.rows.append(row)

    def choose(self, cutoff, shapes=("equal", "shaped"), spare=0.0, survive_late=True) -> Offer:
        """The largest loan, up to what was asked, whose risk stays under the cut-off and whose forecast cash never falls
        below `spare` months of costs. Only a business with a real weak season is offered a shaped plan,
        and only if the plan would survive that season starting two months late."""
        n = len(self.asked)
        out = Offer(np.zeros(n), np.zeros((n, 12)), np.zeros(n, bool), np.full(n, np.nan), self.refer)
        open_ = np.ones(n, bool)
        for row in self.rows:
            fits = {k: open_ & row["ok"] & (row[k]["risk"] <= cutoff) & ((spare is None) | (row[k]["low"] >= (spare or 0))) for k in shapes}
            equal, shaped = fits.get("equal", np.zeros(n, bool)), fits.get("shaped", np.zeros(n, bool))
            shaped = shaped & self.season
            if survive_late:
                shaped = shaped & (row["shaped"]["late"] >= 0)
            better = shaped & (~equal | (row["shaped"]["risk"] < row["equal"]["risk"]))
            for name, take in (("shaped", better), ("equal", equal & ~better)):
                out.loan[take], out.plan[take], out.risk[take], out.shaped[take] = row["loan"][take], row[name]["plan"][take], row[name]["risk"][take], name == "shaped"
            open_ &= ~(equal | shaped)
        return out


def simple_rule(f, grid, left, asked, most, cover, weakest, returns=2) -> np.ndarray:
    """The competitor: limits set by turnover and average surplus, like a checklist. Its three limits are tuned as carefully as the model's cut-off."""
    loan = np.minimum(asked, most * f.avg_sales.to_numpy())
    room = np.maximum(left.mean(1), 0) / cover
    loan = np.minimum(loan, room / equal_plan(np.ones(1))[0, 0])
    loan = np.floor(loan / 5000) * 5000
    steady = grid["sales"].min(1) >= weakest * grid["sales"].mean(1)
    fine = ~needs_person(f) & (f.returns_6m <= returns).to_numpy() & steady & (loan >= SMALLEST_LOAN) & (loan >= SMALLEST_SHARE * asked)
    return np.where(fine, loan, 0)
