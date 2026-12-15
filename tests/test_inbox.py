import json
import threading

from atiende.inbox import MAX_VARIANTS, Inbox, gap_id, similar


def test_same_words_same_gap():
    assert gap_id("Do you sell gift cards?") == gap_id("gift cards, do you SELL them")
    assert gap_id("Do you sell gift cards?") != gap_id("Do you sell coffee?")


def test_record_counts_repeats_and_redacts(tmp_path):
    inbox = Inbox(tmp_path)
    first = inbox.record("Do you sell gift cards? mail me at ana@x.cl", "en")
    second = inbox.record("do you sell gift cards? mail me at bob@x.cl", "en")
    assert first.id == second.id and second.count == 2
    assert "ana@x.cl" not in first.question and "[email]" in first.question
    assert "ana@x.cl" not in (tmp_path / "gaps.json").read_text(encoding="utf-8")


def test_contacts_and_closing(tmp_path):
    inbox = Inbox(tmp_path)
    gap = inbox.record("Do you sell gift cards?", "en")
    inbox.add_contact(gap.id, "ana@x.cl")
    inbox.add_contact(gap.id, "ana@x.cl")
    assert inbox.get(gap.id).contacts == ["ana@x.cl"]
    assert inbox.add_contact("nope", "ana@x.cl") is None
    inbox.close(gap.id, "answers.md#gift-cards")
    assert inbox.open() == []
    assert inbox.get(gap.id).answered_in == "answers.md#gift-cards"
    again = inbox.record("Do you sell gift cards?", "en")
    assert again.status == "open" and again.count == 1


def test_most_asked_first(tmp_path):
    inbox = Inbox(tmp_path)
    inbox.record("Do you take crypto?", "en")
    inbox.record("Do you sell gift cards?", "en")
    inbox.record("Do you sell gift cards?", "en")
    assert [g.question for g in inbox.open()] == ["Do you sell gift cards?", "Do you take crypto?"]


def test_threads_do_not_lose_counts(tmp_path):
    inbox = Inbox(tmp_path)
    threads = [threading.Thread(target=inbox.record, args=("Do you take crypto?", "en")) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert inbox.open()[0].count == 20
    json.loads((tmp_path / "gaps.json").read_text(encoding="utf-8"))


def test_new_wordings_count_for_the_open_question(tmp_path):
    inbox = Inbox(tmp_path)
    first = inbox.record("Do you sell gift cards?", "en")
    again = inbox.record("do you sell gift cards for christmas?", "en")
    other = inbox.record("Do you sell decaf coffee?", "en")
    assert again.id == first.id and again.count == 2
    assert again.variants == ["do you sell gift cards for christmas?"]
    assert other.id != first.id


def test_variants_are_capped_and_unique(tmp_path):
    inbox = Inbox(tmp_path)
    inbox.record("gift cards price", "en")
    for n in range(10):
        inbox.record(f"gift cards price option{n}", "en")
    inbox.record("GIFT CARDS PRICE OPTION0", "en")
    gap = inbox.open()[0]
    assert gap.count == 12 and len(gap.variants) == MAX_VARIANTS


def test_similar():
    assert similar("Do you sell gift cards?", "gift cards") >= 0.6
    assert similar("Do you sell gift cards?", "Do you sell coffee?") < 0.6
    assert similar("hi", "hello") == 0.0
