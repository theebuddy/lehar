"""A small made-up economy. Every business lives through 24 months, one day at a time.

Year 1 becomes its bank statement. Year 2 is the future, played forward with a loan. A business defaults only
because its bank balance could not cover the instalments, never because a formula said "risky". All luck is drawn
once, so the same business can be replayed with a different loan and everything else unchanged."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DAYS, YEAR = 720, 360          # 24 months of 30 days, which keeps the calendar simple
FEE = 590                      # what a bank charges for a returned payment (Rs 500 + GST), an assumption
RATE = 0.24                    # yearly interest on the loan, an assumption
# How sales move through the year, January to December. 1.0 is an average month.
SECTORS = {
    "Grocery shop":      [1.0, 1.0, 1.0, 1.0, 1.0, .97, .97, 1.0, 1.0, 1.06, 1.05, .98],
    "Medical shop":      [1.03, .98, .97, .96, .97, 1.0, 1.08, 1.08, 1.04, .97, .95, 1.0],
    "Auto parts":        [1.0, 1.0, 1.05, 1.0, .98, .95, .92, .95, 1.0, 1.1, 1.07, 1.0],
    "Restaurant":        [1.05, .98, .97, .98, 1.0, .92, .88, .92, .97, 1.12, 1.1, 1.12],
    "Garment shop":      [.85, .8, .9, .95, .9, .75, .7, .95, 1.1, 1.65, 1.5, .95],
    "Sweet shop":        [.85, .8, 1.15, .8, .75, .7, .75, 1.25, 1.15, 1.75, 1.35, .7],
    "Cooler and AC repair": [.35, .55, 1.15, 1.9, 2.15, 1.75, 1.05, .8, .75, .65, .5, .4],
    "School supplies":   [.6, .65, 1.25, 1.9, 1.5, 2.1, 1.2, .75, .6, .5, .5, .45],
    "Farm supplies":     [.6, .6, .6, .5, .9, 2.0, 1.9, 1.2, .8, 1.25, 1.1, .55],
    "Building materials": [1.25, 1.25, 1.3, 1.2, 1.15, .8, .5, .5, .65, 1.0, 1.2, 1.2],
}
SHAPE = {k: np.array(v) / np.mean(v) for k, v in SECTORS.items()}
SEASONAL = {k for k, v in SHAPE.items() if v.min() < .72}


@dataclass
class World:
    n: int
    b: dict[str, np.ndarray]        # what is true about each business, including things a lender can't see
    luck: dict[str, np.ndarray]     # every random draw
    start: np.ndarray               # calendar month (0-11) in which year 1 begins
    late: int = 0                   # months by which every season arrives late in year 2

    def month(self, day):
        """Calendar month of a day, for every business."""
        return (self.start + day // 30) % 12


def make(n: int, seed: int, economy: float = 1.0, late: int = 0) -> World:
    """`economy` below 1 makes year 2 weaker for everybody. `late` delays its seasons, like a late monsoon."""
    r = np.random.default_rng(seed)
    names = list(SECTORS)
    sector = r.choice(len(names), n, p=[.16, .10, .10, .11, .12, .08, .08, .08, .09, .08])
    skill = r.normal(0, 1, n)                                             # hidden: how well it is run
    base = np.exp(r.normal(np.log(420_000), .6, n)).clip(90_000, 3_000_000)
    margin = (r.normal(.30, .045, n) + .012 * skill).clip(.16, .46)       # kept from each rupee of sales, before fixed costs
    fixed = (margin * r.uniform(.42, .68, n) - .006 * skill).clip(.05, .35)   # rent, salaries, power: share of average sales
    draw = (margin - fixed) * r.uniform(.30, .65, n)                      # what the family lives on
    b = dict(sector=sector, skill=skill, base=base, margin=margin, fixed=fixed, draw=draw,
             growth=(r.normal(.05, .16, n) + .03 * skill).clip(-.5, .7),  # sales growth a year
             wobble=np.exp(r.normal(np.log(.16), .45, n) - .12 * skill),  # month-to-month surprise in sales
             buffer=np.exp(r.normal(np.log(.55), .7, n) + .18 * skill).clip(.05, 4),  # spare cash it likes to keep, in months of costs
             banked=r.beta(5, 2, n) * .8 + .2,                            # share of shop sales paid by UPI or card; the rest is cash
             buyer=np.where(r.random(n) < .35, r.uniform(.2, .7, n), 0),  # share bought by one big customer
             old_emi=np.where(r.random(n) < .4, r.uniform(.05, .45, n), 0),   # existing instalment, share of average surplus
             family=np.where(r.random(n) < .35, r.uniform(.2, 2.0, n), 0),    # hidden: help from family, in months of surplus
             saver=r.beta(2, 2, n),                                       # hidden: how much of a good month it saves for a bad one
             returns=np.exp(r.normal(np.log(.026), .5, n) + .10 * skill).clip(0, .09),   # hidden: monthly profit per rupee borrowed
             age=np.round(np.exp(r.normal(np.log(6), .6, n)).clip(1, 40), 1),
             under=r.beta(4, 2, n))                                       # share of its cash sales it reports for GST
    b["surplus"] = (margin - fixed - draw) * base                         # an average month's money left over
    b["old_emi"] = b["old_emi"] * b["surplus"]
    weak = (b["growth"] < -.08) | (b["buffer"] < .3)
    b["dress"] = np.where(r.random(n) < np.where(weak, .13, .02), r.uniform(.25, .9, n), 0)   # circular deposits before applying
    b["friend"] = np.where(r.random(n) < .12, r.uniform(.1, .5, n), 0)    # innocent look-alike: one short loan from a friend
    b["asked"] = (np.exp(r.normal(np.log(.55), .6, n)) * base).clip(50_000, 4_000_000).round(-4)
    steps = r.normal(0, 1, (n, 24))
    drift = np.zeros((n, 24))
    for m in range(1, 24):
        drift[:, m] = .75 * drift[:, m - 1] + steps[:, m]
    hit = r.random((n, 24)) < .024                                        # illness, fire, a road closed for months
    shock = np.ones((n, 24))
    for back, size in enumerate((.35, .5, .75)):
        shock[:, back:] *= np.where(hit[:, :24 - back], size, 1)
    luck = dict(monthly=np.exp(drift * b["wobble"][:, None] * .66 - .5 * (b["wobble"][:, None]) ** 2) * shock,
                daily=np.exp(r.normal(-.045, .3, (n, DAYS))).astype("f4"), late=r.choice([0, 0, 0, 1, 1, 2], (n, 24)),
                economy=np.concatenate([np.ones(12), np.full(12, economy)]), spread=r.random((n, 8)))
    return World(n, b, luck, r.integers(0, 12, n), late)


def season(w: World) -> np.ndarray:
    """The normal shape of each business's 24 months, before any luck."""
    table = np.array(list(SHAPE.values()))
    months = (w.start[:, None] + np.arange(24) - np.where(np.arange(24) >= 12, w.late, 0)) % 12
    return table[w.b["sector"][:, None], months]


