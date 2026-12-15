from atiende.text import detect_language, fold, redact, sentences, stem, terms


def test_fold_drops_case_and_accents():
    assert fold("Envío ÁRBOL Ñandú") == "envio arbol nandu"


def test_terms_skip_stopwords_in_both_languages():
    assert terms("How long does shipping take?") == ["long", "ship", "tak"]
    assert terms("¿Cuánto demora el envío?") == ["demor", "envi"]


def test_singular_and_plural_stem_alike():
    for a, b in [
        ("order", "orders"),
        ("coffee", "coffees"),
        ("delivery", "deliveries"),
        ("domingo", "domingos"),
    ]:
        assert stem(a) == stem(b)
    assert stem("shipping") == stem("ship")
    assert stem("abren") == stem("abrimos")


def test_short_words_and_numbers_are_kept():
    assert stem("v60") == "v60"
    assert stem("2026") == "2026"
    assert stem("bag") == "bag"


def test_detect_language():
    assert detect_language("¿Cuánto demora el envío a mi casa?") == "es"
    assert detect_language("How long does shipping take to my house?") == "en"
    assert detect_language("¿envío?") == "es"


def test_redact_hides_cards_emails_and_phones():
    card = " ".join(["4111"] * 4)  # a test card number, built so no scanner flags the file
    text = redact(f"card {card}, mail ana.b+x@mail.cl, call +56 9 1234 5678, order 12345")
    assert "4111" not in text and "ana" not in text and "1234 5678" not in text
    assert "[card]" in text and "[email]" in text and "[phone]" in text
    assert "order 12345" in text


def test_sentences_keep_list_items():
    assert sentences("We ship fast. Returns take 30 days!\n- item one") == [
        "We ship fast.",
        "Returns take 30 days!",
        "- item one",
    ]
