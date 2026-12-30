"""Score the credit report reader on pictures. Run: python -m eval.credit_report_accuracy"""
import argparse
import os
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal

from api.applications import MIN_CONFIDENCE
from data.credit_report import make_report, random_report
from data.slips import damage, to_picture
from dl import ocr
from dl.credit_report import NO_HISTORY, read_credit_report


def score(job) -> Counter:
    condition, seed = job
    ocr.THREADS = 1
    rng = random.Random(f"{condition}-{seed}")
    report = random_report(rng)
    truth = {"credit_score": report.score or NO_HISTORY,
             "report_emi": Decimal(sum(loan.emi for loan in report.loans if loan.status == "Active")),
             "overdue": Decimal(sum(loan.overdue for loan in report.loans))}
    picture = damage(to_picture(make_report(report)), condition, rng)
    counts = Counter()
    for name, found in read_credit_report(ocr.read_image(picture)).fields.items():
        flagged = found.value is not None and found.confidence < MIN_CONFIDENCE
        outcome = ("not found" if found.value is None else "correct" if found.value == truth[name]
                   else "wrong, flagged" if flagged else "wrong, not flagged")
        counts[condition, name, outcome] += 1
    return counts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reports", type=int, default=30, help="reports per condition")
    count = parser.parse_args().reports
    jobs = [(condition, seed) for condition in ("scan", "photo") for seed in range(count)]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        total = sum(pool.map(score, jobs), Counter())
    for (condition, name, outcome), number in sorted(total.items()):
        print(f"{condition:6} {name:13} {outcome:19} {number}/{count}")


if __name__ == "__main__":
    main()
