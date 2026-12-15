from pathlib import Path

import pytest

from atiende.config import Config

SHIPPING = """<!-- url: https://shop.test/help/shipping -->
# Shipping

## How long does delivery take?
<!-- asked: when will my order arrive -->
Orders leave the same day. Delivery takes **2 to 5 business days** in Chile.

## Shipping cost
Shipping is free over $30.000. Below that it costs $3.990.
"""

RETURNS = """# Returns

## Can I return a product?
Unopened products can be returned within 30 days for a full refund.
"""


@pytest.fixture
def site(tmp_path: Path) -> Config:
    """A small shop: two pages, a data folder and a checks file, all under tmp_path."""
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    (knowledge / "shipping.md").write_text(SHIPPING, encoding="utf-8")
    (knowledge / "returns.md").write_text(RETURNS, encoding="utf-8")
    return Config(name="Test Shop", root=tmp_path)
