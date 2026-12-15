import json

import pytest

from atiende import checks
from atiende.bot import Bot
from atiende.inbox import Inbox
from atiende.teach import teach, write_answer


def test_taught_answer_is_answered_checked_and_closes_the_gap(site):
    bot = Bot.from_config(site, offline=True)
    question = "Do you sell gift cards?"
    gap = bot.ask(question).gap_id
    section = teach(site, question, "Yes, digital gift cards from $10.000.", gap)
    assert section == "answers.md#do-you-sell-gift-cards"
    assert Inbox(site.data_dir).open() == []

    reply = Bot.from_config(site, offline=True).ask("do you have gift cards?")
    assert reply.answered and reply.sources[0].id == section

    saved = json.loads(site.checks_file.read_text(encoding="utf-8"))
    assert saved == {"checks": [{"question": question, "expect": section}]}


def test_answers_file_is_plain_markdown(site):
    write_answer(site.knowledge_dir, "can I pay --> with cash?", "Yes, on pickup.")
    text = (site.knowledge_dir / "answers.md").read_text(encoding="utf-8")
    assert "## Can I pay with cash?" in text
    assert "<!-- asked: can I pay with cash? -->" in text
    assert text.rstrip().endswith("Yes, on pickup.")


def test_teach_needs_both_parts(site):
    with pytest.raises(ValueError):
        write_answer(site.knowledge_dir, "question", "   ")


def test_checks_pass_fail_and_handoff(site):
    items = [
        checks.Check("How long does delivery take?", "shipping.md#how-long-does-delivery-take"),
        checks.Check("Can I return a product?", "shipping.md#shipping-cost"),
        checks.Check("Do you take crypto?", checks.HANDOFF),
        checks.Check("How much does shipping cost?", checks.HANDOFF),
    ]
    results = checks.run(Bot.from_config(site, offline=True), items)
    assert [r.ok for r in results] == [True, False, True, False]
    assert results[1].got == "returns.md#can-i-return-a-product"
    assert Inbox(site.data_dir).open() == []  # checks never record gaps


def test_add_updates_the_same_question(tmp_path):
    file = tmp_path / "checks.json"
    assert checks.add(file, "Q one?", "a.md#x")
    assert not checks.add(file, "q ONE?", "a.md#y")
    assert [(c.question, c.expect) for c in checks.load(file)] == [("Q one?", "a.md#y")]
    assert checks.load(tmp_path / "missing.json") == []
