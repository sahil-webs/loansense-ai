# LoanSense AI

[![Tests](https://github.com/sahil-webs/loansense-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/sahil-webs/loansense-ai/actions/workflows/tests.yml)

A loan review assistant for a patpedhi (credit society). It reads a salary slip and a credit
report, checks policy rules, drafts a memo, and waits for the loan officer to decide.

**Fake data only.** Never use real member records, Aadhaar or PAN. The system advises; a person decides.

## What works now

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
on PostgreSQL, set `TEST_DATABASE_URL` to an empty database whose name
ends in `_test`. Everything in it is deleted.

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

## How well it reads credit reports

On 60 made-up reports (30 scans, 30 photos), it read every score, EMI total and overdue amount
correctly. These use the same layout the reader was written for, so this does not show how it would do
on a real report. Run it with `python -m eval.credit_report_accuracy`.

## How well it searches the policy

51 questions, written before the search was built. The policy answers 41 of them. This is how often the
right clause was found:

| Search | First | In the top 5 |
| --- | --- | --- |
| Keywords (BM25) | 14 | 25 |
| **Meaning (embeddings)** | 25 | 38 |
| Hybrid (both, joined by rank) | 20 | 32 |

Hybrid search is often recommended, but it was worse here: officers rarely use the policy's own words, so
the keyword ranking pulls good results down. The app uses meaning search. The policy and the questions have
the same author, so expect lower scores on real questions.

Search alone cannot tell that the policy has no answer: "How do I reset my app password?" also has a closest
clause. That needs the written answers.

```bash
python -m eval.policy_search
```

## How well it answers policy questions

The written answers were tested once on the same 51 questions. The prompt was tuned on 18 other questions.

| | Qwen 3.5 4B (default) | Qwen 3.5 2B |
| --- | --- | --- |
| Right clause named, of 41 | 36 | 25 |
| Wrong clause named | 0 | 0 |
| Gave up although the policy answers | 5 | 16 |
| Correctly said "not found", of 10 | 9 | 10 |
| Middle time per answer, 4 processor cores | 9 s | 4 s |

The tenth "not found" answer of the 4B model said that the policy does not cover the question, but named clauses
anyway. All its other answers on this test were read by hand and agree with the policy. In tuning it
did make a mistake: it refused a six-week-old salary slip although the limit is two months. So the app
always shows the clause beside the answer.

Asking the model to write its answer *before* listing its sources mattered most. With the sources first, small
models often wrote a correct answer beside an empty list.

```bash
python -m eval.policy_answers
```

### Turn on written answers

This is free. Install [Ollama](https://ollama.com/download), then download the model once (about 3 GB):

```bash
ollama pull qwen3.5:4b
```

It needs about 5 GB of free memory. On a computer with 8 GB in total, pull `qwen3.5:2b` and set
`LOANSENSE_MODEL=qwen3.5:2b` before starting the API. Without Ollama, the app shows the closest clauses.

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
| `ui/` | Officer's screen (Streamlit) |
| `api/` | FastAPI routes, sign in and database |
| `migrations/` | Database changes, in order (Alembic) |
| `dl/` | OCR and reading values from documents |
| `agent/` | Policy rules, review workflow, memo and practice agent |
| `data/` | Fake salary slip and credit report generators, and samples |
| `rag/` | Policy search and written answers |
| `ml/` | Risk model demo: data, training and scores |
| `eval/` | Scoring how well documents are read |
| `docs/` | Sample policy and risk model report |
| `tests/` | Tests |

## Known limits

- Do not put this online yet. It has no HTTPS, and no limit on requests from one address.
- Five wrong passwords lock an account for 15 minutes. This slows down guessing, but it also lets
  someone lock an officer out on purpose.
- Uploaded files are not encrypted, and nobody can reset their own password yet.
- The page type check is weak on new layouts (see above). It is a warning, not a safeguard.
- Pages turned sideways, and labels in Marathi or Hindi, have not been tested.
- The new EMI uses the reducing balance method. Some lenders use a flat rate, which costs more.
- The amount, rate and months cannot be edited after an application is created.
- The 40% limit and the score of 700 are made up, not a real patpedhi's rules.
- The credit report is our own fake layout, not the design of any real bureau. The reader has only seen
  this one layout. A real lender gets reports from a bureau it is a member of, with the applicant's consent.
- Matching EMI totals do not prove that no loan is hidden: loans from people or lenders outside the
  bureau appear in neither document.
- AI text can be wrong: the policy answers and the notes in the memo. Neither is used in a rule check.
- With Docker, the API looks for Ollama on the host computer. This has not been tested yet.
- Most policy clauses are only for reading. The app checks the ones listed at the top of the policy.
- OCR, policy search and the written text use ready-made models.
