"""Look at the data with SQL before training. Run: python -m ml.explore"""
import sqlite3

import pandas as pd

from ml.data import load

QUESTIONS = {
    "How many people, and how many defaulted?":
        "SELECT COUNT(*) people, ROUND(100 * AVG(\"default\"), 1) default_percent FROM clients",
    "Are any rows repeated, ignoring the ID?":
        "SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT {all_but_id} FROM clients)) repeated"
        " FROM clients",
    "Does being late now matter?":
        "SELECT MAX(pay_1, 0) months_late, COUNT(*) people, ROUND(100 * AVG(\"default\"), 1)"
        " default_percent FROM clients GROUP BY 1",
    "Does the credit limit matter?":
        "SELECT quarter, MIN(limit_bal) from_limit, MAX(limit_bal) to_limit,"
        " ROUND(100 * AVG(\"default\"), 1) default_percent FROM"
        " (SELECT *, NTILE(4) OVER (ORDER BY limit_bal) quarter FROM clients) GROUP BY quarter",
    "Do men (1) and women (2) differ?":
        "SELECT sex, COUNT(*) people, ROUND(100 * AVG(\"default\"), 1) default_percent"
        " FROM clients GROUP BY sex",
    "Do age groups differ?":
        "SELECT age / 10 * 10 age_from, COUNT(*) people, ROUND(100 * AVG(\"default\"), 1)"
        " default_percent FROM clients GROUP BY 1",
    "Which education codes are not in the documentation (only 1 to 4 are)?":
        "SELECT education, COUNT(*) people FROM clients GROUP BY education",
    "How many bills are negative or above the limit?":
        "SELECT SUM(bill_amt1 < 0) negative, SUM(bill_amt1 > limit_bal) above_limit FROM clients",
    "How many people had no bills at all?":
        "SELECT COUNT(*) people, ROUND(100 * AVG(\"default\"), 1) default_percent FROM clients"
        " WHERE MAX(bill_amt1, bill_amt2, bill_amt3, bill_amt4, bill_amt5, bill_amt6) <= 0",
}


def main() -> None:
    data = load()
    with sqlite3.connect(":memory:") as db:
        data.to_sql("clients", db, index=False)
        all_but_id = ", ".join(f'"{name}"' for name in data.columns if name != "id")
        for question, query in QUESTIONS.items():
            table = pd.read_sql(query.format(all_but_id=all_but_id), db)
            print(f"\n{question}\n{table.to_string(index=False)}")


if __name__ == "__main__":
    main()
