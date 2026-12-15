"""The gap inbox: every question the bot handed to a person, merged when it was asked again."""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .text import redact, terms


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def gap_id(question: str) -> str:
    """Questions with the same content words share an id, whatever their order or punctuation."""
    key = " ".join(sorted(set(terms(question)))) or question.strip().lower()
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:6]


def similar(a: str, b: str) -> float:
    """How alike two questions are: shared content words over all content words (0 to 1).
    One question's words all inside the other's (two or more) counts as similar enough."""
    x, y = set(terms(a)), set(terms(b))
    if not x or not y:
        return 0.0
    score = len(x & y) / len(x | y)
    if len(x & y) >= 2 and (x <= y or y <= x):
        score = max(score, MERGE_AT)
    return score


MERGE_AT = 0.6
MAX_VARIANTS = 5


@dataclass
class Gap:
    id: str
    question: str
    language: str
    first_asked: str
    last_asked: str
    count: int = 1
    contacts: list[str] = field(default_factory=list)
    closest: str | None = None
    status: str = "open"
    answered_in: str | None = None
    variants: list[str] = field(default_factory=list)


class Inbox:
    """Gaps stored as one JSON file in the data folder. Safe to share between server threads."""

    def __init__(self, folder: str | Path):
        self.file = Path(folder) / "gaps.json"
        self._lock = threading.Lock()

    def _read(self) -> dict[str, Gap]:
        if not self.file.exists():
            return {}
        raw = json.loads(self.file.read_text(encoding="utf-8"))
        return {key: Gap(**value) for key, value in raw.items()}

    def _write(self, gaps: dict[str, Gap]) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        data = {key: asdict(gap) for key, gap in gaps.items()}
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self.file)

    def record(self, question: str, language: str, closest: str | None = None) -> Gap:
        """Add a question, or count it again if the same gap is already open."""
        with self._lock:
            gaps = self._read()
            text = redact(question.strip())[:500]
            key = gap_id(text)
            gap = gaps.get(key)
            if not gap or gap.status != "open":
                # A new wording of an open question counts for that question.
                scored = [(similar(text, g.question), g) for g in gaps.values() if g.status == "open"]
                score, best = max(scored, key=lambda pair: pair[0], default=(0.0, None))
                gap = best if score >= MERGE_AT else None
            if gap:
                gap.count += 1
                gap.last_asked = now()
                known = [gap.question.lower(), *(v.lower() for v in gap.variants)]
                if text.lower() not in known and len(gap.variants) < MAX_VARIANTS:
                    gap.variants.append(text)
            else:
                stamp = now()
                gap = Gap(key, text, language, stamp, stamp, closest=closest)
            gaps[gap.id] = gap
            self._write(gaps)
            return gap

    def add_contact(self, key: str, contact: str) -> Gap | None:
        """Attach the customer's email (or other contact) so a person can reply."""
        contact = contact.strip()[:200]
        with self._lock:
            gaps = self._read()
            gap = gaps.get(key)
            if not gap or not contact:
                return None
            if contact not in gap.contacts:
                gap.contacts.append(contact)
            self._write(gaps)
            return gap

    def get(self, key: str) -> Gap | None:
        with self._lock:
            return self._read().get(key)

    def open(self) -> list[Gap]:
        """Open gaps, the most asked first."""
        with self._lock:
            gaps = [g for g in self._read().values() if g.status == "open"]
        return sorted(gaps, key=lambda g: (g.count, g.last_asked), reverse=True)

    def close(self, key: str, answered_in: str) -> Gap | None:
        with self._lock:
            gaps = self._read()
            gap = gaps.get(key)
            if not gap:
                return None
            gap.status, gap.answered_in = "answered", answered_in
            self._write(gaps)
            return gap
