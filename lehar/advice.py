"""Turns numbers into sentences: why this answer, and what would change it. Every suggestion is tested by running the policy again."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lehar import engine
from lehar.loan import has_season
from lehar.model import LOOPS, inputs
from lehar.my_rule import WHY, my_rule


def rupees(v) -> str:
    """120500 -> ₹1,20,500"""
    v = int(round(float(v)))
    sign, digits = ("-" if v < 0 else ""), str(abs(v))
    head, tail, parts = digits[:-3], digits[-3:], []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return f"{sign}₹{','.join(parts + [tail])}"


def sentences(f, X, loan, season) -> dict[str, tuple[str, str]]:
    """measure -> (short title, one sentence with this business's own figures)"""
    outgo = f.avg_costs + f.family_need
    return {
        "loan_size": ("Size of the loan", f"{rupees(loan)} is {loan / f.avg_sales:.1f} times one month's sales."),
        "misfit": ("Fit with the season", "It has no strong season, so equal instalments suit it." if not season else "Instalments follow the months when money comes in." if X.misfit < .12 else "Instalments are the same in weak months as in strong ones."),
        "weak_season": ("Weak months", f"In its weakest three months, sales are {100 * X.weak_season:.0f}% below average."),
        "buffer": ("Spare cash", f"It usually keeps {rupees(f.usual_balance)}, enough for {f.usual_balance / outgo * 30:.0f} days of costs."),
        "low_days": ("Days with almost no cash", f"The account was nearly empty on {100 * f.low_days:.0f}% of days."),
        "returns_12m": ("Returned payments", "No payment was returned in 12 months." if f.returns_12m == 0 else f"{int(f.returns_12m)} payment{'s were' if f.returns_12m > 1 else ' was'} returned in 12 months because the balance was too low."),
        "old_debt": ("Existing instalments", "It is paying no other loan." if f.old_emi < 1 else f"It already pays {rupees(f.old_emi)} a month on other loans, {100 * X.old_debt:.0f}% of what is left after costs."),
        "growth": ("Growth", f"GST sales {'grew' if f.growth >= 0 else 'fell'} {abs(100 * f.growth):.0f}% compared with the year before."),
        "buyer_share": ("Dependence on one buyer", "It has no single large buyer." if f.buyer_share < .02 else f"One buyer brings {100 * f.buyer_share:.0f}% of the money, and may pay late."),
        "gst_gap": ("GST and bank agree", "GST sales match the money in the bank." if X.gst_gap < .08 else f"GST sales are {100 * X.gst_gap:.0f}% lower than sales in the bank."),
        "circular": ("Circular money", "No money went round in circles." if X.circular == 0 else f"{int(f.circular_times)} times, money came in and went back to the same party within 3 days."),
    }


def reasons(model, f, grid, left, loan, plan, top=3) -> dict:
    """The measures that push this applicant's risk up and down the most, compared with an average applicant."""
    X = inputs(f, grid, left, loan, plan)
    push = model.points(X)[0]
    say = sentences(f.iloc[0], X.iloc[0], float(loan[0]), bool(has_season(grid)[0]))
    order = np.argsort(-np.abs(push))
    proof = {"circular": X.circular.iloc[0] > 0, "returns_12m": X.returns_12m.iloc[0] > 0, "buyer_share": X.buyer_share.iloc[0] >= .02}
    pick = lambda sign: [dict(proof=bool(proof.get(X.columns[i], False)), measure=X.columns[i], title=say[X.columns[i]][0], text=say[X.columns[i]][1], push=round(float(push[i]), 2)) for i in order if push[i] * sign > .08][:top]
    return dict(against=pick(1), helping=pick(-1), all=[dict(measure=c, title=say[c][0], text=say[c][1], push=round(float(push[i]), 2)) for i, c in enumerate(X.columns)])


def referral(f) -> list[str]:
    f, out = f.iloc[0], []
    if f.circular_times >= LOOPS and f.circular_share > .05:
        out.append(f"{int(f.circular_times)} times, money came in and nearly the same amount went back to the same party within 3 days. In the last three months that was {100 * f.circular_share:.0f}% of all money received. It may be there to make the business look bigger.")
    if f.gst_to_bank < .6:
        out.append(f"GST sales are only {100 * f.gst_to_bank:.0f}% of the sales seen in the bank. Ask for the missing returns.")
    if my_rule(pd.DataFrame([f])).iloc[0]:
        out.append(WHY)
    return out


def changes(model, f, grid, left, asked, cutoff, now) -> list[dict]:
    """Things the owner can really do, each tried by running the whole policy again. Only the ones that help are shown."""
    outgo = float((f.avg_costs + f.family_need).iloc[0])
    row, tries = f.iloc[0], []
    if row.usual_balance < 1.5 * outgo:
        target = round((row.usual_balance + .5 * outgo) / 1000) * 1000
        tries.append((f"Keep about {rupees(target)} in the account for three months", dict(usual_balance=target, low_days=row.low_days * .6)))
    if row.returns_12m > 0:
        tries.append(("Have no returned payments for a year", dict(returns_12m=0, returns_6m=0)))
    if row.old_emi > 1:
        tries.append(("Finish paying the existing loan first", dict(old_emi=0.0)))
    if row.buyer_share > .3:
        tries.append(("Bring the largest buyer down to 30% of sales", dict(buyer_share=.30)))
    out = []
    for text, new in tries:
        g, l2 = f.assign(**new), left + (row.old_emi if "old_emi" in new else 0)
        best = float(engine.Menu(model, g, grid, l2, asked).choose(cutoff).loan[0])
        if best > now + 1:
            out.append(dict(text=text, loan=best))
    return sorted(out, key=lambda c: -c["loan"])


def letter_reasons(against, check) -> list[dict]:
    """At most three reasons, the plainest first."""
    return ([dict(text=t) for t in check] + against)[:3]


def letter(name, asked, decision, loan, shaped, why, change) -> str:
    """A plain note to the applicant. A rejection always gives the main reasons."""
    say = [f"Dear {name},", ""]
    if decision == "lend":
        say.append(f"We can offer you {rupees(loan)}" + (f" of the {rupees(asked)} you asked for" if loan < asked else ", the full amount you asked for") + ", repaid over 12 months.")
        if shaped:
            say.append("Your instalments are smaller in your weak months and larger in your strong ones. If your season comes late, tell us before the due date.")
        if loan < asked and why:
            say += ["", "We could not offer the full amount because:"] + [f"- {w['text']}" for w in why]
    else:
        say += [f"We can't offer you the {rupees(asked)} loan you asked for at this time."]
        if why:
            say += ["", "The main reasons are:"] + [f"- {w['text']}" for w in why]
    if change:
        say += ["", "What could change this:"] + [f"- {c['text']}. On today's figures, that would allow up to {rupees(c['loan'])}." for c in change[:2]]
    return "\n".join(say + ["", "If any of these facts are wrong, write to us and a person will check them."])
