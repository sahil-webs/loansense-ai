"""Score the written answers. It needs Ollama. Run: python -m eval.policy_answers

It prints every answer, because only a person can judge whether the wording is right.
"""
import time
from collections import Counter

from eval.policy_search import QUESTIONS
from rag.answer import answer
from rag.model import MODEL


def outcome(question: dict, result) -> str:
    if result.status == "search_only":
        return "no answer written"
    if not question["clauses"]:
        return "correctly not found" if result.status == "not_found" else "ANSWERED WITHOUT A RULE"
    if result.status == "not_found":
        return "wrongly not found"
    right = {clause.number for clause in result.clauses} & set(question["clauses"])
    return "right clause cited" if right else "WRONG CLAUSE CITED"


def main() -> None:
    answer("Warm up")  # load the models, so that the times are fair
    outcomes = Counter()
    times = []
    for question in QUESTIONS:
        start = time.perf_counter()
        result = answer(question["question"])
        times.append(time.perf_counter() - start)
        name = outcome(question, result)
        outcomes[name] += 1
        cited = ", ".join(clause.number for clause in result.clauses)
        print(f"{name}: {question['question']}\n    {result.text} [{cited}]", flush=True)
    print(f"\n{MODEL}, middle time {sorted(times)[len(times) // 2]:.1f} s")
    for name, count in outcomes.most_common():
        print(f"{name:25} {count}")


if __name__ == "__main__":
    main()
