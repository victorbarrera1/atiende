"""Command line: init, ask, serve, gaps, teach, check, sections."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__, checks
from .bot import Bot, Reply
from .config import CONFIG_NAME, Config, load_config
from .inbox import Inbox
from .notify import webhook
from .teach import teach

STARTER_CONFIG = """# atiende settings. Every line is optional.
name = "{name}"
knowledge = "knowledge"   # folder of Markdown pages the bot may quote
language = "auto"         # "auto", "en" or "es"
min_coverage = 0.6        # share of the question a section must explain before the bot answers

[handoff]
# webhook_url = "https://hooks.slack.com/services/..."   # Slack, Discord, Mattermost, Google Chat...

[server]
allowed_origins = ["*"]   # the sites allowed to embed the widget
rate_limit = 20           # questions per visitor per minute

[llm]
# Leave model empty to answer by quoting your docs, with no API key.
# model = "gpt-4o-mini"                           # or "llama3.1:8b" with Ollama:
# base_url = "https://api.openai.com/v1"          # "http://localhost:11434/v1"
# api_key_env = "OPENAI_API_KEY"
"""

STARTER_PAGE = """<!-- url: https://example.com/help -->
# {name} help

Replace these pages with your own. Every `##` heading becomes a section the bot can quote and cite.

## Opening hours
We answer messages Monday to Friday, 9:00 to 18:00.

