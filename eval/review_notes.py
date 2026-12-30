"""Print the AI notes for made-up cases, to be read by a person. It needs Ollama.

Run: python -m eval.review_notes
"""
from decimal import Decimal
from itertools import product

from agent.workflow import Case, workflow
from dl.credit_report import NO_HISTORY


def main() -> None:
    for emi, score, overdue in product(["5000", "15500"], ["750", "612", NO_HISTORY], ["0", "24000"]):
        case = Case("Test Person", Decimal(100000), Decimal(12), 24, (), (), {
            "gross_salary": "40000", "loan_emi": emi, "report_emi": emi, "existing_emi": emi,
            "credit_score": score, "overdue": overdue})
        print(f"\nEMI {emi}, score {score}, overdue {overdue}")
        # stream shows the state after every step, so tries that were not used are printed too.
        for step in workflow.stream({"case": case}):
            for name, change in step.items():
                if name == "explain_flags":
                    print("  AI:", *change["notes"], sep="\n     ")
                if name == "check_notes" and (change or {}).get("notes_problem"):
                    print("  NOT USED:", change["notes_problem"])


if __name__ == "__main__":
    main()
