"""Find the policy clauses closest in meaning to a question."""
from functools import lru_cache

import numpy as np

from rag.embed import embed
from rag.policy import Clause, get_clauses


def searchable(clause: Clause) -> str:
    return f"{clause.section}. {clause.text}"


@lru_cache
def clause_vectors() -> np.ndarray:
    return embed([searchable(clause) for clause in get_clauses()])


def meaning_scores(question: str) -> np.ndarray:
    return clause_vectors() @ embed([question])[0]


def search(question: str, count: int | None, scorer=meaning_scores) -> list[Clause]:
    """Compare with every clause. With thousands of clauses, use a vector index such as pgvector."""
    best = np.argsort(-scorer(question), kind="stable")[:count]
    return [get_clauses()[i] for i in best]
