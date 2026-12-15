from atiende.bot import Bot, excerpt, plain
from atiende.inbox import Inbox
from atiende.knowledge import load


def make_bot(site, **kwargs):
    return Bot(load(site.knowledge_dir), site, inbox=Inbox(site.data_dir), **kwargs)


def test_answers_with_the_section_and_its_link(site):
    reply = make_bot(site).ask("How long does delivery take?")
    assert reply.answered
    assert "2 to 5 business days" in reply.text
    assert "**" not in reply.text
    assert reply.sources[0].id == "shipping.md#how-long-does-delivery-take"
    assert reply.sources[0].url.endswith("#how-long-does-delivery-take")
    assert reply.gap_id is None


def test_hands_off_and_records_a_gap_when_unsure(site):
    bot = make_bot(site)
    reply = bot.ask("Do you ship to Argentina?")
    assert not reply.answered
    assert reply.text == site.handoff_en
    assert reply.sources == []
    assert reply.gap_id
    assert "argentin" in reply.reason
    gap = bot.inbox.get(reply.gap_id)
    assert gap.question == "Do you ship to Argentina?"
    assert gap.closest.startswith("shipping.md#")


def test_handoff_in_spanish(site):
    reply = make_bot(site).ask("¿Venden tarjetas de regalo?")
    assert not reply.answered
    assert reply.language == "es"
    assert reply.text == site.handoff_es


def test_fixed_language_setting(site):
    site.language = "es"
    assert make_bot(site).ask("Do you sell gift cards?").text == site.handoff_es


def test_empty_question_is_not_a_gap(site):
    bot = make_bot(site)
    reply = bot.ask("hi!")
    assert not reply.answered and reply.gap_id is None
    assert bot.inbox.open() == []


def test_record_false_leaves_no_gap(site):
    bot = make_bot(site)
    assert bot.ask("Do you sell gift cards?", record=False).gap_id is None
    assert bot.inbox.open() == []


def test_notify_on_handoff_with_a_count(site):
    messages = []
    bot = make_bot(site, notify=messages.append)
    bot.ask("Do you sell gift cards?")
    bot.ask("do you SELL gift cards")
    assert len(messages) == 2
    assert "asked 2 times" in messages[1]


def test_threshold_is_configurable(site):
    site.min_coverage = 0.4
    assert make_bot(site).ask("Do you ship to Argentina?").answered


def test_reply_to_dict(site):
    data = make_bot(site).ask("How much is shipping?").to_dict()
    assert set(data) == {"answered", "text", "language", "sources", "confidence", "handoff"}
    assert data["sources"][0]["id"] == "shipping.md#shipping-cost"


def test_plain_markdown():
    text = plain("See **this** [page](https://a.test/x) and `code`.\n* item\n### Small")
    assert text == "See this page (https://a.test/x) and code.\n- item\nSmall"


def test_excerpt_keeps_best_sentences_in_order():
    body = " ".join(f"Filler sentence number {i}." for i in range(30)) + " Refunds take 5 days. More filler."
    text = excerpt(body, "how long do refunds take", 120)
    assert "Refunds take 5 days." in text
    assert len(text) <= 140
