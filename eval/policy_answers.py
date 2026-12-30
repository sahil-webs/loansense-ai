"""Score the written answers. This calls the Claude API 51 times, which costs money.

Run: python -m eval.policy_answers
"""
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from eval.policy_search import QUESTIONS
from rag.answer import answer, get_client


def outcome(question: dict) -> str:
    result = answer(question["question"])
    if result.status == "search_only":
        return "no answer written"
    if not question["clauses"]:
        return "correctly not found" if result.status == "not_found" else "ANSWERED WITHOUT A RULE"
    if result.status == "not_found":
        return "wrongly not found"
    right = {clause.number for clause in result.clauses} & set(question["clauses"])
    return "right clause cited" if right else "wrong clause cited"


def main() -> None:
    if get_client() is None:
        sys.exit("No key or sign-in for the Claude API was found.")
    answer(QUESTIONS[0]["question"])  # load the search model once, before the threads start
    with ThreadPoolExecutor(4) as pool:
        outcomes = list(pool.map(outcome, QUESTIONS))
    for name, count in Counter(outcomes).most_common():
        print(f"{name:25} {count}")
    for question, name in zip(QUESTIONS, outcomes):
        if name not in ("right clause cited", "correctly not found"):
            print(f"    {name}: {question['question']}")


if __name__ == "__main__":
    main()