def sales(w: World) -> np.ndarray:
    """True monthly sales, business by month."""
    grow = (1 + w.b["growth"])[:, None] ** ((np.arange(24) - 11.5) / 12)
    return w.b["base"][:, None] * season(w) * grow * w.luck["monthly"] * w.luck["economy"]


def live(w: World, first=0, last=DAYS, cash=None, loan=None, plan=None, record=None):
    """Lives through the days. `loan` is money received on the first day; `plan` is 12 instalments, one on day 5 of each month.
    Returns the closing cash, and what was paid and missed. `record(day, kind, amount, balance)` sees every bank entry."""
    b, n = w.b, w.n
    monthly = sales(w)
    costs = (b["fixed"] + b["draw"]) * b["base"]
    keep = b["buffer"] * costs
    cash = keep.copy() if cash is None else cash.copy()
    owed_buyer = np.zeros((n, 28))
    seen = lambda *a: record(*a) if record else None
    loan = np.zeros(n) if loan is None else loan
    paid, due, arrears, worst = np.zeros((n, 12)), np.zeros(n), np.zeros(n), np.zeros(n, int)
    family = b["family"] * b["surplus"]
    behind, till, track = np.zeros(n, int), np.zeros(n), np.zeros((n, 24))
    for day in range(first, last):
        m, d = day // 30, day % 30
        sold = monthly[:, m] / 26 * w.luck["daily"][:, day] * (day % 7 != 6) * 1.01
        big = sold * b["buyer"]
        owed_buyer[np.arange(n), np.minimum(m + 1 + w.luck["late"][:, m], 27)] += big
        counter = (sold - big) * b["banked"]
        cash += counter
        seen(day, "sale", counter, cash)
        till += (sold - big) * (1 - b["banked"])
        if d % 7 == 1:
            cash += till
            seen(day, "cash", till, cash)
            till = np.zeros(n)
        if d == 9:
            got = owed_buyer[:, m]
            cash += got
            seen(day, "buyer", got, cash)
        # borrowed money buys stock or a machine, which then earns a little each month
        if plan is not None and d == 24:
            cash += loan * b["returns"]
        # money out
        if d % 7 == 2:
            need = (1 - b["margin"]) * monthly[:, m] * 7 / 30
            pay = np.minimum(need, np.maximum(cash - .02 * costs, 0))
            cash -= pay
            seen(day, "supplier", pay, cash)
        if d == 1:
            rent = .35 * b["fixed"] * b["base"]
            cash = pay_or_bounce(cash, rent, day, "rent", seen)
        if d == 3:
            wages = .65 * b["fixed"] * b["base"]
            pay = np.minimum(wages, np.maximum(cash, 0))
            cash -= pay
            seen(day, "wages", pay, cash)
        if d == 5:
            cash = pay_or_bounce(cash, b["old_emi"], day, "emi", seen)
            if plan is not None:
                k = (day - first) // 30
                due = arrears + plan[:, k]
                help_ = np.minimum(np.maximum(due - cash, 0), family)
                help_ = np.where(help_ + cash >= due, help_, 0)      # family helps only if it solves the problem
                family, cash = family - help_, cash + help_
                pay = np.where(cash >= due, due, np.where(cash >= plan[:, k], np.floor(cash / np.maximum(plan[:, k], 1)) * plan[:, k], 0))
                pay = np.minimum(pay, due)
                cash = cash - pay
                paid[:, k] = pay
                arrears = due - pay
                behind = np.where(arrears > 1, behind + 1, 0)
                worst = np.maximum(worst, behind)
        if d % 7 == 4:
            want = b["draw"] * b["base"] * 7 / 30
            pay = np.minimum(want, np.maximum(cash - .05 * costs, .25 * np.minimum(want, np.maximum(cash, 0))))
            cash -= pay
            seen(day, "family", pay, cash)
        if d == 27:                       # a good month: the owner takes out whatever is above the usual cushion
            extra = np.maximum(cash - keep - costs, 0) * (1 - b["saver"])
            cash -= extra
            seen(day, "family", extra, cash)
        if record is not None:            # circular money: in from a friendly firm, out again two days later, to look busy
            ring = b["dress"] * b["base"] / 4 * (m >= 9)
            if d % 7 == 0:
                cash += ring
                seen(day, "ring_in", ring, cash)
            if d % 7 == 2:
                back = np.minimum(ring, cash)
                cash -= back
                seen(day, "ring_out", back, cash)
            if day == 310:
                cash += b["friend"] * b["base"]
                seen(day, "friend_in", b["friend"] * b["base"], cash)
            if day == 313:
                back = np.minimum(b["friend"] * b["base"], cash)
                cash -= back
                seen(day, "friend_out", back, cash)
        if d == 5:
            track[:, m] = cash
    return dict(cash=cash, paid=paid, arrears=arrears, behind=behind, worst=worst, track=track)


def pay_or_bounce(cash, amount, day, kind, seen):
    """A fixed payment either clears in full or is returned with a fee."""
    ok = cash >= amount
    after = np.where(ok, cash - amount, np.maximum(cash - FEE, 0))
    seen(day, kind, np.where(ok, amount, 0), after)
    seen(day, "bounce", np.where(ok | (amount <= 0), 0, amount), after)
    return after


def outcome(w: World, cash: np.ndarray, loan: np.ndarray, plan: np.ndarray) -> dict[str, np.ndarray]:
    """Plays year 2 with this loan. Default means an instalment was unpaid for three due dates running (about 90 days),
    or money was still owed at the end."""
    end = live(w, YEAR, DAYS, cash, loan, plan)
    bad = (end["worst"] >= 3) | (end["arrears"] > .05 * loan)
    return dict(default=bad & (loan > 0), paid=end["paid"], cash=end["track"][:, 12:])
