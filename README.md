# Lehar

Small-business loans sized to a business's weakest months.

![A cooler shop's cash forecast with seasonal instalments](docs/screens/applicant.png)

Lehar reads a year of bank entries and two years of GST sales, works out how cash moves through the year, and decides how much a business can safely borrow.
A seasonal business can get smaller instalments in weak months. Every answer comes with reasons, and with changes that would allow a larger loan.

**Everything is made up.** The businesses live in a simulated economy, day by day. A loan defaults only when the money really runs out.

## Results
6,000 businesses the model had never seen. Every method was tuned with the same care on a different set. The range covers five other economies.

| Method | Defaults, normal year | Profit | Defaults, bad year | Defaults, season 2 months late |
|---|---|---|---|---|
| Simple rules | 20.4% (16.7 to 21.2) | ₹1.65 crore | 28.3% | 21.4% |
| Model, equal instalments | 10.8% (10.9 to 12.1) | ₹2.51 crore | 19.0% | **12.0%** |
| **Model, seasonal plans too** | **10.2% (9.2 to 11.5)** | **₹2.61 crore** | **18.0%** | 13.4% |
| Seasonal plans, no late-season check | 10.1% (8.7 to 11.3) | ₹2.84 crore | 17.6% | 17.2% |

**The same business, the same loan, the same luck.** For 631 businesses offered a seasonal plan, changing only the shape of the instalments cut defaults from 14.4% to 6.5%. It helped 59 and hurt 9.

## What I learned
- **Most of the gain comes from judging cash flow, not from seasonal plans.** The model halves defaults compared with simple rules. Seasonal plans add a smaller gain on top.
- **A late season turns the idea against the borrower.** If money comes two months late, the large instalments fall due first. A check for this removes most of the harm but not all of it.
- **The simple model was good enough.** A scorecard scored 0.869 against 0.874 for boosted trees, and it can explain itself.
- **Highest profit was the wrong target.** The profit curve is nearly flat at the top, so I took the lowest cut-off that keeps 97% of the best profit. An earlier version that chased the last 3% did badly in a bad year.

## How the test is kept fair
- The lender never sees why an entry was made, or anything hidden about the business.
- All random events are drawn once, so every method meets the same luck.
- The design changed several times during building. After each change the scores were taken on new businesses.
- A test repeats the published results exactly.

## Limits
- I wrote both the economy and the model, so this is easier than real life. A real scorecard would rank risk less well.
- The model learned from a pilot that lent to everybody. A real lender never sees what rejected applicants would have done.
- Interest (24%), funding cost (11%), running cost and recovery (10%) are assumptions.
- There is no credit bureau, identity check, login or second approver.

## Run it
Needs [uv](https://docs.astral.sh/uv/).

    uv run fastapi run --host 127.0.0.1 --port 8030     # then open http://localhost:8030
    uv run pytest -n 4                                  # browser tests need Google Chrome
    uv run python run_all.py                            # rebuild every result, about 2 minutes

## Files
| Path | Purpose |
|---|---|
| `lehar/world.py` | The made-up economy |
| `lehar/statements.py` | What the lender receives |
| `lehar/features.sql`, `lehar/measure.py` | Measures from bank entries and GST, in SQL |
| `lehar/loan.py` | Instalment plans and the cash forecast |
| `lehar/model.py` | The scorecard and its rival |
| `lehar/engine.py` | The credit policy |
| `lehar/my_rule.py` | A place for your own rule |
| `lehar/advice.py` | Reasons, suggestions and letters |
| `lehar/evaluate.py` | The fair comparison |
| `app/`, `web/` | Backend (FastAPI, SQLite) and screen |
| `docs/research.md` | The problem, the evidence and an honest comparison |

Built with help from an AI coding assistant.
