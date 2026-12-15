"""Support checks: questions the bot must keep answering from the same section, or keep handing off."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

HANDOFF = "handoff"


@dataclass
class Check:
    question: str
    expect: str


@dataclass
class Result:
    check: Check
    got: str
    ok: bool


def load(file: str | Path) -> list[Check]:
    path = Path(file)
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw.get("checks", []) if isinstance(raw, dict) else []
    return [Check(str(i["question"]), str(i["expect"])) for i in items if "question" in i and "expect" in i]


def save(file: str | Path, checks: list[Check]) -> None:
    data = {"checks": [{"question": c.question, "expect": c.expect} for c in checks]}
    Path(file).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def add(file: str | Path, question: str, expect: str) -> bool:
    """Add a check, or update the expectation of the same question. Returns True if it was new."""
    checks = load(file)
    for check in checks:
        if check.question.strip().lower() == question.strip().lower():
            check.expect = expect
            save(file, checks)
            return False
    checks.append(Check(question.strip(), expect))
    save(file, checks)
    return True


def run(bot, checks: list[Check]) -> list[Result]:
    """Ask every question without recording gaps, and compare with what was expected."""
    results = []
    for check in checks:
        reply = bot.ask(check.question, record=False)
        got = reply.sources[0].id if reply.answered and reply.sources else HANDOFF
        if check.expect == HANDOFF:
            ok = not reply.answered
        else:
            ok = reply.answered and check.expect in [s.id for s in reply.sources]
        results.append(Result(check, got, ok))
    return results
