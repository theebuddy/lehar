"""The made-up economy must be fair: same luck for every method, no money from nowhere, no secrets in the statement."""
import numpy as np

from lehar import loan as L, world as W
from lehar.statements import year_one


def test_the_same_seed_gives_the_same_world():
    a, b = W.make(200, 5), W.make(200, 5)
    assert np.array_equal(W.live(a, 0, W.YEAR)["cash"], W.live(b, 0, W.YEAR)["cash"])


def test_a_bad_or_late_year_changes_only_the_future():
    base = W.live(W.make(300, 5), 0, W.YEAR)["cash"]
    for other in (W.make(300, 5, economy=.8), W.make(300, 5, late=2)):
        assert np.array_equal(W.live(other, 0, W.YEAR)["cash"], base)
        assert not np.allclose(W.sales(other)[:, 12:], W.sales(W.make(300, 5))[:, 12:])


def test_bank_entries_add_up_one_by_one(group):
    b = group.bank.sort_values(["biz", "n"])
    signed = np.where(b.type == "CREDIT", 1, -1) * b.amount
    same = b.biz.to_numpy()[1:] == b.biz.to_numpy()[:-1]
    gap = np.abs(np.diff(b.balance) - signed.to_numpy()[1:])[same]
    emptied = b.balance.to_numpy()[1:][same] == 0          # a bank charge can only take what is there
    assert (gap[~emptied] < .03).all() and (b.balance >= 0).all()


def test_the_lender_never_sees_the_secret_reason(group):
    assert set(group.bank.columns) == {"biz", "n", "day", "amount", "balance", "type", "mode", "narration", "party"}
    words = " ".join(group.bank.narration.cat.categories).lower()
    assert not any(secret in words for secret in ("ring", "friend", "dress", "circular"))


def test_no_loan_means_no_default_and_a_huge_loan_usually_fails(group):
    none = W.outcome(group.w, group.cash, np.zeros(1500), np.zeros((1500, 12)))
    huge = group.w.b["base"] * 6
    assert not none["default"].any() and W.outcome(group.w, group.cash, huge, L.equal_plan(huge))["default"].mean() > .8


def test_nobody_pays_more_than_is_due(group):
    loan = group.asked
    plan = L.equal_plan(loan)
    end = W.outcome(group.w, group.cash, loan, plan)
    assert (np.cumsum(end["paid"], 1) <= np.cumsum(plan, 1) + 1).all()
    assert (end["paid"][~end["default"]].sum(1) >= .9 * plan[~end["default"]].sum(1)).all()


def test_year_one_is_12_months_and_gst_is_24(group):
    assert group.bank.day.between(0, 359).all() and set(group.gst.month) == set(range(-12, 12))
    assert len(year_one(W.make(20, 1))[2]) == 20 * 24
