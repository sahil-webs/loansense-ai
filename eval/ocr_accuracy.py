"""Score the salary slip reader. Run: python -m eval.ocr_accuracy

For each field there are three outcomes:
  correct    the right value
  not found  the officer types it in: slower, but safe
  wrong      a wrong value: dangerous if nobody notices
"""
import argparse
import os
import random
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from statistics import median

from api.applications import MIN_CONFIDENCE
from data import slips
from dl import ocr
from dl.fields import extract_fields

GROUPS = {"practice": slips.PRACTICE, "unseen": slips.UNSEEN}
CONDITIONS = ["clean", "scan", "photo"]


def score(job):
    """Read many slips of one layout in one condition."""
    group, layout, condition, how_many = job
    ocr.THREADS = 1
    rng = random.Random(f"{layout}-{condition}")  # the same slips every run
    results, seconds = [], []
    for _ in range(how_many):
        slip = slips.random_slip(rng)
        picture = slips.damage(slips.to_picture(GROUPS[group][layout](slip)), condition, rng)
        start = time.perf_counter()
        rows = ocr.read_image(picture)
        seconds.append(time.perf_counter() - start)
        for name, found in extract_fields(rows).items():
            truth = getattr(slip, name)
            outcome = ("not found" if found.value is None
                       else "correct" if found.value == truth else "wrong")
            results.append((name, outcome, truth, found))
    return job, results, seconds


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slips", type=int, default=5, help="slips per layout and condition")
    parser.add_argument("--group", choices=GROUPS, help="score only one group")
    args = parser.parse_args()
    how_many = args.slips
    jobs = [(group, layout, condition, how_many)
            for group in ([args.group] if args.group else GROUPS) for layout in GROUPS[group] for condition in CONDITIONS]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        scored = list(pool.map(score, jobs))

    by_condition, by_layout, wrong, times = defaultdict(Counter), defaultdict(Counter), [], []
    totals = defaultdict(Counter)
    for (group, layout, condition, _), results, seconds in scored:
        times += seconds
        for name, outcome, truth, found in results:
            by_condition[f"{group}, {condition}, {name}"][outcome] += 1
            totals[group][outcome] += 1
            totals[group]["needs check"] += (
                found.value is not None and found.confidence < MIN_CONFIDENCE)
            by_layout[f"{group}, {layout}, {name}"][outcome] += 1
            if outcome == "wrong":
                wrong.append(f"{layout} {condition} {name}: expected {truth}, "
                             f"got {found.value} (confidence {found.confidence:.2f})")
    for title, table in [("By condition", by_condition), ("By layout", by_layout)]:
        print(f"\n{title:36} {'correct':>9} {'not found':>9} {'wrong':>6}")
        for key, count in table.items():
            print(f"{key:36} {count['correct']:4}/{count.total():<4}"
                  f" {count['not found']:9} {count['wrong']:6}")
    for group, count in totals.items():
        fields = count["correct"] + count["not found"] + count["wrong"]
        print(f"\n{group}: {count['correct']} of {fields} correct, {count['not found']} not found, "
              f"{count['wrong']} wrong. {count['needs check']} found but flagged for a check.")
    print(f"\nTypical time per page on one CPU core: {median(times):.2f} s")
    print("Wrong values:", *(wrong or ["none"]), sep="\n  ")


if __name__ == "__main__":
    main()
