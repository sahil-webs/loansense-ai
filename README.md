# LoanSense AI

A loan review assistant for a patpedhi (credit society). It reads a salary slip, checks a
policy rule, drafts a memo, and waits for the loan officer to decide.

**Fake data only.** Never use real member records, Aadhaar or PAN. The system advises; a person decides.

## What works now

1. Create an application with the loan amount, interest rate and months.
2. Upload a salary slip: a typed or scanned PDF, a photo (PNG, JPG) or a text file. OCR reads scans
   and photos on your own computer.
3. If the page does not look like a salary slip, the app says so and the officer has to confirm.
4. Correct any wrong value. The original value is kept. Values that are missing or hard to read must
   be checked before the review can run.
5. Run the review. It calculates the new EMI, checks that all EMIs together are at most 40% of
   salary, shows the policy clause, and drafts a memo.
6. Approve or reject, with a reason. Every change is logged.

## Run it

Tested with Python 3.13. On Windows, activate with `.venv\Scripts\activate` instead.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the API:

```bash
python -m uvicorn api.main:app
```

In a second terminal, activate `.venv` again and start the screen:

```bash
python -m streamlit run ui/app.py
```

Try the slips in `data/samples`. API docs are at http://127.0.0.1:8000/docs.

Run the tests:

```bash
python -m pytest
```

## How well it reads slips

Measured on fake slips with simulated scanning, blur, tilt and shadow. "Unseen" layouts were always
made after the reader was frozen, and it was not changed after scoring them.

| Reader | Layouts | Correct | Not found | Wrong |
| --- | --- | --- | --- | --- |
| Version 1: labels and word order | 3 practice | 179 of 180 | 1 | 0 |
| | 4 unseen | 114 of 240 | 126 | 0 |
| Version 2: position on the page | 7 practice (the 3 above and the 4 that were unseen) | 248 of 252 | 4 | 0 |
| | 5 new unseen | 143 of 240 | 96 | 1 |

The two unseen scores use different layouts, so they are not a direct comparison. The one wrong value
had a confidence of 0.79, below the 0.90 limit, so the officer has to check it. On the new layouts, 52
of the 144 values found were flagged this way.

Version 2 does not find values above their labels, a "Society Loan" label, or the right salary when a
slip shows both the full rate and the amount earned. These are not real slips or real photos, so expect
different results on those.

Run it again:

```bash
python -m eval.ocr_accuracy --group practice --slips 6
python -m eval.ocr_accuracy --group unseen --slips 8
```

## How well it recognises page types

Two methods sort pages into salary slip, bank statement, loan form or other. Both were frozen before
the 12 unseen layouts were written, and neither was changed after scoring them.

| Unseen layouts | Key phrases after OCR (in the app) | Image model (transfer learning) |
| --- | --- | --- |
| Correct kind | 54 of 108 (50%) | 176 of 288 (61%) |
| Salary slips the officer had to confirm | 9 of 27 (33%) | 24 of 72 (33%) |
| Other pages accepted as salary slips | 9 of 81 (11%) | 56 of 216 (26%) |

The app uses key phrases because accepting a wrong page is the worse mistake, and that method does it
less often. It also needs no extra model. With only 12 layouts, mostly all right or all wrong, these
differences are not certain.

How the image model is checked matters more than the model. On the practice layouts it scored 204 of
204 with a random split, but 248 of 408 when each layout was kept out of its own training.

```bash
python -m eval.page_type_accuracy --pages 9
pip install -r requirements-train.txt
python -m dl.train_page_type
```

Add `--random` or `--unseen` to the last command for the other two scores.

## Where things are

| Folder | What it holds |
| --- | --- |
| `ui/` | Officer's screen (Streamlit) |
| `api/` | FastAPI routes and database |
| `dl/` | OCR and reading values from documents |
| `agent/` | Policy rule and memo template |
| `data/` | Fake salary slip generators and samples |
| `eval/` | Scoring how well slips are read |
| `docs/` | Sample policy |
| `tests/` | Tests |

## Known limits

- No login: the officer's name is typed in, so the log cannot prove who acted. Do not put this online yet.
- The page type check is weak on new layouts (see above). It is a warning, not a safeguard.
- Pages turned sideways, and labels in Marathi or Hindi, have not been tested.
- The new EMI uses the reducing balance method. Some lenders use a flat rate, which costs more.
- The amount, rate and months cannot be edited after an application is created.
- The 40% limit is made up, not a real patpedhi's rule.
- OCR uses a ready-made model. The risk model demo, RAG and agent come later.
