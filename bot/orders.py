"""Order placement logic.

Provides high-level functions for placing MARKET, LIMIT, and STOP_LIMIT
orders on Binance Futures Testnet. Each function validates its inputs,
delegates to :class:`~bot.client.BinanceClient`, and returns a
standardised result dictionary.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from bot.client import BinanceClient
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_stop_price,
    validate_symbol,
)

logger = logging.getLogger(__name__)


def _format_result(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the most useful fields from a raw order response."""
    return {
        "orderId": raw.get("orderId"),
        "symbol": raw.get("symbol"),
        "side": raw.get("side"),
        "type": raw.get("type"),
        "status": raw.get("status"),
        "origQty": raw.get("origQty"),
        "executedQty": raw.get("executedQty"),
        "price": raw.get("price"),
        "avgPrice": raw.get("avgPrice"),
        "stopPrice": raw.get("stopPrice"),
        "timeInForce": raw.get("timeInForce"),
        "updateTime": raw.get("updateTime"),
    }

# ------------------------------------------------------------------
# Public order helpers
# ------------------------------------------------------------------


def _format_algo_result(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract fields from an algo/conditional order response."""
    return {
        "success": raw.get("success"),
        "algoId": raw.get("algoId"),
        "clientAlgoId": raw.get("clientAlgoId"),
        "code": raw.get("code"),
        "msg": raw.get("msg"),
    }


def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
) -> Dict[str, Any]:
    """Place a MARKET order.

    Returns a standardised result dict with key order fields.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    validate_quantity(quantity)

    logger.info("Preparing MARKET %s %s qty=%s", side, symbol, quantity)

    raw = client.place_order(
        symbol=symbol,
        side=side,
        type="MARKET",
        quantity=quantity,
    )
    return _format_result(raw)


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """Place a LIMIT order.

    Returns a standardised result dict with key order fields.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    validate_quantity(quantity)
    validate_price(price, "LIMIT")

    logger.info(
        "Preparing LIMIT %s %s qty=%s price=%s tif=%s",
        side,
        symbol,
        quantity,
        price,
        time_in_force,
    )

    raw = client.place_order(
        symbol=symbol,
        side=side,
        type="LIMIT",
        quantity=quantity,
        price=price,
        timeInForce=time_in_force,
    )
    return _format_result(raw)


def place_stop_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    stop_price: float,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """Place a STOP_MARKET conditional order via the Algo Order API (bonus).

    Uses ``POST /fapi/v1/algoOrder`` with ``algoType=CONDITIONAL`` and
    ``type=STOP_MARKET``. Once the *stop_price* (trigger price) is
    reached the order executes as a market order immediately.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    validate_quantity(quantity)
    validate_stop_price(stop_price, "STOP_LIMIT")

    logger.info(
        "Preparing STOP_MARKET (algo) %s %s qty=%s triggerPrice=%s",
        side,
        symbol,
        quantity,
        stop_price,
    )

    raw = client.place_algo_order(
        symbol=symbol,
        side=side,
        type="STOP_MARKET",
        quantity=quantity,
        triggerPrice=stop_price,
    )
    return _format_algo_result(raw)


