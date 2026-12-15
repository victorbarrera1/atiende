import pytest

from atiende.config import Config, load_config
from atiende.http import HTTPError
from atiende.notify import webhook


def test_defaults_without_a_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = load_config()
    assert config.min_coverage == 0.6 and not config.llm.enabled
    assert config.knowledge_dir == tmp_path / "knowledge"


def test_file_values_and_relative_paths(tmp_path):
    file = tmp_path / "atiende.toml"
    file.write_text(
        'name = "Shop"\nlanguage = "es"\nmin_coverage = 0.5\nknowledge = "docs"\n'
        '[handoff]\nwebhook_url = "https://hooks.test/x"\nmessage_es = "Te paso con alguien."\n'
        '[server]\nallowed_origins = ["https://shop.test"]\nrate_limit = 5\n'
        '[llm]\nmodel = "llama3.1:8b"\nbase_url = "http://localhost:11434/v1/"\n',
        encoding="utf-8",
    )
    config = load_config(file)
    assert config.name == "Shop" and config.language == "es" and config.min_coverage == 0.5
    assert config.knowledge_dir == tmp_path / "docs"
    assert config.handoff_message("es") == "Te paso con alguien."
    assert config.allowed_origins == ["https://shop.test"] and config.rate_limit == 5
    assert config.llm.enabled and config.llm.base_url == "http://localhost:11434/v1"


@pytest.mark.parametrize(
    "line", ['language = "fr"', "min_coverage = 2", 'min_coverage = "high"', "[server]\nallowed_origins = 3"]
)
def test_invalid_values(tmp_path, line):
    file = tmp_path / "atiende.toml"
    file.write_text(line + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_config(file)


def test_missing_explicit_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nope.toml")


def test_handoff_message_language():
    assert Config().handoff_message("es").startswith("Prefiero")
    assert Config().handoff_message("en").startswith("I don't")


def test_webhook_posts_slack_and_discord_fields():
    sent = []
    webhook("https://hooks.test/x", lambda *a: sent.append(a) or {}, background=False)("hello")
    url, headers, payload, timeout = sent[0]
    assert url == "https://hooks.test/x" and payload == {"text": "hello", "content": "hello"}


def test_webhook_failure_never_raises(capsys):
    def down(*args):
        raise HTTPError("boom")

    webhook("https://hooks.test/x", down, background=False)("hello")
    assert "webhook failed" in capsys.readouterr().err
