# LoanSense AI

A loan review assistant for a patpedhi (credit society). It reads a salary slip, checks a
policy rule, drafts a memo, and waits for the loan officer to decide.

**Fake data only.** Never use real member records, Aadhaar or PAN. The system advises; a person decides.

## What works now

1. Create an application with the loan amount, interest rate and months.
2. Upload a typed salary slip (PDF or text). The system reads the gross salary and loan EMI.
3. Correct any wrong value. The original value is kept.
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

## Where things are

| Folder | What it holds |
| --- | --- |
| `ui/` | Officer's screen (Streamlit) |
| `api/` | FastAPI routes and database |
| `dl/` | Reading values from documents |
| `agent/` | Policy rule and memo template |
| `data/` | Fake salary slip generator and samples |
| `docs/` | Sample policy |
| `tests/` | Tests |

## Known limits

- No login: the officer's name is typed in, so the log cannot prove who acted. Do not put this online yet.
- Only slips with the labels "Gross Salary" and "Loan EMI" are read. Scanned slips need values typed in.
- The new EMI uses the reducing balance method. Some lenders use a flat rate, which costs more.
- The amount, rate and months cannot be edited after an application is created.
- The 40% limit is made up, not a real patpedhi's rule.
- No AI model is used yet. OCR, the risk model demo, RAG and the agent come in later phases.
