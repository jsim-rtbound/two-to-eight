# Two to Eight

**A copy of a vaccine refrigerator log is only useful if one knows which numbers in it can be believed. This repository gives each number read by Patram 1.5 a state: accept, review or abstain.**

Entry for the Patram Innovision Hackathon, Track 3, Zero silent errors. Demo: <https://jsim-rtbound.github.io/two-to-eight/>. Film, two and a half minutes: <https://youtu.be/CCD3pcE9F7Q>

## Result

| First run only | Wrong when Patram is asked once | Accepted here | Wrong among accepted |
|---|---|---|---|
| Ordinary pages | 31 of 2756 | 2566 | 2 |
| Damaged pages | 204 of 1620 | 1037 | 13 |
| FinTabNet test, 60 tables | 19 of 1179 | 913 | 0 |

The 15 wrong values that passed are listed by `evaluate.py` and explained in section D of the [write-up](docs/WRITEUP.md). The verdict on the month was right in 21 of 21 cases with and without the gate.

![The trade-off on damaged pages](docs/tradeoff.svg)

## Reproduce

1. `python evaluate.py` recomputes every number from the saved readings. No GPU is needed.
2. `python rules.py` applies the fourteen questions to the answer sheet.
3. Open `docs/index.html` to compare each page with its values.
4. To read the pages again: `pip install -r requirements.txt`, then `python run_patram.py --only page/G1` for one month or `python run_patram.py` for all. This needs a GPU of 20 GB, or two of 16 GB, and access to [bharatgenai/Patram1.5-7B](https://huggingface.co/bharatgenai/Patram1.5-7B).
5. For a page of your own: `python trust.py ledger.png --fields "opening; received; given; closing" --check "opening + received - given = closing"`.

## Contents

| Path | Purpose |
|---|---|
| `gate.py` | the states and their limits, fixed before the test |
| `second_chance.py` | the second reading of a log, in halves |
| `readings.py`, `papers.py` | from answers to values, and the comparison with `cases/truth/` |
| `rules.py`, `expected.csv` | the fourteen questions, and the verdict expected for each month |
| `jobs/`, `readings/` | what Patram was given and what it answered, token by token |
| `bench.py`, `benchmark/key.json` | the FinTabNet tables and their marking |

## Data and licences

Health centres, people and readings are invented. FinTabNet (Zheng et al., 2021) carries the CDLA-Permissive-1.0 licence. Patram 1.5 is by BharatGen, Apache 2.0. For this code see `LICENSE`.
