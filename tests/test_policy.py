"""Measures, plans, the scorecard and the credit policy."""
import json

import numpy as np
import pandas as pd
import pytest

from lehar import advice, engine, loan as L, world as W
from lehar.evaluate import ROOT, run
from lehar.measure import measure
from lehar.model import COLUMNS, DIRECTION, inputs


def tiny(extra=()):
    """A shop with one year of simple entries, plus whatever a test adds: (day, type, narration, party, amount)."""
    rows = [(d, "CREDIT", "UPI SETTLEMENT", 0, 10_000.0) for d in range(0, 360, 3)] + [(d, "DEBIT", "NEFT DR SUPPLIER", 2, 14_000.0) for d in range(2, 360, 7)]
    rows += [(d, "DEBIT", "UPI SELF", 0, 3_000.0) for d in range(4, 360, 7)] + list(extra)
    b = pd.DataFrame(sorted(rows), columns=["day", "type", "narration", "party", "amount"])
    b["balance"] = 50_000 + (np.where(b.type == "CREDIT", 1, -1) * b.amount).cumsum()
    b["biz"], b["n"], b["mode"] = 0, range(len(b)), "UPI"
    return measure(b, pd.DataFrame({"biz": 0, "month": range(-12, 12), "sales": [100_000.0 + 500 * m for m in range(24)]}))[0].iloc[0]


def loop(day, party=5, amount=40_000.0, back=1.0, wait=2):
    return [(day, "CREDIT", "NEFT CR", party, amount), (day + wait, "DEBIT", "NEFT DR", party, amount * back)]


def test_circular_money_is_found_and_not_counted_as_sales():
    clean, dirty = tiny(), tiny([r for d in range(275, 345, 7) for r in loop(d)])
    assert dirty.circular_times == 10 and dirty.circular_share > .3 and dirty.avg_sales == clean.avg_sales


@pytest.mark.parametrize("entries", [loop(300), loop(300, back=.5) * 5, loop(300, wait=9) * 5, [(d, "CREDIT", "NEFT CR", 1, 40_000.0) for d in range(270, 350, 7)]])
def test_innocent_money_is_not_called_circular(entries):
    f = pd.DataFrame([tiny(entries)])
    assert not engine.needs_person(f)[0]


def test_returned_payments_and_family_needs():
    f = tiny([(10, "DEBIT", "RETURN CHARGES INSUFFICIENT FUNDS", 0, 590.0), (200, "DEBIT", "RETURN CHARGES INSUFFICIENT FUNDS", 0, 590.0), (27, "DEBIT", "UPI SELF", 0, 90_000.0)])
    assert (f.returns_12m, f.returns_6m) == (2, 1) and f.family_need == pytest.approx(3000 * 30 / 7)


def test_both_plans_repay_the_same_value_and_clear_the_loan(group):
    loan = group.asked
    for plan in (L.equal_plan(loan), L.shaped_plan(loan, group.left)):
        assert np.allclose((plan * L.PRESENT).sum(1), loan)
        last = L.balance_owed(loan, plan)[:, 11] * (1 + L.MONTHLY) - plan[:, 11]
        assert np.abs(last).max() < 1 and (plan > 0).all()


def test_a_season_must_show_in_both_years(group):
    trade = np.array(list(W.SECTORS))[group.w.b["sector"]]
    found = L.has_season(group.grid)
    assert found[trade == "Cooler and AC repair"].mean() > .9 and found[trade == "Grocery shop"].mean() < .06
    flat = {**group.grid, "gst": np.ones_like(group.grid["gst"])}
    assert not L.has_season(flat).any()


