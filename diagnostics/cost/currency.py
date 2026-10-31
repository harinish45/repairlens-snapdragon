"""Regional currency converter and localization formatter."""
from __future__ import annotations

from enum import Enum
from typing import Any


class Currency(str, Enum):
    """Supported international currencies for repair cost reporting."""
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    INR = "INR"
    JPY = "JPY"
    CAD = "CAD"
    AUD = "AUD"


# Pegged benchmark exchange rates against USD baseline (1.0 USD)
_EXCHANGE_RATES: dict[Currency, float] = {
    Currency.USD: 1.00,
    Currency.EUR: 0.92,
    Currency.GBP: 0.79,
    Currency.INR: 83.50,
    Currency.JPY: 155.00,
    Currency.CAD: 1.36,
    Currency.AUD: 1.52,
}

_CURRENCY_SYMBOLS: dict[Currency, str] = {
    Currency.USD: "$",
    Currency.EUR: "€",
    Currency.GBP: "£",
    Currency.INR: "₹",
    Currency.JPY: "¥",
    Currency.CAD: "CA$",
    Currency.AUD: "A$",
}


class CurrencyConverter:
    """Handles cross-border currency conversion and presentation formatting."""

    @classmethod
    def convert_from_usd(cls, amount_usd: float, to_currency: Currency) -> float:
        if amount_usd < 0:
            raise ValueError("amount_usd cannot be negative")
        rate = _EXCHANGE_RATES.get(to_currency, 1.0)
        return round(amount_usd * rate, 2)

    @classmethod
    def format_amount(cls, amount_usd: float, target_currency: Currency) -> str:
        """Converts and formats monetary value according to target currency conventions."""
        converted = cls.convert_from_usd(amount_usd, target_currency)
        sym = _CURRENCY_SYMBOLS.get(target_currency, "$")
        if target_currency in (Currency.JPY, Currency.INR):
            # No decimal pennies for JPY, comma format
            return f"{sym}{int(round(converted)):,}"
        return f"{sym}{converted:,.2f}"

    @classmethod
    def get_supported_currencies(cls) -> list[dict[str, Any]]:
        return [
            {
                "code": c.value,
                "symbol": _CURRENCY_SYMBOLS[c],
                "rate_vs_usd": _EXCHANGE_RATES[c],
            }
            for c in Currency
        ]
