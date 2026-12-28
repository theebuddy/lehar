"""Holds the 24 practice applicants, runs the policy on them, and keeps decisions and a log in one SQLite file."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime

import numpy as np
import pandas as pd

from lehar import advice, engine, loan as L, world as W
from lehar.demo import FOLDER, SEED, SIZE, saved_model
from lehar.measure import measure
from lehar.model import LOOPS

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
LATE = 2       # how many months late the "late season" check assumes
TABLES = """
CREATE TABLE IF NOT EXISTS decisions (applicant INTEGER PRIMARY KEY, decision TEXT NOT NULL CHECK (decision IN ('lend','decline')),
  loan REAL NOT NULL, shaped INTEGER NOT NULL, note TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS log (n INTEGER PRIMARY KEY, at TEXT, applicant INTEGER, what TEXT);
CREATE TRIGGER IF NOT EXISTS log_fixed BEFORE UPDATE ON log BEGIN SELECT RAISE(ABORT, 'the log cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS log_kept BEFORE DELETE ON log BEGIN SELECT RAISE(ABORT, 'the log cannot be deleted'); END;
"""


class NotAllowed(Exception):
    pass


class Desk:
    def __init__(self, database):
        self.people = pd.read_csv(FOLDER / "applicants.csv").set_index("id")
        self.bank = pd.read_csv(FOLDER / "bank_entries.csv").rename(columns={"applicant": "biz", "txnId": "n", "currentBalance": "balance"})
        self.f, self.grid = measure(self.bank, pd.read_csv(FOLDER / "gst_sales.csv").rename(columns={"applicant": "biz"}))
        self.left, self.asked = L.forecast(self.f, self.grid), self.people.asked.to_numpy()
        self.model, self.cutoff = saved_model()
        self.season = L.has_season(self.grid)
        self.offer = engine.Menu(self.model, self.f, self.grid, self.left, self.asked).choose(self.cutoff)
        self.lock, self.db = threading.RLock(), sqlite3.connect(database, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(TABLES)
        self.future = None

    # ---- what we know ----
    def one(self, i):
        """Everything about applicant i as one-row tables."""
        k = slice(i - 1, i)
        return self.f.iloc[k], {n: g[k] for n, g in self.grid.items()}, self.left[k]

    def months(self, i):
        first = int(self.people.starts[i])
        return [MONTHS[(first + k) % 12] for k in range(12)]

    def status(self, i):
        o = self.offer
        if o.refer[i - 1]:
            return "check"
        if o.loan[i - 1] == 0:
            return "decline"
        return "full" if o.loan[i - 1] >= np.floor(self.asked[i - 1] / 5000) * 5000 else "smaller"

    def decision(self, i):
        with self.lock:
            row = self.db.execute("SELECT * FROM decisions WHERE applicant = ?", (i,)).fetchone()
        return dict(row) | {"shaped": bool(row["shaped"])} if row else None

    def listed(self):
        return [dict(id=int(i), name=p["name"], trade=p.trade, asked=p.asked, status=self.status(i), offer=float(self.offer.loan[i - 1]), shaped=bool(self.offer.shaped[i - 1]),
                     sales=(self.grid["sales"][i - 1] / self.grid["sales"][i - 1].mean()).round(3).tolist(), months=self.months(i), decision=self.decision(i)) for i, p in self.people.iterrows()]

    def tried(self, i, loan, shaped):
        """What this loan on this plan would do, by forecast."""
        f, grid, left = self.one(i)
        amount = np.array([float(loan)])
        plan = L.shaped_plan(amount, left) if shaped else L.equal_plan(amount)
        outgo = float((f.avg_costs + f.family_need).iloc[0])
        path, late = L.cash_path(f, left, plan)[0], L.cash_path(f, L.if_late(left, LATE), plan)[0]
        risk = float(engine.risk(self.model, f, grid, left, amount, plan)[0])
        k, months = int(path.argmin()), self.months(i)
        why = []
        if path.min() < 0:
            why.append(f"By forecast, cash runs out in {months[int(np.argmax(path < 0))]}.")
        if shaped and path.min() >= 0 and late.min() < 0:
            why.append(f"If the season comes {LATE} months late, cash runs out in {months[int(np.argmax(late < 0))]}.")
        if risk > self.cutoff:
            why.append(f"The risk of default is {100 * risk:.0f}%, above our limit of {100 * self.cutoff:.0f}%.")
        return dict(loan=float(loan), shaped=bool(shaped), plan=plan[0].round(0).tolist(), path=path.round(0).tolist(), late=late.round(0).tolist(), without=L.cash_path(f, left, plan * 0)[0].round(0).tolist(),
                    risk=round(risk, 4), lowest=round(float(path.min())), lowest_month=months[k], late_lowest=round(float(late.min())), late_month=months[int(late.argmin())],
                    total=round(float(plan.sum())), fits=not why, why=why, costs=round(outgo))

    def full(self, i):
        f, grid, left = self.one(i)
        p, o, status = self.people.loc[i], self.offer, self.status(i)
        loan, shaped = float(o.loan[i - 1]), bool(o.shaped[i - 1])
        shown = loan or float(np.floor(p.asked / 5000) * 5000)
        plan = o.plan[i - 1:i] if loan else L.equal_plan(np.array([shown]))
        why = advice.reasons(self.model, f, grid, left, np.array([shown]), plan)
        ideas = [] if status in ("full", "check") else advice.changes(self.model, f, grid, left, self.asked[i - 1:i], self.cutoff, loan)
        done = self.decision(i)
        note = None
        if done:
            short = [f"By our forecast, the instalments would leave you with no cash in {self.months(i)[int(np.argmax(L.cash_path(f, left, plan)[0] < 0))]}."] if L.cash_path(f, left, plan).min() < 0 else []
            note = advice.letter(p["name"], p.asked, done["decision"], done["loan"], done["shaped"], advice.letter_reasons(why["against"], advice.referral(f) + short), ideas)
        return dict(id=i, name=p["name"], trade=p.trade, years=p.years, asked=p.asked, status=status, offer=loan, shaped=shaped, season=bool(self.season[i - 1]), cutoff=self.cutoff, months=self.months(i),
                    sales=grid["sales"][0].round(0).tolist(), left=left[0].round(0).tolist(), start=round(float(f.usual_balance.iloc[0])), reasons=why, changes=ideas, check=advice.referral(f),
                    first=self.tried(i, shown, shaped), decision=done, letter=note, history=self.history(i))

    def proof(self, i, measure):
        """The bank entries behind a reason."""
        b = self.bank[self.bank.biz == i]
        if measure == "circular":
            a = b[(b.narration == "NEFT CR") & (b.party > 0)].merge(b[(b.type == "DEBIT") & (b.party > 0)], on="party", suffixes=("", "_out"))
            a = a[a.day_out.between(a.day, a.day + 3) & (a.amount_out >= .9 * a.amount)]
            rows = [dict(day=int(r.day), text=f"Came in from party {r.party}, and {advice.rupees(r.amount_out)} went back {int(r.day_out - r.day)} days later", amount=float(r.amount)) for r in a.itertuples()]
        elif measure == "returns_12m":
            rows = [dict(day=int(r.day), text="Payment returned, bank charge", amount=float(r.amount)) for r in b[b.narration.str.startswith("RETURN")].itertuples()]
        elif measure == "buyer_share":
            rows = [dict(day=int(r.day), text=f"Received from party {r.party}", amount=float(r.amount)) for r in b[(b.narration == "NEFT CR") & (b.party == 1)].itertuples()]
        else:
            raise KeyError(measure)
        months = self.months(i)
        return [dict(when=f"{r['day'] % 30 + 1} {months[r['day'] // 30]}", text=r["text"], amount=r["amount"]) for r in rows]

    # ---- deciding ----
    def write(self, i, what):
        self.db.execute("INSERT INTO log (at, applicant, what) VALUES (?,?,?)", (datetime.now().isoformat(timespec="seconds"), i, what))

    def history(self, i=None):
        with self.lock:
            rows = self.db.execute("SELECT * FROM log" + (" WHERE applicant = ?" if i else "") + " ORDER BY n DESC", (i,) if i else ()).fetchall()
        return [dict(r) for r in rows]

    def decide(self, i, decision, loan, shaped, note):
        note = note.strip()
        if decision == "decline":
            loan, shaped = 0, False
        with self.lock, self.db:
            if self.decision(i):
                raise NotAllowed("This applicant already has a decision.")
            if decision == "lend":
                if loan > self.asked[i - 1]:
                    raise NotAllowed(f"They asked for {advice.rupees(self.asked[i - 1])}. Don't lend more than that.")
                t = self.tried(i, loan, shaped)
                if self.status(i) == "check" and len(note) < 10:
                    raise NotAllowed("Write what you checked about the circular money or GST sales.")
                if not t["fits"] and len(note) < 10:
                    raise NotAllowed(" ".join(t["why"]) + " Write why you would still lend.")
            elif self.status(i) in ("full", "smaller") and len(note) < 10:
                raise NotAllowed("The policy would lend here. Write why you are saying no.")
            self.db.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?)", (i, decision, loan, shaped, note, datetime.now().isoformat(timespec="seconds")))
            self.write(i, (f"Lent {advice.rupees(loan)} on {'seasonal' if shaped else 'equal'} instalments" if decision == "lend" else "Declined") + (f". Note: {note}" if note else ""))

    def next_year(self, i, late=0):
        """Plays the hidden future. Allowed only after a decision, so it can't influence one."""
        done = self.decision(i)
        if not done:
            raise NotAllowed("Decide first. A real lender can't see the future.")
        w = W.make(SIZE, SEED, late=late)
        if self.future is None:
            self.future = W.live(w, 0, W.YEAR, record=lambda *a: None)["cash"]
        loan = done["loan"] or float(np.floor(self.asked[i - 1] / 5000) * 5000)
        row, amount = int(self.people.row[i]), np.zeros(SIZE)
        amount[row] = loan
        plan = np.zeros((SIZE, 12))
        plan[row] = (L.shaped_plan(np.array([loan]), self.left[i - 1:i]) if done["shaped"] else L.equal_plan(np.array([loan])))[0]
        end = W.outcome(w, self.future, amount, plan)
        paid, due = end["paid"][row], plan[row]
        return dict(lent=done["decision"] == "lend", loan=loan, default=bool(end["default"][row]), cash=end["cash"][row].round(0).tolist(), paid=paid.round(0).tolist(),
                    due=due.round(0).tolist(), missed=[m for m, p, d in zip(self.months(i), paid, due) if p < d - 1])

    def restart(self):
        with self.lock:
            self.db.executescript("DROP TABLE IF EXISTS decisions; DROP TABLE IF EXISTS log;" + TABLES)
