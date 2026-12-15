"""BM25 search over chunks, plus a coverage score that says how much of the question a chunk explains."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .knowledge import Chunk
from .text import terms


@dataclass
class Hit:
    chunk: Chunk
    score: float
    coverage: float
    matched: list[str]
    missing: list[str]


class Index:
    """A small in-memory BM25 index. Fast enough for a few thousand sections, no dependencies."""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self._tf = [Counter(terms(c.search_text)) for c in chunks]
        self._len = [sum(tf.values()) for tf in self._tf]
        self._avg = (sum(self._len) / len(self._len)) if self._len else 0.0
        self._df: Counter[str] = Counter()
        for tf in self._tf:
            self._df.update(tf.keys())

    def idf(self, term: str) -> float:
        n, df = len(self.chunks), self._df.get(term, 0)
        return math.log(1 + (n - df + 0.5) / (df + 0.5))

    def _bm25(self, query: list[str], i: int) -> float:
        tf, length, score = self._tf[i], self._len[i], 0.0
        for term in query:
            f = tf.get(term, 0)
            if f:
                norm = f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / (self._avg or 1)))
                score += self.idf(term) * norm
        return score

    def search(self, question: str, k: int = 3) -> list[Hit]:
        """Best `k` chunks for the question, best first. Chunks that share no word are left out."""
        query = list(dict.fromkeys(terms(question)))
        if not query or not self.chunks:
            return []
        # A word no section uses weighs as much as an average known word of the question: enough that
        # "ship to Argentina" is not answered by a page about shipping, not so much that one stray word
        # ("my house", "Valparaíso") sinks an otherwise well covered question.
        known = [self.idf(t) for t in query if t in self._df]
        unknown_weight = (sum(known) / len(known)) if known else 1.0
        weights = {t: self.idf(t) if t in self._df else unknown_weight for t in query}
        total = sum(weights.values()) or 1.0
        hits: list[Hit] = []
        for i, chunk in enumerate(self.chunks):
            score = self._bm25(query, i)
            if score <= 0:
                continue
            matched = [t for t in query if t in self._tf[i]]
            missing = [t for t in query if t not in self._tf[i]]
            coverage = sum(weights[t] for t in matched) / total
            hits.append(Hit(chunk, score, coverage, matched, missing))
        hits.sort(key=lambda h: (h.score * h.coverage, h.score), reverse=True)
        return hits[:k]
