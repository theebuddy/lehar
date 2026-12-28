"""Trains, chooses settings on one set of businesses, and scores once on another.

  python -m lehar.evaluate              the main run
  python -m lehar.evaluate --repeat 5   five fresh economies, to see how much luck is in the numbers"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from lehar import engine, loan as L, model as M, world as W
from lehar.measure import measure
from lehar.statements import year_one

ROOT = Path(__file__).parent.parent
FUNDING, RUNNING, FIXED, RECOVERED = .11, .02, 2500, .10    # assumptions: cost of money, cost per loan, share of a bad debt got back
CUTOFFS = np.arange(.04, .41, .02).round(2)


class Group:
    """One set of applicants: what the lender sees, plus the hidden future used only for scoring."""
    def __init__(self, n, seed, economy=1.0, late=0):
        self.w = W.make(n, seed, economy, late)
        self.cash, self.bank, self.gst = year_one(self.w)
        self.f, self.grid = measure(self.bank, self.gst)
        self.left, self.asked = L.forecast(self.f, self.grid), self.w.b["asked"]
        self.seasonal = np.isin(np.array(list(W.SECTORS))[self.w.b["sector"]], list(W.SEASONAL))

    def pilot(self, seed):
        """Lends to everybody, with random amounts and plans, so the model can learn from good and bad loans alike."""
        r = np.random.default_rng(seed)
        amount = np.maximum(self.asked * r.uniform(.3, 1.3, self.w.n), 25_000)
        plan = np.where(r.random((self.w.n, 1)) < .5, L.shaped_plan(amount, self.left), L.equal_plan(amount))
        return M.inputs(self.f, self.grid, self.left, amount, plan), W.outcome(self.w, self.cash, amount, plan)["default"]

    def money(self, loan, plan):
        """Plays the loans forward. Returns the profit on each one and which defaulted."""
        end = W.outcome(self.w, self.cash, loan, plan)
        made, bad = loan > 0, end["default"]
        paid = end["paid"].sum(1)
        cost = L.balance_owed(loan, plan).sum(1) * FUNDING / 12 + (RUNNING * loan + FIXED) * made
        back = np.where(bad, RECOVERED * np.maximum(loan - paid, 0), 0)
        profit = paid + back - loan - cost
        return profit, bad

    def result(self, loan, plan) -> dict:
        """What really happens if these loans are made. `sound` means it could have repaid half of what it asked for."""
        profit, bad = self.money(loan, plan)
        made = loan > 0
        could = W.outcome(self.w, self.cash, np.maximum(self.asked * .5, 50_000), L.equal_plan(np.maximum(self.asked * .5, 50_000)))["default"]
        def part(who):
            k = made & who
            return dict(applicants=int(who.sum()), loans=int(k.sum()), lent=float(loan[who].sum()), profit=float(profit[who].sum()),
                        defaults=int(bad[k].sum()), default_pct=round(100 * bad[k].mean(), 1) if k.any() else 0.0,
                        sound_served_pct=round(100 * (made & ~could & who).sum() / max(1, (~could & who).sum()), 1))
        return dict(everyone=part(np.ones(len(loan), bool)), seasonal=part(self.seasonal), steady=part(~self.seasonal))


def policies(model, g: Group, cut: dict, rule: tuple):
    """Every method, given the same applicants."""
    menu = engine.Menu(model, g.f, g.grid, g.left, g.asked)
    simple = engine.simple_rule(g.f, g.grid, g.left, g.asked, *rule)
    equal, both, bold = menu.choose(cut["equal"], ("equal",)), menu.choose(cut["both"]), menu.choose(cut["both"], survive_late=False)
    return {"Simple rules": (simple, L.equal_plan(simple)), "Model, equal instalments": (equal.loan, equal.plan), "Model, seasonal plans too": (both.loan, both.plan),
            "Seasonal plans, no late-season check": (bold.loan, bold.plan)}


def same_loan(model, g: Group, cutoff) -> dict:
    """The cleanest test: the same business, the same loan, the same luck, and only the shape of the instalments changes."""
    o = engine.Menu(model, g.f, g.grid, g.left, g.asked).choose(cutoff)
    who = o.shaped & (o.loan > 0)
    shaped = W.outcome(g.w, g.cash, o.loan, o.plan)["default"]
    equal = W.outcome(g.w, g.cash, o.loan, L.equal_plan(o.loan))["default"]
    saver = g.w.b["saver"]
    part = lambda k: dict(loans=int(k.sum()), equal_pct=round(100 * float(equal[k].mean()), 1), shaped_pct=round(100 * float(shaped[k].mean()), 1),
                          helped=int((equal & ~shaped & k).sum()), hurt=int((~equal & shaped & k).sum()))
    return dict(all=part(who), spenders=part(who & (saver < .35)), savers=part(who & (saver > .65)))


def best(tries):
    return max(tries, key=lambda t: t[1])


def prudent(tries):
    """The lowest cut-off that still earns 97% of the best profit. The profit curve is flat near its top, so the last few
    points of risk earn almost nothing in a normal year and cost a lot in a bad one."""
    enough = .97 * best(tries)[1]
    return min(t for t in tries if t[1] >= enough)


def run(seed=10, size=(8000, 4000, 6000)):
    train, valid = Group(size[0], seed * 10 + 1), Group(size[1], seed * 10 + 2)
    X, y = train.pilot(seed)
    Xv, yv = valid.pilot(seed + 50)
    models, scores = M.candidates(seed), {}
    for name, m in models.items():
        m.fit(X, y)
        scores[name] = M.quality(yv, m.predict_proba(Xv)[:, 1])
    card = models["Scorecard"]
    profit = lambda loan, plan: float(valid.money(loan, plan)[0].sum())
    # Every setting below is chosen on the validation businesses, for all methods alike.
    rule = best([((most, cover, weak), profit(l := engine.simple_rule(valid.f, valid.grid, valid.left, valid.asked, most, cover, weak), L.equal_plan(l)))
                 for most in (.3, .5, .8, 1.2, 2.4) for cover in (.8, 1.2, 1.6, 2.2) for weak in (0, .3, .5, .7)])[0]
    menu = engine.Menu(card, valid.f, valid.grid, valid.left, valid.asked)
    def tries(shapes, spare=0.0):
        offers = [(float(c), menu.choose(c, shapes, spare)) for c in CUTOFFS]
        return [(c, profit(o.loan, o.plan), int((o.loan > 0).sum())) for c, o in offers]
    equal, both = tries(("equal",)), tries(("equal", "shaped"))
    cut = {"equal": prudent(equal)[0], "both": prudent(both)[0]}
    # The rule "forecast cash may never run out" is a promise to the borrower, not a profit setting. This is what it costs.
    promise = round(100 * (1 - best(both)[1] / best(tries(("equal", "shaped"), None))[1]), 1)
    late_year = Group(size[2], seed * 10 + 3, late=2)
    test, bad_year = Group(size[2], seed * 10 + 3), Group(size[2], seed * 10 + 3, economy=.88)
    Xt, yt = test.pilot(seed + 70)
    late = {f"{k} month{'s' * (k > 1)} late": same_loan(card, Group(size[2], seed * 10 + 3, late=k), cut["both"])["all"] for k in (1, 2, 3)}
    out = dict(seed=seed, sizes=size, pilot_default_pct=round(100 * float(y.mean()), 1), validation=scores,
               test_quality={k: M.quality(yt, m.predict_proba(Xt)[:, 1]) for k, m in models.items()},
               weights=dict(zip(M.COLUMNS, np.round(card.w[1:], 3).tolist())), rule=rule, cutoffs=cut, most_profitable={"equal": best(equal)[0], "both": best(both)[0]}, promise_cost_pct=promise,
               curve=[dict(cutoff=a[0], equal=a[1], seasonal=b[1], loans_equal=a[2], loans_seasonal=b[2]) for a, b in zip(equal, both)],
               test={k: test.result(*v) for k, v in policies(card, test, cut, rule).items()},
               late_season=late,
               same_loan=dict(normal=same_loan(card, test, cut["both"]), bad_year=same_loan(card, bad_year, cut["both"])),
               late_year={k: late_year.result(*v) for k, v in policies(card, late_year, cut, rule).items()},
               bad_year={k: bad_year.result(*v) for k, v in policies(card, bad_year, cut, rule).items()})
    return out, card


def show(out):
    print(f"seed {out['seed']}: pilot default {out['pilot_default_pct']}%, rule {out['rule']}, cut-offs {out['cutoffs']}, promise costs {out['promise_cost_pct']}%")
    print("  AUC on test:", {k: v["auc"] for k, v in out["test_quality"].items()}, "same loan", out["same_loan"]["normal"]["all"], "bad year", out["same_loan"]["bad_year"]["all"])
    print("  late season:", out["late_season"])
    for when in ("test", "bad_year", "late_year"):
        for name, r in out[when].items():
            e, s = r["everyone"], r["seasonal"]
            print(f"  {when:8} {name:37} loans {e['loans']:4}  lent {e['lent']/1e7:5.1f} cr  default {e['default_pct']:4}%  profit {e['profit']/1e7:6.2f} cr | seasonal loans {s['loans']:4} default {s['default_pct']:4}% sound served {s['sound_served_pct']}%")


def main():
    if "--repeat" in sys.argv:
        times = int(sys.argv[sys.argv.index("--repeat") + 1])
        with ProcessPoolExecutor(min(times, 5)) as pool:
            runs = [r[0] for r in pool.map(run, range(41, 41 + times))]
        for r in runs:
            show(r)
        (ROOT / "results/repeats.json").write_text(json.dumps(runs, indent=1), "utf-8")
        return
    out, card = run()
    show(out)
    (ROOT / "results/main.json").write_text(json.dumps(out, indent=1), "utf-8")
    (ROOT / "results/scorecard.json").write_text(json.dumps(dict(mean=card.mean.tolist(), scale=card.scale.tolist(), w=card.w.tolist(), columns=M.COLUMNS), indent=1), "utf-8")


if __name__ == "__main__":
    main()
