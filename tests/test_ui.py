from decimal import Decimal

import pytest

from agent.rules import grouped


@pytest.mark.parametrize("amount, text", [
    ("0", "0.00"), ("999.5", "999.50"), ("12000", "12,000.00"), ("100000", "1,00,000.00"),
    ("1234567.89", "12,34,567.89"), ("100000000", "10,00,00,000.00"),
])
def test_amounts_are_grouped_the_indian_way(amount, text):
    assert grouped(Decimal(amount)) == text
