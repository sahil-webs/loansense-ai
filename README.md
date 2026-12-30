# LoanSense AI

[![Tests](https://github.com/sahil-webs/loansense-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/sahil-webs/loansense-ai/actions/workflows/tests.yml)

A loan review assistant for a patpedhi (credit society). It reads a salary slip and a credit
report, checks policy rules, drafts a memo, and waits for the loan officer to decide.

**Fake data only.** Never use real member records, Aadhaar or PAN. The system advises; a person decides.

<img src="docs/images/sign_in.png" width="720" alt="The sign-in page, with a salary slip and a credit report that show different EMIs">

<img src="docs/images/review.png" width="720" alt="A finished review: one rule needs closer review, two are OK, with a draft memo and AI notes">

Here the salary slip showed an EMI of Rs. 12,000, but the credit report showed Rs. 15,500. The app does not guess:

<img src="docs/images/hidden_loan.png" width="720" alt="A warning that the slip and the credit report show different EMIs">

## Results

| Part | Result | Weak point |
| --- | --- | --- |
| Reading slips | 143 of 240 values on 5 unseen layouts, 1 wrong | 96 values not found, so the officer types them |
| Page type check | 9 of 81 wrong pages accepted | 9 of 27 good slips need a click to confirm |
| Credit report | 180 of 180 values | Only one layout, made by us |
| Policy search | Right clause in the top 5 for 38 of 41 questions | 3 missed, including one that asks about "CIBIL" |
| Policy answers | Right clause named for 36 of 41, none wrong | Gives up on 5 |
| Risk model demo | ROC-AUC 0.783 | Wrongly flags 42% of good payers |

[How each part was measured](docs/evaluation.md) and the [risk model report](docs/risk_model.md).

**Built with** Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Streamlit, LangGraph, Ollama (Qwen 3.5), ONNX
Runtime, RapidOCR, PyTorch, XGBoost, MLflow, Docker and GitHub Actions.

## What it does

1. Create an application with the loan amount, interest rate and months.
2. Upload a salary slip: a typed or scanned PDF, a photo (PNG, JPG) or a text file. OCR reads scans
   and photos on your own computer.
3. If the page does not look like a salary slip, the app says so and the officer has to confirm.
4. Upload a credit report, after confirming that the applicant agreed. The app reads the score, active
   EMIs and overdue amount, and warns if the report is in another name.
5. If the slip and the report show different EMIs, the officer must find out why and enter the total.
   This catches loans that are not on the salary slip.
6. Correct any wrong value. The original value is kept. Values that are missing or hard to read must
   be checked before the review can run.
7. Run the review. It checks that all EMIs together are at most 40% of salary, that the credit score
   is at least 700, and that nothing is overdue. It shows the policy clauses and drafts a memo. If
   Ollama is on, AI notes say what to look into. No credit history is left for the officer to judge;
   it is not a low score.
8. Approve or reject, with a reason. Every change is logged with the signed-in user.

Officers can also **ask the policy** a question in plain words. The app finds the closest clauses. With
Ollama, a free AI model writes a short answer from those clauses and names them, or says that the policy
does not answer. All of this runs on your own computer, and nothing is sent out.

There is also a separate **risk model demo**: XGBoost on a public credit card dataset, with reasons for
each score. It never scores an applicant and is not part of any decision. See the
[model report](docs/risk_model.md).

<img src="docs/images/policy.png" width="720" alt="A policy question, a short answer, and the clause it came from">

Officers handle loans. Admins add and disable users, and cannot see or decide loans.

## Run it with Docker

This starts PostgreSQL, the API and the screen. You need Docker Desktop. Copy `.env.example` to `.env`,
write a password in it, then run:

```bash
docker compose up --build
```

In a second terminal, create the first admin:

```bash
docker compose exec api python -m api.create_user sahil admin
```

Open http://localhost:8501, sign in, and add an officer. Sign in as the officer to review loans.
`docker compose down` stops everything and keeps the data.

## Run it without Docker

This uses a SQLite file in `storage/`. Tested with Python 3.13. On Windows, activate with
`.venv\Scripts\activate` instead.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m api.create_user sahil admin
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

GitHub runs them on every push, on SQLite and PostgreSQL. On your computer they use SQLite. To run them
on PostgreSQL, set `TEST_DATABASE_URL` to an empty database whose name ends in `_test`. Everything in it is deleted.

## Turn on the AI text

This is free. Install [Ollama](https://ollama.com/download), then download the model once (about 3 GB):

```bash
ollama pull qwen3.5:4b
```

It needs about 5 GB of free memory. On a computer with 8 GB in total, pull `qwen3.5:2b` and set
`LOANSENSE_MODEL=qwen3.5:2b` before starting the API. Without Ollama, the app shows the
closest clauses and leaves the notes out of the memo.

With Docker, Ollama still runs on the computer itself. Put `LOANSENSE_MODEL` in `.env` if you need the smaller
model. On Linux, start Ollama with `OLLAMA_HOST=0.0.0.0` so that Docker can reach it, behind a firewall.

## The review workflow

```mermaid
flowchart TD
    A[Check documents] -->|missing| X[Stop and tell the officer]
    A --> B[Check values]
    B -->|unclear value| X
    B --> C[Run the rules: plain code]
    C -->|nothing flagged| F[Write memo]
    C -->|flags| D[AI explains each flag]
    D --> E[Check the notes: plain code]
    E -->|not usable: one more try| D
    E -->|good, or still not usable| F
    F --> G[Officer decides]
```

The steps are fixed, in a [LangGraph](https://github.com/langchain-ai/langgraph) graph (`agent/workflow.py`).

- **The AI cannot change a result.** It only explains flags. Notes that contain a new number or words such as
  "approve" are not shown.
- **It works without the AI.** If Ollama is off, the memo is written without notes.
- **Text from documents never reaches the AI.** It gets the rule results and policy clauses only, so
  instructions hidden in a slip have nothing to act on.
- **The officer decides in a separate step.** The state is kept in the database, not in the graph, so there is
  one source of truth and a review can wait for days.

`python -m eval.review_notes` prints the notes for 12 made-up cases, to be read by a person.

There is also a small practice agent, where the AI picks the steps itself. It has two tools, at most five steps,
and cannot see or change an application:

```bash
python -m agent.practice "Can someone who earns 40000 and pays an EMI of 12000 borrow 100000 for 24 months?"
```

## The risk model

ROC-AUC 0.783 on 5,993 people it never saw. It catches 79% of defaulters but wrongly flags 42% of good
payers. The [model report](docs/risk_model.md) covers the data, choices, fairness and limits.

```bash
pip install -r requirements-train.txt
python -m ml.explore
python -m ml.train
python -m ml.train --test
python -m mlflow ui --backend-store-uri sqlite:///storage/mlflow.db
```

`ml.explore` downloads the dataset (3 MB). The last one shows every training run.

## Where things are

| Folder | What it holds |
| --- | --- |
| `ui/` | The screens (Streamlit), their style and the [Mukta](https://fonts.google.com/specimen/Mukta) font |
| `api/` | FastAPI routes, sign in and database |
| `migrations/` | Database changes, in order (Alembic) |
| `dl/` | OCR and reading values from documents |
| `agent/` | Policy rules, review workflow, memo and practice agent |
| `data/` | Fake salary slip and credit report generators, and samples |
| `rag/` | Policy search and written answers |
| `ml/` | Risk model demo: data, training and scores |
| `eval/` | Scoring how well documents are read |
| `docs/` | Sample policy, evaluation and risk model report |
| `tests/` | Tests |

## Known limits

- Do not put this online yet. It has no HTTPS, and no limit on requests from one address.
- Five wrong passwords lock an account for 15 minutes. This slows down guessing, but it also lets
  someone lock an officer out on purpose.
- Uploaded files are not encrypted, and nobody can reset their own password yet.
- The page type check is weak on new layouts (see the evaluation). It is a warning, not a safeguard.
- Pages turned sideways, and labels in Marathi or Hindi, have not been tested.
- The new EMI uses the reducing balance method. Some lenders use a flat rate, which costs more.
- The amount, rate and months cannot be edited after an application is created.
- The 40% limit and the score of 700 are made up, not a real patpedhi's rules.
- The credit report is our own fake layout, not the design of any real bureau. The reader has only seen
  this one layout. A real lender gets reports from a bureau it is a member of, with the applicant's consent.
- Matching EMI totals do not prove that no loan is hidden: loans from people or lenders outside the
  bureau appear in neither document.
- AI text can be wrong: the policy answers and the notes in the memo. Neither is used in a rule check.
- Most policy clauses are only for reading. The app checks the ones listed at the top of the policy.
- OCR, policy search and the written text use ready-made models.