## How to contact a person
Ask the chat anything. If the answer isn't in these pages, it passes your question to the team.
"""


class Style:
    def __init__(self, stream):
        tty = hasattr(stream, "isatty") and stream.isatty()
        self.on = bool(os.environ.get("FORCE_COLOR")) or (tty and not os.environ.get("NO_COLOR"))

    def __call__(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.on else text


def _out() -> Style:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    return Style(sys.stdout)


def _bot(args, config: Config) -> Bot:
    notify = webhook(config.webhook_url, background=False) if config.webhook_url and args.notify else None
    return Bot.from_config(config, notify=notify, offline=args.offline)


def _print_reply(reply: Reply, c: Style, why: bool) -> None:
    if reply.answered:
        print(reply.text)
        for n, source in enumerate(reply.sources, 1):
            where = f"  {source.url}" if source.url else ""
            print(c("90", f"[{n}] {source.title} ({source.id}){where}"))
    else:
        print(c("33", reply.text))
        if reply.gap_id:
            print(c("90", f"handed to a person: gap {reply.gap_id}  (see `atiende gaps`)"))
    if why:
        print(c("90", f"why: {reply.reason}"))


def cmd_init(args) -> int:
    target = Path(args.folder)
    target.mkdir(parents=True, exist_ok=True)
    name = args.name or target.resolve().name.replace("-", " ").title() or "Support"
    files = {
        target / CONFIG_NAME: STARTER_CONFIG.format(name=name),
        target / "knowledge" / "help.md": STARTER_PAGE.format(name=name),
        target / "checks.json": json.dumps({"checks": []}, indent=2) + "\n",
    }
    for path, content in files.items():
        if path.exists():
            print(f"kept     {path}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"created  {path}")
    ignore = target / ".gitignore"
    lines = ignore.read_text(encoding="utf-8").splitlines() if ignore.exists() else []
    if ".atiende/" not in lines:
        ignore.write_text(
            "\n".join([*lines, "# customer questions stay out of git", ".atiende/"]) + "\n", "utf-8"
        )
    print('\nNext: put your help pages in knowledge/, then `atiende ask "..."` or `atiende serve`.')
    return 0


def cmd_ask(args, config: Config) -> int:
    c = _out()
    reply = _bot(args, config).ask(args.question, record=not args.no_record)
    if args.json:
        print(json.dumps(reply.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_reply(reply, c, args.why)
    return 0


def cmd_serve(args, config: Config) -> int:
    from .server import make_server

    bot = Bot.from_config(
        config,
        notify=webhook(config.webhook_url) if config.webhook_url else None,
        offline=args.offline,
    )
    server = make_server(bot, args.host, args.port)
    host, port = server.server_address[:2]
    mode = f"model {config.llm.model}" if bot.model else "quoting your docs (no model)"
    print(f"atiende {__version__}: {len(bot.index.chunks)} sections, {mode}")
    print(f"demo page   http://{host}:{port}/")
    print(f'widget      <script src="http://{host}:{port}/widget.js" defer></script>')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
    return 0


def cmd_gaps(args, config: Config) -> int:
    c = _out()
    inbox = Inbox(config.data_dir)
    gaps = inbox.open()
    closed = []
    if gaps and not args.keep:
        # Answers taught since a question was asked often cover it too. Close those (docs only, no model).
        bot = Bot.from_config(config, offline=True)
        for gap in gaps:
            reply = bot.ask(gap.question, record=False)
            if reply.answered and reply.sources:
                inbox.close(gap.id, reply.sources[0].id)
                closed.append(gap)
        gaps = [g for g in gaps if g not in closed]
    if args.json:
        print(json.dumps([g.__dict__ for g in gaps], ensure_ascii=False, indent=2))
        return 0
    for gap in closed:
        print(c("32", f"closed {gap.id}: your docs answer it now ({gap.question})"))
    if closed:
        print()
    if not gaps:
        print("No open gaps: every question so far was answered from your docs.")
        return 0
    print(c("1", f"{len(gaps)} question(s) your docs don't answer yet, most asked first:\n"))
    for gap in gaps:
        times = c("33", f"x{gap.count}")
        print(f"  {c('36', gap.id)}  {times}  {gap.question}")
        if gap.contacts:
            print(c("90", f"          waiting for a reply: {', '.join(gap.contacts)}"))
        if gap.closest:
            print(c("90", f"          closest section: {gap.closest}"))
    print(c("90", '\nAnswer one with: atiende teach <id> --answer "..."'))
    return 0


def cmd_teach(args, config: Config) -> int:
    c = _out()
    question = args.question
    if args.gap:
        gap = Inbox(config.data_dir).get(args.gap)
        if not gap:
            print(f"no gap with id {args.gap}; see `atiende gaps`", file=sys.stderr)
            return 2
        question = question or gap.question
    if not question:
        print("give a gap id or --question", file=sys.stderr)
        return 2
    answer = args.answer
    if answer is None:
        print(f"Answer for: {question}\n(end with Ctrl-D, or Ctrl-Z then Enter on Windows)")
        answer = sys.stdin.read()
    try:
        section = teach(config, question, answer, args.gap, args.title)
    except ValueError as exc:
        print(f"atiende: {exc}", file=sys.stderr)
        return 2
    print(c("32", f"Added {section}"))
    print(c("90", f"and a check in {config.checks.as_posix()} so it keeps being answered from there."))
    return 0


def cmd_check(args, config: Config) -> int:
    c = _out()
    items = checks.load(config.checks_file)
    if not items:
        print(f"No checks yet. `atiende teach` adds one per approved answer, or edit {config.checks}.")
        return 0
    results = checks.run(Bot.from_config(config, offline=args.offline), items)
    for r in results:
        mark = c("32", "PASS") if r.ok else c("31", "FAIL")
        detail = "" if r.ok else c("90", f"  expected {r.check.expect}, got {r.got}")
        print(f"{mark}  {r.check.question}{detail}")
    failed = sum(not r.ok for r in results)
    summary = f"\n{len(results) - failed}/{len(results)} checks pass"
    print(c("31" if failed else "32", summary))
    return 1 if failed else 0


def cmd_sections(args, config: Config) -> int:
    bot = Bot.from_config(config, offline=True)
    for chunk in bot.index.chunks:
        extra = f"  (+{len(chunk.asked)} asked)" if chunk.asked else ""
        print(f"{chunk.id}{extra}")
    print(f"\n{len(bot.index.chunks)} sections in {config.knowledge_dir}")
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="atiende",
        description="A support bot that answers only from your docs and hands everything else to a person.",
    )
    p.add_argument("--version", action="version", version=f"atiende {__version__}")
    p.add_argument("--config", help=f"path to the settings file (default: ./{CONFIG_NAME})")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("init", help="create a settings file, a knowledge folder and checks")
    s.add_argument("folder", nargs="?", default=".")
    s.add_argument("--name", help="your business or product name")

    s = sub.add_parser("ask", help="ask one question from the terminal")
    s.add_argument("question")
    s.add_argument("--offline", action="store_true", help="never call the model, quote the docs")
    s.add_argument("--json", action="store_true", help="print the API response")
    s.add_argument("--why", action="store_true", help="explain why it answered or handed off")
    s.add_argument("--no-record", action="store_true", help="don't add a handoff to the gaps")
    s.add_argument("--notify", action="store_true", help="send the webhook on a handoff")

    s = sub.add_parser("serve", help="run the API, the widget and a demo page")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--offline", action="store_true", help="never call the model, quote the docs")

    s = sub.add_parser("gaps", help="list the questions your docs don't answer yet")
    s.add_argument("--json", action="store_true")
    s.add_argument("--keep", action="store_true", help="don't close gaps the docs now answer")

    s = sub.add_parser("teach", help="approve an answer: it becomes a page section and a check")
    s.add_argument("gap", nargs="?", help="gap id from `atiende gaps`")
    s.add_argument("--question", help="the question, when there is no gap id")
    s.add_argument("--answer", help="the answer (read from stdin if left out)")
    s.add_argument("--title", help="section heading (default: the question)")

    s = sub.add_parser("check", help="re-ask every approved question; fails if one breaks")
    s.add_argument("--offline", action="store_true", help="never call the model, quote the docs")

    sub.add_parser("sections", help="list the sections the bot can cite")
    return p


COMMANDS = {
    "ask": cmd_ask,
    "serve": cmd_serve,
    "gaps": cmd_gaps,
    "teach": cmd_teach,
    "check": cmd_check,
    "sections": cmd_sections,
}


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "init":
        return cmd_init(args)
    try:
        config = load_config(args.config)
        return COMMANDS[args.command](args, config)
    except (FileNotFoundError, ValueError) as exc:
        print(f"atiende: {exc}", file=sys.stderr)
        return 2
