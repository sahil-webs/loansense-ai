# LoanSense AI

A loan review assistant for a patpedhi (credit society). It reads a salary slip, checks a
policy rule, drafts a memo, and waits for the loan officer to decide.

**Fake data only.** Never use real member records, Aadhaar or PAN. The system advises; a person decides.

## What works now

1. Create an application with the loan amount, interest rate and months.
2. Upload a salary slip: a typed or scanned PDF, a photo (PNG, JPG) or a text file. OCR reads scans
   and photos on your own computer.
3. Correct any wrong value. The original value is kept. Values that are missing or hard to read must
   be checked before the review can run.
4. Run the review. It calculates the new EMI, checks that all EMIs together are at most 40% of
   salary, shows the policy clause, and drafts a memo.
5. Approve or reject, with a reason. Every change is logged.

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

Measured on fake slips with simulated scanning, blur, tilt and shadow, 10 for each layout and condition.

| Layouts | Values read correctly | Not found | Wrong |
| --- | --- | --- | --- |
| 3 practice layouts, used while writing the reader | 179 of 180 | 1 | 0 |
| 4 unseen layouts, made after the reader was frozen | 114 of 240 | 126 | 0 |

The reader fails completely on two unseen layouts: one with a "year to date" column, and one with
values below their labels. These are not real slips or real photos, so expect different results on those.

Run it again with `python -m eval.ocr_accuracy --slips 10`.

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
- It does not check that a file really is a salary slip.
- Pages turned sideways, and labels in Marathi or Hindi, have not been tested.
- The new EMI uses the reducing balance method. Some lenders use a flat rate, which costs more.
- The amount, rate and months cannot be edited after an application is created.
- The 40% limit is made up, not a real patpedhi's rule.
- OCR uses a ready-made model. The page classifier, risk model demo, RAG and agent come later.
