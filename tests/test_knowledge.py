import pytest

from atiende.knowledge import load, parse_document, slugify


def test_sections_ids_titles_and_urls(site):
    chunks = load(site.knowledge_dir)
    ids = [c.id for c in chunks]
    assert ids == [
        "returns.md#can-i-return-a-product",
        "shipping.md#how-long-does-delivery-take",
        "shipping.md#shipping-cost",
    ]
    delivery = chunks[1]
    assert delivery.title == "Shipping > How long does delivery take?"
    assert delivery.url == "https://shop.test/help/shipping#how-long-does-delivery-take"
    assert delivery.asked == ["when will my order arrive"]
    assert "<!--" not in delivery.body
    assert chunks[0].url is None


def test_intro_text_becomes_its_own_section():
    chunks = parse_document("# Help\n\nWe answer in a day.\n\n## Hours\nNine to six.\n", "help.md")
    assert [c.id for c in chunks] == ["help.md#help", "help.md#hours"]
    assert chunks[0].title == "Help"


def test_headings_inside_code_fences_are_ignored():
    chunks = parse_document("## Setup\n```\n## not a heading\n```\n", "a.md")
    assert len(chunks) == 1 and "## not a heading" in chunks[0].body


def test_repeated_headings_get_unique_ids():
    chunks = parse_document("## Price\none\n## Price\ntwo\n", "a.md")
    assert [c.id for c in chunks] == ["a.md#price", "a.md#price-2"]


def test_title_from_file_name_without_h1():
    assert parse_document("Just text.", "gift-cards.md")[0].title == "Gift cards"


def test_slugify_handles_accents():
    assert slugify("¿Cuánto demora el despacho?") == "cuanto-demora-el-despacho"


def test_missing_folder(tmp_path):
    with pytest.raises(FileNotFoundError):
        load(tmp_path / "nope")


def test_non_utf8_safe_and_txt_files(tmp_path):
    (tmp_path / "faq.txt").write_text("## Hours\nNine to six.", encoding="utf-8")
    (tmp_path / "image.png").write_bytes(b"\x89PNG")
    assert [c.id for c in load(tmp_path)] == ["faq.txt#hours"]
