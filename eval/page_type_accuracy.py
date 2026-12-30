"""Score the page type check on pictures. Run: python -m eval.page_type_accuracy"""
import argparse
import os
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from data import pages
from dl import ocr
from dl.page_type import SALARY_SLIP, page_type

CONDITIONS = ["clean", "scan", "photo"]


def score(job):
    group, kind, name, count = job
    ocr.THREADS = 1
    rng = random.Random(f"eval-{name}")
    layout = getattr(pages, group)[kind][name]
    return Counter(page_type(ocr.read_image(pages.make_page(layout, CONDITIONS[i % 3], rng)))
                   for i in range(count))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", choices=["PRACTICE", "UNSEEN"], default="UNSEEN")
    parser.add_argument("--pages", type=int, default=6, help="pages per layout")
    args = parser.parse_args()
    group = getattr(pages, args.group)
    jobs = [(args.group, kind, name, args.pages) for kind in group for name in group[kind]]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        scored = list(pool.map(score, jobs))

    correct = blocked = slips = let_in = others = 0
    for (_, kind, name, count), guesses in zip(jobs, scored):
        correct += guesses[kind]
        if kind == SALARY_SLIP:
            slips += count
            blocked += count - guesses[kind]
        else:
            others += count
            let_in += guesses[SALARY_SLIP]
        print(f"{kind:15} {name:18} {guesses[kind]:3}/{count:<3} {dict(guesses)}")
    print(f"\nCorrect kind: {correct} of {slips + others}")
    print(f"Salary slips the officer had to confirm: {blocked} of {slips}")
    print(f"Other pages accepted as salary slips: {let_in} of {others}")


if __name__ == "__main__":
    main()
