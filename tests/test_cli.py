import io
import json
import shutil
from pathlib import Path

import pytest

from atiende.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def shop(tmp_path, monkeypatch):
    target = tmp_path / "shop"
    shutil.copytree(EXAMPLES / "coffee-shop", target)
    monkeypatch.chdir(target)
    return target


def test_init_creates_a_working_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["init", "acme", "--name", "Acme"]) == 0
    assert (tmp_path / "acme" / "atiende.toml").read_text(encoding="utf-8").startswith("# atiende")
    assert ".atiende/" in (tmp_path / "acme" / ".gitignore").read_text(encoding="utf-8")
    assert main(["init", "acme"]) == 0
    assert "kept" in capsys.readouterr().out
    monkeypatch.chdir(tmp_path / "acme")
    assert main(["ask", "What are your opening hours?"]) == 0
    assert "Monday to Friday" in capsys.readouterr().out


def test_ask_prints_answer_and_source(shop, capsys):
    assert main(["ask", "Is the coffee organic?", "--why"]) == 0
    out = capsys.readouterr().out
    assert "certified organic" in out and "coffee.md#is-your-coffee-organic" in out and "why:" in out


def test_ask_json(shop, capsys):
    main(["ask", "Do you sell gift cards?", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["answered"] is False and data["handoff"]


def test_the_whole_loop(shop, capsys, monkeypatch):
    main(["ask", "Do you sell gift cards?"])
    main(["ask", "do you sell gift cards or vouchers?"])
    main(["ask", "Can I pay with crypto?"])
    capsys.readouterr()
    main(["gaps", "--json"])
    gaps = json.loads(capsys.readouterr().out)
    assert [(g["question"], g["count"]) for g in gaps] == [
        ("Do you sell gift cards?", 2),
        ("Can I pay with crypto?", 1),
    ]
    first = gaps[0]
    assert first["variants"] == ["do you sell gift cards or vouchers?"]

    monkeypatch.setattr("sys.stdin", io.StringIO("Yes, digital gift cards from $10.000.\n"))
    assert main(["teach", first["id"]]) == 0
    assert "answers.md#do-you-sell-gift-cards" in capsys.readouterr().out

    answers = (shop / "knowledge" / "answers.md").read_text(encoding="utf-8")
    assert "<!-- asked: do you sell gift cards or vouchers? -->" in answers

    main(["ask", "do you sell gift cards for christmas?"])
    assert main(["gaps"]) == 0
    out = capsys.readouterr().out
    assert "1 question(s)" in out and "crypto" in out and "christmas" not in out

    assert main(["check", "--offline"]) == 0
    assert "4/4 checks pass" in capsys.readouterr().out


def test_check_fails_when_docs_change(shop, capsys):
    (shop / "knowledge" / "subscriptions.md").write_text(
        "# Subscriptions\n\nComing soon.\n", encoding="utf-8"
    )
    assert main(["check"]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_teach_errors(shop, capsys):
    assert main(["teach", "nope", "--answer", "x"]) == 2
    assert main(["teach", "--answer", "x"]) == 2
    assert main(["teach", "--question", "Q?", "--answer", " "]) == 2


def test_sections_and_errors(shop, capsys):
    assert main(["sections"]) == 0
    assert "13 sections" in capsys.readouterr().out
    assert main(["--config", "missing.toml", "sections"]) == 2
    assert "not found" in capsys.readouterr().err


def test_examples_pass_their_own_checks(monkeypatch, capsys):
    for name in ("coffee-shop", "ferreteria"):
        monkeypatch.chdir(EXAMPLES / name)
        assert main(["check", "--offline"]) == 0, capsys.readouterr().out
