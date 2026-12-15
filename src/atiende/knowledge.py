"""Load a folder of Markdown files and split it into sections the bot can cite."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .text import fold

_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
_COMMENT = re.compile(r"<!--\s*(.*?)\s*-->", re.S)
_FENCE = re.compile(r"^\s*(```|~~~)")

SUFFIXES = (".md", ".markdown", ".txt")


@dataclass
class Chunk:
    """One section of one document: the unit the bot searches, quotes and cites."""

    id: str
    source: str
    title: str
    body: str
    asked: list[str] = field(default_factory=list)
    url: str | None = None

    @property
    def search_text(self) -> str:
        """What retrieval sees: the title twice (titles are short and precise), the body and the aliases."""
        return "\n".join([self.title, self.title, self.body, *self.asked])


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")
    return slug or "section"


def _comments(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Remove HTML comments and return the `key: value` ones."""
    found: list[tuple[str, str]] = []
    for match in _COMMENT.finditer(text):
        key, sep, value = match.group(1).partition(":")
        if sep:
            found.append((key.strip().lower(), value.strip()))
    return _COMMENT.sub("", text), found


def parse_document(text: str, source: str) -> list[Chunk]:
    """Split one Markdown document into chunks at its level 2 and 3 headings."""
    doc_title = Path(source).stem.replace("-", " ").replace("_", " ").capitalize()
    doc_url: str | None = None
    sections: list[tuple[str, list[str]]] = [("", [])]
    in_fence = False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
        heading = None if in_fence else _HEADING.match(line)
        if (
            heading
            and len(heading.group(1)) == 1
            and len(sections) == 1
            and not _comments("\n".join(sections[0][1]))[0].strip()
        ):
            doc_title = heading.group(2)
            continue
        if heading and len(heading.group(1)) > 1:
            sections.append((heading.group(2), []))
            continue
        sections[-1][1].append(line)

    chunks: list[Chunk] = []
    seen: set[str] = set()
    for index, (heading, lines) in enumerate(sections):
        body, meta = _comments("\n".join(lines))
        if index == 0:
            doc_url = next((v for k, v in meta if k == "url"), None)
        body = re.sub(r"\n{3,}", "\n\n", body).strip()
        asked = [v for k, v in meta if k == "asked" and v]
        if not body:
            continue
        title = f"{doc_title} > {heading}" if heading else doc_title
        slug = slugify(heading or doc_title)
        anchor, n = slug, 2
        while anchor in seen:
            anchor, n = f"{slug}-{n}", n + 1
        seen.add(anchor)
        url = None
        if doc_url:
            url = f"{doc_url}#{slugify(heading)}" if heading else doc_url
        chunks.append(Chunk(f"{source}#{anchor}", source, title, body, asked, url))
    return chunks


def load(folder: str | Path) -> list[Chunk]:
    """Read every Markdown or text file under `folder`, sorted by path so ids are stable."""
    root = Path(folder)
    if not root.is_dir():
        raise FileNotFoundError(f"knowledge folder not found: {root}")
    chunks: list[Chunk] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUFFIXES):
        source = path.relative_to(root).as_posix()
        chunks.extend(parse_document(path.read_text(encoding="utf-8"), source))
    return chunks
