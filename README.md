# Poora Daam: was the farmer paid in full?

A farmer who sells at a Karnataka market yard goes home with three slips: weighing, auction and payment. Each looks right alone. Poora Daam reads all three with Patram 1.5, follows the money from the first bag to the last rupee, and gives one answer:

* **PAID IN FULL**
* **SHORT PAID**, with the rupees and where each one went
* **LOOK AGAIN**, when a person has to decide

It is a workflow file for the [Patram Playground](https://playground.bharatgen.com/vision). No code is needed to run it. Built for the Patram Innovision Hackathon 2026, Track 1.

[Demo video, 2 min 22 s](https://youtu.be/pqnzyTuDFUA) · [Two page write-up](docs/poora-daam-writeup.pdf) · [All 30 results](results/results.csv) · [Harder set](results/hard.csv)

## Results

| 30 cases, answers written first | Poora Daam | One question to Patram |
|---|---|---|
| Decisions right | **30 of 30** | 11 of 30 |
| Shortfall right to the paisa | **12 of 12** | 0 of 12 |
| Called short paid when the slips did not show it | **0** | 8 |
| Short paid, but called paid in full | **0** | 1 |

On five harder sets, in formats the workflow had never seen, it decided 2 correctly and sent 3 to a person. It accused nobody wrongly.

## Run it

1. Sign in to the Patram Playground and open **Build your own workflow**.
2. Press **Import** and choose `workflow/poora-daam.json`.
3. Press **Add files** and pick about five PDFs from `cases/slips`. Bigger batches can meet a busy server (error 429). If one does, run that file again.
4. Press **Run it**. A case takes about 5 seconds and 15 to 20 credits. All 30 use about 460 of the 1,000 free credits.
5. Compare with `cases/expected.csv`.

How to read the Playground's result:

| Playground shows | Poora Daam says |
|---|---|
| Passes every check | PAID IN FULL |
| Does not pass, short paid by too high | SHORT PAID. Open the case and read the lines that start with **Lost** |
| Marked for a look | LOOK AGAIN. The checks that did not pass say why |

To try your own slips, put the weighing, auction and payment slip of one sale in one PDF, in any order.

## How it works

1. **Read.** Three Extract blocks ask only for what is printed: 23 fields and one table of bags, bids and cuts. Patram is never asked for a verdict.
2. **Same sale, and readable.** The lot and the farmer must match on all three slips, nothing may be changed by hand, and the key numbers must be readable. If not, a person looks.
3. **Follow the money.** Bags, total, net weight, rate, amount, cuts and net paid are all worked out again.
4. **Misread, or short paid?** The numbers that carry the money sit in two sums. One that breaks both was probably misread, so a person looks. One that breaks a single sum is wrong on the slip. Before calling the net paid or the bag total wrong, the workflow reads that part a second time.
5. **Claim.** A short paid case opens a Review block with each lost amount on its own line.

## What is in here

| Path | What it is |
|---|---|
| `workflow/poora-daam.json` | the workflow to import |
| `workflow/baseline.json` | the one question version it is compared with |
| `cases/slips`, `cases/expected.csv` | the 30 test cases and their answers |
| `cases/hard`, `cases/expected_hard.csv` | five harder sets, reported apart |
| `cases/dev` | seven practice sets used while building, never counted |
| `results` | decisions, what Patram read, and the scored tables |
| `tools/cases.py` | every case, and the sums behind each expected answer |
| `tools/make_slips.py` | draws the slips |
| `tools/build_workflow.py` | writes the two workflow files |
| `tools/test_rules.py` | runs the workflow's rules on this computer, with no credits |
| `tools/score.py` | compares the decisions with the answers |

```
python3 tools/test_rules.py
python3 tools/score.py
```

## What to know before trusting it

* I drew every slip with a script. Every farmer, trader, market and number is made up. The results show that the logic holds, not that every market's paper will read this well.
* The answers were committed before Patram read any slip, and the workflow was tagged `frozen` before the 30 were run. The git history shows the order.
* The Playground refused three of the 30 files on the first try with error 429, too many requests. Those three were sent again and scored on that reading. The baseline lost five files the same way.
* In H05 the bids list also prints 6,505 where the final rate is 6,475. That is a slip in my drawing script. The case still stops for the reason it was made to test.
* Which cuts are fair comes from the Karnataka Agricultural Produce Marketing (Regulation) Act 1966, sections 75, 78, 79, 79A and 80, as printed in the [copy kept by PRS Legislative Research](https://prsindia.org/files/bills_acts/acts_states/karnataka/1966/1966KR27.pdf). A market's own bye laws may allow others. Check the word lists with the market committee. This is a check, not legal advice.

The Geist font in `docs` is under the SIL Open Font License.
