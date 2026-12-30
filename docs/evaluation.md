# How well each part works

All documents, questions and people here are made up.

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

## The chatbot

The first version asked the AI to sort each message and pick out its numbers. On 16 short made-up conversations,
Qwen 3.5 2B got 6 wrong, such as treating "Can his wife sign as guarantor?" as small talk. The 4B model often
missed that "no other loans" means an EMI of 0. So plain code now does this step, and the AI only writes policy
answers.

The code was improved on 14 more conversations. Then it got 13 right out of 14 new ones. In the other one, the
officer wrote "take home" and "pays 6000 per month", and the chatbot asked for the salary and the EMI again.

The whole chatbot with the AI, on 17 conversations:

| | Qwen 3.5 4B (default) | Qwen 3.5 2B |
| --- | --- | --- |
| Right kind of answer, EMI or clause | 17 | 17 |
| Named the right clause and at most one more, of 8 | 8 | 7 |
| Middle time per message, 4 processor cores | 5 s | 2 s |

These 17 were also used while building, so expect lower scores on real questions. They check the clause, not every
word: asked about repaying after 4 months, the 2B model answered "Yes", but did not say clearly that there is a
charge. The larger test of policy answers above is the better guide.

```bash
python -m eval.chat_messages
```

## A slow AI because of an animation

While building the website, a review took over 110 seconds with the 2B model instead of 8. The page was the cause. Its
spinner made the browser redraw everything 60 times a second. That kept one of four processor cores busy, and the
AI needs them all. The page now shows a counter that changes once a second. This was measured on a computer without a
graphics card, where drawing is most expensive.
