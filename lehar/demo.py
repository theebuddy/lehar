"""Picks 24 applicants for the screen and saves what they would send: bank entries and GST sales.

  python -m lehar.demo"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lehar import engine, loan as L, world as W
from lehar.evaluate import ROOT, Group
from lehar.model import COLUMNS, Scorecard

FOLDER, SIZE, SEED = ROOT / "data", 400, 2027
FIRST = ["Shakti", "Mahamaya", "Navjeevan", "Annapurna", "Triveni", "Suraj", "Indravati", "Kalpana", "Gokul", "Prabhat", "Sharada", "Malhar", "Vasant", "Himgiri", "Narmada", "Ujala", "Saraswati", "Amrit", "Pragati", "Hasdeo", "Rewa", "Kisan", "Deepak", "Mohini"]
SHORT = {"Grocery shop": "Kirana", "Medical shop": "Medicals", "Auto parts": "Auto Parts", "Restaurant": "Bhojanalay", "Garment shop": "Garments", "Sweet shop": "Sweets",
         "Cooler and AC repair": "Coolers", "School supplies": "Stationers", "Farm supplies": "Krishi Kendra", "Building materials": "Cement and Steel"}


def saved_model() -> tuple[Scorecard, float]:
    s, m = json.loads((ROOT / "results/scorecard.json").read_text("utf-8")), Scorecard()
    assert s["columns"] == COLUMNS, "The saved scorecard is from an older version. Run: python -m lehar.evaluate"
    m.mean, m.scale, m.w = (np.array(s[k]) for k in ("mean", "scale", "w"))
    return m, json.loads((ROOT / "results/main.json").read_text("utf-8"))["cutoffs"]["both"]


def main():
    g = Group(SIZE, SEED)
    model, cutoff = saved_model()
    o = engine.Menu(model, g.f, g.grid, g.left, g.asked).choose(cutoff)
    whole = np.isclose(o.loan, np.floor(g.asked / 5000) * 5000)
    no = (o.loan == 0) & ~o.refer
    kinds = [(o.refer, 3), (no & g.seasonal, 3), (no & ~g.seasonal, 3), (o.shaped & whole, 4), (o.shaped & ~whole, 5), (~o.shaped & (o.loan > 0) & whole, 3), (~o.shaped & (o.loan > 0) & ~whole, 3)]
    r, chosen, trades = np.random.default_rng(5), [], {}
    for mask, count in kinds:
        for _ in range(count):       # keep the trades varied
            left = [i for i in np.flatnonzero(mask) if i not in chosen]
            pick = min(left, key=lambda i: (trades.get(g.w.b["sector"][i], 0), r.random()))
            chosen.append(int(pick))
            trades[g.w.b["sector"][pick]] = trades.get(g.w.b["sector"][pick], 0) + 1
    r.shuffle(chosen)
    names = list(W.SECTORS)
    people = pd.DataFrame([dict(id=k + 1, name=f"{FIRST[k]} {SHORT[names[g.w.b['sector'][i]]]}", trade=names[g.w.b["sector"][i]], years=float(g.w.b["age"][i]),
                                asked=float(g.asked[i]), starts=int(g.w.start[i]), row=i) for k, i in enumerate(chosen)])
    back = {i: k + 1 for k, i in enumerate(chosen)}
    bank = g.bank[g.bank.biz.isin(chosen)].assign(biz=lambda d: d.biz.map(back).astype(int)).sort_values(["biz", "n"])
    bank["n"] = np.arange(len(bank))
    bank = bank.rename(columns={"biz": "applicant", "n": "txnId", "balance": "currentBalance"})[["applicant", "txnId", "day", "type", "mode", "amount", "currentBalance", "narration", "party"]]
    FOLDER.mkdir(exist_ok=True)
    people.to_csv(FOLDER / "applicants.csv", index=False, lineterminator="\n")
    bank.to_csv(FOLDER / "bank_entries.csv", index=False, lineterminator="\n")
    g.gst[g.gst.biz.isin(chosen)].assign(biz=lambda d: d.biz.map(back)).rename(columns={"biz": "applicant"}).sort_values(["applicant", "month"]).to_csv(FOLDER / "gst_sales.csv", index=False, lineterminator="\n")
    print(len(people), "applicants,", len(bank), "bank entries")
    print(people.assign(offer=o.loan[chosen], shaped=o.shaped[chosen], refer=o.refer[chosen], risk=o.risk[chosen].round(3)).to_string())


if __name__ == "__main__":
    main()
