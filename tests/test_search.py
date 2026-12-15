from atiende.knowledge import load
from atiende.search import Index


def test_best_section_first(site):
    hits = Index(load(site.knowledge_dir)).search("How much does shipping cost?")
    assert hits[0].chunk.id == "shipping.md#shipping-cost"
    assert hits[0].coverage == 1.0


def test_asked_aliases_are_searchable(site):
    hits = Index(load(site.knowledge_dir)).search("when will my order arrive")
    assert hits[0].chunk.id == "shipping.md#how-long-does-delivery-take"


def test_unknown_words_lower_coverage(site):
    hit = Index(load(site.knowledge_dir)).search("do you ship to Argentina")[0]
    assert hit.coverage < 0.6
    assert hit.missing == ["argentin"]


def test_nothing_in_common(site):
    assert Index(load(site.knowledge_dir)).search("crypto payments") == []
    assert Index([]).search("anything at all") == []
    assert Index(load(site.knowledge_dir)).search("the and of") == []