def test_every_weight_points_the_sensible_way(policy, group):
    model, _ = policy
    assert all(w * DIRECTION[c] >= 0 for w, c in zip(model.w[1:], COLUMNS))
    risk = lambda f, share: engine.risk(model, f, group.grid, group.left, group.asked * share, L.equal_plan(group.asked * share))
    base = risk(group.f, 1)
    assert (risk(group.f, .5) <= base + 1e-9).all()
    assert (risk(group.f.assign(usual_balance=group.f.usual_balance * 1.5), 1) <= base + 1e-9).all()
    assert (risk(group.f.assign(returns_12m=group.f.returns_12m + 2), 1) >= base - 1e-9).all()


def test_nothing_personal_goes_into_the_model(group):
    seen = set(inputs(group.f, group.grid, group.left, group.asked, L.equal_plan(group.asked)).columns)
    assert seen == set(COLUMNS) and not seen & {"trade", "sector", "city", "name", "gender", "religion", "caste", "age", "pincode"}


@pytest.fixture(scope="module")
def offers(group, policy):
    model, cutoff = policy
    return engine.Menu(model, group.f, group.grid, group.left, group.asked).choose(cutoff), cutoff


def test_every_offer_keeps_the_promises(group, offers):
    o, cutoff = offers
    made = o.loan > 0
    assert made.sum() > 300 and (o.loan <= group.asked).all() and (o.risk[made] <= cutoff).all()
    assert L.cash_path(group.f, group.left, o.plan)[made].min() >= 0
    assert L.cash_path(group.f, L.if_late(group.left), o.plan)[o.shaped].min() >= 0
    assert not o.loan[o.refer].any() and not o.shaped[~L.has_season(group.grid)].any()


def test_a_late_season_counts_only_the_loss(group):
    late = L.if_late(group.left)
    assert (late <= group.left).all() and late.sum() < group.left.sum()


def test_circular_money_always_goes_to_a_person(group, offers):
    dressed = group.w.b["dress"] > 0
    assert offers[0].refer[dressed].all() and offers[0].refer[~dressed].mean() < .06


def test_every_suggested_change_really_helps(group, offers, policy):
    model, cutoff = policy
    o, tried = offers[0], 0
    for i in np.flatnonzero((o.loan < group.asked * .8) & ~o.refer)[:40]:
        k = slice(i, i + 1)
        for c in advice.changes(model, group.f.iloc[k], {n: g[k] for n, g in group.grid.items()}, group.left[k], group.asked[k], cutoff, float(o.loan[i])):
            tried += 1
            assert o.loan[i] < c["loan"] <= group.asked[i]
    assert tried > 10


@pytest.mark.parametrize("v,text", [(999, "₹999"), (100000, "₹1,00,000"), (12345678, "₹1,23,45,678"), (-1500, "-₹1,500")])
def test_rupees(v, text):
    assert advice.rupees(v) == text


def test_the_published_results_can_be_repeated():
    saved = json.loads((ROOT / "results/main.json").read_text("utf-8"))
    assert json.loads(json.dumps(run()[0])) == saved


def test_the_claims_on_the_results_page_are_true_in_every_economy():
    runs = [json.loads((ROOT / "results/main.json").read_text("utf-8"))] + json.loads((ROOT / "results/repeats.json").read_text("utf-8"))
    for r in runs:
        for when in ("test", "bad_year"):
            rules, equal, seasonal = (r[when][k]["everyone"] for k in ("Simple rules", "Model, equal instalments", "Model, seasonal plans too"))
            assert seasonal["default_pct"] < equal["default_pct"] < rules["default_pct"] and seasonal["profit"] > equal["profit"] > rules["profit"]
        late = list(r["late_season"].values())
        assert late[0]["shaped_pct"] < late[0]["equal_pct"] and late[1]["shaped_pct"] > late[1]["equal_pct"]
        equal, checked, unchecked = (r["late_year"][k]["everyone"]["default_pct"] for k in ("Model, equal instalments", "Model, seasonal plans too", "Seasonal plans, no late-season check"))
        assert checked < equal + 1.6 and unchecked > checked + 2.5      # the bad news, and what the check saves
