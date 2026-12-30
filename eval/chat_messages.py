"""Try the chatbot on short made-up conversations. It needs Ollama.

Run: python -m eval.chat_messages
"""
import json
import time
from pathlib import Path

from rag.chat import HELLO, Turn, reply
from rag.model import MODEL


def main() -> None:
    cases = json.loads(Path(__file__).with_suffix(".json").read_text())
    right, exact, policy, seconds = 0, 0, 0, []
    for case in cases:
        turns = []
        for message in case["messages"]:
            turns.append(Turn(role="user", content=message))
            start = time.perf_counter()
            result = reply(turns)
            seconds.append(time.perf_counter() - start)
            turns.append(Turn(role="assistant", content=result.text))
        if case["kind"] == "other":
            good = result.text == HELLO
        elif case["kind"] == "not_found":
            good = not result.by_ai and not result.emi
        elif case["kind"] == "policy":
            named = [clause.number for clause in result.clauses]
            good = result.by_ai and case["clause"] in named
            policy += 1
            exact += good and len(named) <= 2  # naming everything it was sent helps nobody
        elif case["emi"]:
            good = result.emi is not None and str(result.emi.new_emi) == case["emi"]
        else:  # a number is missing, so it must ask
            good = result.emi is None and "I also need" in result.text
        right += good
        if not good:
            print(f"WRONG: {case['messages'][-1]}\n   {result.text}")
    print(f"{MODEL}: {right} of {len(cases)} right, middle time {sorted(seconds)[len(seconds) // 2]:.1f} s")
    print(f"Named the right clause and at most one more: {exact} of {policy} policy questions")


if __name__ == "__main__":
    main()
