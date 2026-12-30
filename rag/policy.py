"""Cut the policy into chunks: one numbered clause each, so every answer can name its clause."""
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

POLICY = Path(__file__).parents[1] / "docs" / "sample_policy.md"
HEADING = re.compile(r"## \d+\. (.+)")
CLAUSE = re.compile(r"(\d+\.\d+) (.+)")


@dataclass(frozen=True)
class Clause:
    number: str
    section: str
    text: str


def read_clauses(text: str) -> list[Clause]:
    clauses = []
    section = None
    for line in text.splitlines():
        line = line.strip()
        if heading := HEADING.fullmatch(line):
            section = heading[1]
        elif section and (start := CLAUSE.fullmatch(line)):
            clauses.append(Clause(start[1], section, start[2]))
        elif line and section:  # the clause goes on over more lines
            last = clauses.pop()
            clauses.append(Clause(last.number, last.section, f"{last.text} {line}"))
    return clauses


@lru_cache
def get_clauses() -> list[Clause]:
    return read_clauses(POLICY.read_text(encoding="utf-8"))
