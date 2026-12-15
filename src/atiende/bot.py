"""The bot: answer from the knowledge folder with a citation, or hand the question to a person."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from . import knowledge, llm
from .config import EMPTY_EN, EMPTY_ES, Config
from .inbox import Inbox
from .search import Hit, Index
from .text import detect_language, sentences, terms

Notifier = Callable[[str], None]


@dataclass
class Source:
    id: str
    title: str
    url: str | None = None


@dataclass
class Reply:
    """What the customer sees, plus why the bot decided it."""

    answered: bool
    text: str
    language: str
    sources: list[Source] = field(default_factory=list)
    confidence: float = 0.0
    gap_id: str | None = None
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "answered": self.answered,
            "text": self.text,
            "language": self.language,
            "sources": [s.__dict__ for s in self.sources],
            "confidence": round(self.confidence, 3),
            "handoff": self.gap_id,
        }


def plain(markdown: str) -> str:
    """Markdown to readable plain text: links keep their address, emphasis and code marks go."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", markdown)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)[^)]*\)", r"\1 (\2)", text)
    text = re.sub(r"(\*\*|__|`)", "", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*[*+]\s+", "- ", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def excerpt(body: str, question: str, limit: int) -> str:
    """The whole section if it is short, otherwise its sentences that best match the question."""
    text = plain(body)
    if len(text) <= limit:
        return text
    wanted = set(terms(question))
    parts = sentences(text)
    ranked = sorted(range(len(parts)), key=lambda i: (-len(wanted & set(terms(parts[i]))), i))
    keep: list[int] = []
    size = 0
    for i in ranked:
        if size + len(parts[i]) > limit and keep:
            continue
        keep.append(i)
        size += len(parts[i]) + 1
    return "\n".join(parts[i] for i in sorted(keep))


class Bot:
    def __init__(
        self,
        chunks: list[knowledge.Chunk],
        config: Config | None = None,
        model: llm.LLM | None = None,
        inbox: Inbox | None = None,
        notify: Notifier | None = None,
    ):
        self.config = config or Config()
        self.index = Index(chunks)
        self.model = model
        self.inbox = inbox
        self.notify = notify

    @classmethod
    def from_config(cls, config: Config, notify: Notifier | None = None, offline: bool = False) -> Bot:
        chunks = knowledge.load(config.knowledge_dir)
        model = None if offline or not config.llm.enabled else llm.LLM(config.llm)
        return cls(chunks, config, model, Inbox(config.data_dir), notify)

    def language(self, question: str) -> str:
        return detect_language(question) if self.config.language == "auto" else self.config.language

    def ask(self, question: str, record: bool = True) -> Reply:
        question = question.strip()[:1000]
        lang = self.language(question)
        if not terms(question):
            return Reply(
                False,
                EMPTY_ES if lang == "es" else EMPTY_EN,
                lang,
                reason="empty question",
            )
        hits = self.index.search(question, self.config.top_k)
        best = hits[0] if hits else None
        if not best or best.coverage < self.config.min_coverage or best.score < self.config.min_score:
            return self._handoff(question, lang, best, record, self._why(best))
        if self.model:
            usable = [h.chunk for h in hits if h.coverage >= self.config.min_coverage / 2]
            try:
                grounded = llm.answer(self.model, self.config.name, lang, question, usable)
            except llm.ModelError as exc:
                return self._extractive(question, lang, best, f"model unavailable ({exc}), quoted the docs")
            if grounded is None:
                return self._handoff(question, lang, best, record, "the model found no grounded answer")
            sources = [Source(c.id, c.title, c.url) for c in grounded.chunks]
            return Reply(
                True,
                grounded.text,
                lang,
                sources,
                best.coverage,
                reason="model answer with citations",
            )
        return self._extractive(question, lang, best, "quoted the best matching section")

    def _why(self, best: Hit | None) -> str:
        if not best:
            return "no section shares a word with the question"
        missing = ", ".join(best.missing) or "-"
        return f"best section covers {best.coverage:.0%} of the question (missing: {missing})"

    def _extractive(self, question: str, lang: str, best: Hit, reason: str) -> Reply:
        text = excerpt(best.chunk.body, question, self.config.max_answer_chars)
        source = Source(best.chunk.id, best.chunk.title, best.chunk.url)
        return Reply(True, text, lang, [source], best.coverage, reason=reason)

    def _handoff(self, question: str, lang: str, best: Hit | None, record: bool, reason: str) -> Reply:
        gap = None
        if record and self.inbox:
            gap = self.inbox.record(question, lang, best.chunk.id if best else None)
            if self.notify:
                times = f" (asked {gap.count} times)" if gap.count > 1 else ""
                self.notify(
                    f"atiende: a customer asked something the docs don't answer{times}:\n> {gap.question}"
                )
        confidence = best.coverage if best else 0.0
        return Reply(
            False,
            self.config.handoff_message(lang),
            lang,
            [],
            confidence,
            gap.id if gap else None,
            reason,
        )
