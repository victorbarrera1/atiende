"""Turn an approved answer into a new section of the knowledge folder, and pin it with a check."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from . import checks
from .inbox import Inbox
from .knowledge import parse_document

ANSWERS = "answers.md"
HEADER = "<!-- Answers approved with `atiende teach`. Edit them like any other page. -->\n# Answers\n"


def _one_line(text: str) -> str:
    return " ".join(text.replace("-->", "").split())


def write_answer(
    knowledge_dir: str | Path,
    question: str,
    answer: str,
    title: str | None = None,
    also: list[str] | None = None,
) -> str:
    """Append a section to answers.md and return its id. `also` adds other wordings of the question."""
    question, answer = _one_line(question), answer.strip()
    if not question or not answer:
        raise ValueError("both the question and the answer are needed")
    heading = _one_line(title or question)
    heading = heading[0].upper() + heading[1:]
    path = Path(knowledge_dir) / ANSWERS
    path.parent.mkdir(parents=True, exist_ok=True)
    current = path.read_text(encoding="utf-8") if path.exists() else HEADER
    stamp = date.today().isoformat()
    wordings = list(dict.fromkeys(w for w in [question, *(_one_line(a) for a in also or [])] if w))
    asked = "".join(f"<!-- asked: {w} -->\n" for w in wordings)
    section = f"\n## {heading}\n{asked}<!-- taught: {stamp} -->\n\n{answer}\n"
    text = current.rstrip("\n") + "\n" + section
    path.write_text(text, encoding="utf-8")
    return parse_document(text, ANSWERS)[-1].id


def teach(config, question: str, answer: str, gap_id: str | None = None, title: str | None = None) -> str:
    """Write the answer, add a check for it and close the gap. Returns the section id."""
    inbox = Inbox(config.data_dir)
    gap = inbox.get(gap_id) if gap_id else None
    also = [gap.question, *gap.variants] if gap else []
    section = write_answer(config.knowledge_dir, question, answer, title, also)
    checks.add(config.checks_file, question, section)
    if gap:
        inbox.close(gap.id, section)
    return section
