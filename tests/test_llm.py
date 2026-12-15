from atiende.bot import Bot
from atiende.config import LLMSettings
from atiende.http import HTTPError
from atiende.knowledge import Chunk, load
from atiende.llm import LLM, ground, numbers_backed

A = Chunk("a.md#price", "a.md", "Price", "Shipping costs $3.990 and takes 2 to 5 days.")
B = Chunk("b.md#hours", "b.md", "Hours", "We open at 9:00.")


def reply_with(text):
    calls = []

    def transport(url, headers, payload, timeout):
        calls.append((url, headers, payload))
        return {"choices": [{"message": {"content": text}}]}

    return transport, calls


def test_ground_renumbers_citations_from_one():
    grounded = ground("We open at 9:00 [2].", [A, B])
    assert grounded.text == "We open at 9:00 [1]."
    assert grounded.chunks == [B]


def test_ground_rejects_handoff_and_uncited_answers():
    assert ground("HANDOFF", [A]) is None
    assert ground("Probably 3 days.", [A]) is None
    assert ground("It is [7].", [A]) is None
    assert ground("", [A]) is None


def test_numbers_must_come_from_cited_sources():
    assert numbers_backed("It costs $3.990, 2 to 5 days", [A])
    assert not numbers_backed("It costs $4.990", [A])
    assert ground("It costs $4.990 [1].", [A]) is None
    assert ground("We open at 9:00 [1].", [A]) is None  # the time is in B, not in the cited source


def test_bot_uses_the_model_and_its_citations(site, monkeypatch):
    monkeypatch.setenv("TEST_KEY", "sk-test")
    site.llm = LLMSettings(model="m", base_url="http://llm.test/v1", api_key_env="TEST_KEY")
    transport, calls = reply_with("Shipping is free over $30.000 [1].")
    bot = Bot(load(site.knowledge_dir), site, LLM(site.llm, transport))
    reply = bot.ask("How much does shipping cost?")
    assert reply.answered and reply.text == "Shipping is free over $30.000 [1]."
    assert reply.sources[0].id == "shipping.md#shipping-cost"
    url, headers, payload = calls[0]
    assert url == "http://llm.test/v1/chat/completions"
    assert headers == {"Authorization": "Bearer sk-test"}
    assert payload["temperature"] == 0
    assert "Shipping is free over $30.000" in payload["messages"][1]["content"]


def test_model_saying_handoff_hands_off(site):
    site.llm = LLMSettings(model="m")
    transport, _ = reply_with("HANDOFF")
    reply = Bot(load(site.knowledge_dir), site, LLM(site.llm, transport)).ask("How much does shipping cost?")
    assert not reply.answered


def test_model_is_not_called_when_retrieval_is_unsure(site):
    site.llm = LLMSettings(model="m")
    transport, calls = reply_with("Yes [1].")
    reply = Bot(load(site.knowledge_dir), site, LLM(site.llm, transport)).ask("Do you take crypto?")
    assert not reply.answered and calls == []


def test_model_down_falls_back_to_quoting(site):
    def down(*args):
        raise HTTPError("connection refused")

    site.llm = LLMSettings(model="m")
    reply = Bot(load(site.knowledge_dir), site, LLM(site.llm, down)).ask("How much does shipping cost?")
    assert reply.answered and "$3.990" in reply.text
    assert "model unavailable" in reply.reason


def test_odd_model_response_falls_back_to_quoting(site):
    site.llm = LLMSettings(model="m")
    reply = Bot(load(site.knowledge_dir), site, LLM(site.llm, lambda *a: {"error": "x"})).ask(
        "How much does shipping cost?"
    )
    assert reply.answered and "model unavailable" in reply.reason
