"""Input validators for trading bot CLI arguments.

Each function raises ``ValueError`` with a human-readable message on failure
and returns the sanitised value on success.
"""

from __future__ import annotations

import re
from typing import Optional

VALID_SIDES = ("BUY", "SELL")
VALID_ORDER_TYPES = ("MARKET", "LIMIT", "STOP_LIMIT")


def validate_symbol(symbol: str) -> str:
    """Validate and normalise a trading symbol (e.g. BTCUSDT).

    Rules:
    - Must be alphabetic characters only.
    - Minimum 2 characters.
    - Returned upper-cased.
    """
    symbol = symbol.strip().upper()
    if len(symbol) < 2:
        raise ValueError(f"Symbol too short: '{symbol}'. Must be at least 2 characters.")
    if not re.match(r"^[A-Z]+$", symbol):
        raise ValueError(
            f"Invalid symbol: '{symbol}'. Must contain only letters (e.g. BTCUSDT)."
        )
    return symbol


def validate_side(side: str) -> str:
    """Validate order side — must be BUY or SELL."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(f"Invalid side: '{side}'. Must be one of {VALID_SIDES}.")
    return side


def validate_order_type(order_type: str) -> str:
    """Validate order type — MARKET, LIMIT, or STOP_LIMIT."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type: '{order_type}'. Must be one of {VALID_ORDER_TYPES}."
        )
    return order_type


def validate_quantity(quantity: float) -> float:
    """Validate that quantity is a positive number."""
    if quantity <= 0:
        raise ValueError(f"Quantity must be positive, got {quantity}.")
    return quantity


def validate_price(price: Optional[float], order_type: str) -> Optional[float]:
    """Validate price — required and positive for LIMIT / STOP_LIMIT orders.

    Returns ``None`` for MARKET orders if no price is given.
    """
    if order_type in ("LIMIT", "STOP_LIMIT"):
        if price is None:
            raise ValueError(f"Price is required for {order_type} orders.")
        if price <= 0:
            raise ValueError(f"Price must be positive, got {price}.")
    return price


def validate_stop_price(stop_price: Optional[float], order_type: str) -> Optional[float]:
    """Validate stop price — required and positive for STOP_LIMIT orders."""
    if order_type == "STOP_LIMIT":
        if stop_price is None:
            raise ValueError("Stop price is required for STOP_LIMIT orders.")
        if stop_price <= 0:
            raise ValueError(f"Stop price must be positive, got {stop_price}.")
    return stop_price
