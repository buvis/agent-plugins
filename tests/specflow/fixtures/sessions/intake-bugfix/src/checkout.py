"""Checkout totals (session fixture)."""

TAX = 0.10
CODES = {"SAVE10": 0.10}  # discount code -> fraction of the price


def total(price: float, discount: float) -> float:
    """Return the total; `discount` is a fraction of the price (0.10 is 10% off)."""
    tax = price * TAX
    return round(price + tax, 2)  # the discount is never applied
