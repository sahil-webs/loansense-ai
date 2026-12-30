"""Compare ways to search the policy. Run: python -m eval.policy_search

The app uses meaning search. Keyword and hybrid search are here because they were tried and did worse.
"""
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np

from rag.policy import get_clauses
from rag.search import meaning_scores, search, searchable

QUESTIONS = json.loads(Path(__file__).with_name("policy_questions.json").read_text(encoding="utf-8"))


RRF_K = 60  # the usual value: it softens the lead of the first few places
STOPWORDS = set("a an and are as at be been by can could do does did for from had has have he her his how "
                "i if in into is it its my no not of on or our she so some someone t s that the their "
                "them there they this to was we were what when where which who why will with would "
                "you your".split())


def words(text: str) -> list[str]:
    found = re.findall(r"[a-z0-9]+", text.lower().replace(",", ""))
    return [word for word in found if word not in STOPWORDS]


def keyword_scores(question: str) -> np.ndarray:
    """BM25: a rare word counts more, a repeated word counts less each time, long texts count less."""
    texts = [Counter(words(searchable(clause))) for clause in get_clauses()]
    lengths = [text.total() for text in texts]
    average = sum(lengths) / len(texts)
    scores = np.zeros(len(texts))
    for word in set(words(question)):
        containing = sum(word in text for text in texts)
        rarity = math.log(1 + (len(texts) - containing + 0.5) / (containing + 0.5))
        for i, text in enumerate(texts):
            count = text[word]
            scores[i] += rarity * count * 2.5 / (
                count + 1.5 * (0.25 + 0.75 * lengths[i] / average))
    return scores


def hybrid_scores(question: str) -> np.ndarray:
    """Reciprocal rank fusion: add 1 / (60 + place) from each ranking.

    It uses places because the two kinds of score are on different scales.
    """
    total = np.zeros(len(get_clauses()))
    for scores in (keyword_scores(question), meaning_scores(question)):
        places = np.empty(len(scores))
        places[np.argsort(-scores, kind="stable")] = np.arange(1, len(scores) + 1)
        total += 1 / (RRF_K + places)
    return total


def first_right_place(question: dict, scorer) -> int:
    found = [clause.number for clause in search(question["question"], None, scorer)]
    return min(found.index(number) + 1 for number in question["clauses"])


def main() -> None:
    questions = [q for q in QUESTIONS if q["clauses"]]
    print(f"{len(questions)} questions that the policy answers\n")
    print(f"{'':10}{'first':>8}{'top 3':>8}{'top 5':>8}{'top 8':>8}{'MRR':>8}")
    for name, scorer in [("keywords", keyword_scores), ("meaning", meaning_scores),
                         ("hybrid", hybrid_scores)]:
        places = [first_right_place(q, scorer) for q in questions]
        hits = "".join(f"{sum(p <= top for p in places):8}" for top in (1, 3, 5, 8))
        print(f"{name:10}{hits}{sum(1 / p for p in places) / len(places):8.3f}")
        for q, place in zip(questions, places):
            if place > 5:
                print(f"    missed: {q['question']} ({', '.join(q['clauses'])} was number {place})")


if __name__ == "__main__":
    main()
