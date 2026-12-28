# Why Lehar exists

Checked 27 December 2026, from public pages only. "Lehar" is Hindi for a wave.

## The problem
A cooler shop earns most of its money in four months. A lender that looks at one average, or asks for the same instalment every month, sees it wrongly in both directions.

| What we found | Source | How strong it is |
|---|---|---|
| Traditional lending overlooks informal income and seasonal cash flow, and standard models do not suit most small firms | [LoansJagat, May 2026](https://www.loansjagat.com/news/why-millions-of-indian-msmes-still-dont-qualify-for-bank-loans) | A loan marketplace's article, no figure given |
| Lending needs to move from collateral to cash flow, using GST returns, bank transactions and invoice histories | [PolicyCircle, May 2026](https://www.policycircle.org/economy/msme-credit-boom-small-firms/) | Opinion article |
| Banks compare GST sales with bank credits, and mismatches can point to fake billing or circular transactions | [TaxGuru](https://taxguru.in/?p=1042847) | Practitioner article, seen in a search summary |
| Lenders must tell small borrowers in writing the main reasons for rejecting a loan, for loans up to ₹2 lakh | [RBI Fair Practices Code, 2003](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=1172) | Official. Addressed to banks. We did not check whether it was replaced |
| A digital lender must assess the borrower's economic profile and keep it on record, and may not raise a limit without a request | [RBI Digital Lending Directions, 2025](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12848) | Official |

## Does shaping instalments to the season work?
The studies disagree, so we tested it instead of assuming it. We read summaries of these papers, not the full papers.

| Study | Result |
|---|---|
| Kolkata, two-month grace period ([Field and others, 2013](https://www.hks.harvard.edu/publications/does-classic-microfinance-model-discourage-entrepreneurship-among-poor-experimental)) | More investment and about 30% higher weekly profits, but default of about 7% against 2% |
| Bangladesh, BRAC flexible loans ([IGC](https://www.theigc.org/collections/contractual-flexibility-credit-market-selection-borrowing-and-firm-growth-experimental)) | Better business results and fewer defaults, for clients with a good history |
| Northern Bangladesh, seasonal microcredit, 2011-12 | No clear difference in default |
| Odisha, loans tied to the dairy cycle | One version raised default sharply, another did not |
| Colombia, flexible loans for entrepreneurs | More default, no average gain in profit |

## What existing tools say they do
"Not shown" means the pages we read did not mention it. The product may still have it.

| | Reads bank statements | Compares GST and bank | Finds circular deposits | Seasonal instalments |
|---|---|---|---|---|
| [Perfios](https://perfios.ai/in/products/bank-statement-analyser/) | Yes | Separate GST product | Flags suspicious transactions and altered PDFs; circular deposits not shown | Not shown |
| [FlexiLoans](https://www.flexiloans.com/) | Asks for statements | Not shown | Not shown | Monthly EMI |
| [Setu](https://setu.co/data/account-aggregator/) | Supplies the data | Not shown | Not shown | Not shown |
| [CredAble](https://www.credable.in/) | Financial statement analyser | Not shown | Not shown | Not shown |
| **Lehar** | Yes, made-up ones | Yes | Yes | Yes, with a late-season check |

We read Finarkein's home page only, and it did not say.

**Borrowed:** cash-flow measures, scorecards and cut-offs, which are standard. Bank entries use the field names of the [Account Aggregator deposit schema](https://specifications.rebit.org.in/api_schema/account_aggregator/documentation/deposit_v1.2.html).
**Added:** the loan is tested against the business's own weakest months, instalments can follow its season, and every "no" comes with things the owner can change.

## What we decided
1. Default is never decided by a formula. It happens when the money runs out in the simulation.
2. The lender sees only bank entries and GST sales, never the hidden facts.
3. A simple scorecard was kept over a complex model, because they were almost equally accurate.
4. Every weight must point the sensible way. More spare cash can never raise the risk.
5. Money going round in circles goes to a person, never straight to a "no".
6. A shaped plan is offered only if the season shows in both years, and only if the plan would survive a season two months late.
7. Trade, place, name, age, religion, caste and gender are not used by the model.

## How it compares with a real lender
| Area | Lehar | A real lender |
|---|---|---|
| Explaining a decision | Clear strength | Varies |
| Seeing the future of rejected applicants | Yes, because it is a simulation | Impossible. A big, real problem |
| Credit bureau history, owner's other loans | None | Essential |
| Fraud and identity checks | Circular money only | Essential |
| Collections, legal and security review | None | Essential |

**Verdict:** a careful test of one idea, far from something a lender could switch on.

## Questions to ask someone at a lender
- What do you do today when a borrower's season is late?
- How often do you see money going round in circles, and how do you prove it?
- What reason do you give when you say no?
