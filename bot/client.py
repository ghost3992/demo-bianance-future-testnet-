"""Binance Futures Testnet API client.

Handles authentication (HMAC-SHA256 signing), request execution,
retry logic, and structured logging for every API interaction.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

BASE_URL = "https://testnet.binancefuture.com"

# Retry configuration
MAX_RETRIES = 3
RETRY_BACKOFF = 0.5  # seconds, doubles each retry


class BinanceClientError(Exception):
    """Raised when the Binance API returns a non-2xx response."""

    def __init__(self, status_code: int, code: int, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message} (HTTP {status_code})")


class BinanceClient:
    """Low-level client for Binance Futures Testnet (USDT-M)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        base_url: str = BASE_URL,
    ) -> None:
        self.api_key = api_key or os.getenv("BINANCE_TESTNET_API_KEY", "")
        self.api_secret = api_secret or os.getenv("BINANCE_TESTNET_API_SECRET", "")

        if not self.api_key or not self.api_secret:
            raise ValueError(
                "API credentials missing. Set BINANCE_TESTNET_API_KEY and "
                "BINANCE_TESTNET_API_SECRET in your environment or .env file."
            )

        self.base_url = base_url.rstrip("/")
        self._http = httpx.Client(
            base_url=self.base_url,
            headers={"X-MBX-APIKEY": self.api_key},
            timeout=httpx.Timeout(10.0, connect=5.0),
        )
        self._time_offset_ms = 0  # server - local time in ms
        self._sync_time()
        logger.info("BinanceClient initialised (base_url=%s, time_offset=%dms)", self.base_url, self._time_offset_ms)

    # ------------------------------------------------------------------
    # Time sync
    # ------------------------------------------------------------------

    def _sync_time(self) -> None:
        """Fetch Binance server time and compute offset from local clock.

        Stores the difference so that ``_get_server_timestamp()`` can
        return an accurate server-side millisecond timestamp even when
        the local clock is skewed.
        """
        try:
            local_before = int(time.time() * 1000)
            resp = self._http.get("/fapi/v1/time")
            server_time = resp.json().get("serverTime", local_before)
            local_after = int(time.time() * 1000)
            latency = (local_after - local_before) // 2
            # offset = server_time - local_time  (positive → server ahead)
            self._time_offset_ms = server_time + latency - local_after
            logger.debug(
                "Time sync: server=%d local=%d offset=%dms latency=%dms",
                server_time, local_after, self._time_offset_ms, latency,
            )
        except Exception as exc:
            logger.warning("Time sync failed, using local clock: %s", exc)
            self._time_offset_ms = 0

    def _get_server_timestamp(self) -> int:
        """Return the estimated current Binance server time in ms."""
        return int(time.time() * 1000) + self._time_offset_ms

    # ------------------------------------------------------------------
    # Signing
    # ------------------------------------------------------------------

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Add timestamp, recvWindow, and HMAC-SHA256 signature to *params*."""
        # Use server-adjusted timestamp to avoid recvWindow errors
        params["timestamp"] = self._get_server_timestamp()
        params["recvWindow"] = 10000  # 10s tolerance
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
        _resync_attempted: bool = False,
    ) -> Any:
        """Execute an HTTP request with optional signing and retries.

        Returns the parsed JSON response body.
        """
        params = dict(params or {})
        if signed:
            params = self._sign(params)

        last_exc: Optional[Exception] = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                logger.debug(
                    "API %s %s (attempt %d/%d) params=%s",
                    method,
                    path,
                    attempt,
                    MAX_RETRIES,
                    {k: v for k, v in params.items() if k != "signature"},
                )

                resp = self._http.request(method, path, params=params)
                body = resp.json()

                logger.debug("API response [%d]: %s", resp.status_code, body)

                if resp.status_code >= 400:
                    code = body.get("code", resp.status_code)
                    msg = body.get("msg", resp.text)

                    # Auto-resync on timestamp errors and retry once
                    if code == -1021 and signed and not _resync_attempted:
                        logger.warning("Timestamp error — re-syncing clock and retrying")
                        self._sync_time()
                        # Remove old signing params and re-sign
                        params.pop("timestamp", None)
                        params.pop("recvWindow", None)
                        params.pop("signature", None)
                        return self._request(method, path, params, signed=True, _resync_attempted=True)

                    raise BinanceClientError(resp.status_code, code, msg)

                return body

            except httpx.TransportError as exc:
                last_exc = exc
                wait = RETRY_BACKOFF * (2 ** (attempt - 1))
                logger.warning(
                    "Network error on attempt %d/%d: %s — retrying in %.1fs",
                    attempt,
                    MAX_RETRIES,
                    exc,
                    wait,
                )
                time.sleep(wait)

            except BinanceClientError:
                raise  # Don't retry API-level errors

        # All retries exhausted
        raise ConnectionError(
            f"Failed to reach Binance after {MAX_RETRIES} attempts: {last_exc}"
        )

    # ------------------------------------------------------------------
    # Public endpoints
    # ------------------------------------------------------------------

    def get_exchange_info(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Fetch exchange information. Optionally filter by *symbol*."""
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/exchangeInfo", params=params)

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Return the symbol entry from exchangeInfo, or ``None``."""
        data = self.get_exchange_info()
        for s in data.get("symbols", []):
            if s["symbol"] == symbol:
                return s
        return None

    # ------------------------------------------------------------------
    # Account endpoints (signed)
    # ------------------------------------------------------------------

    def get_account(self) -> Dict[str, Any]:
        """Fetch account information (balances, positions)."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def get_balance(self) -> list:
        """Return non-zero asset balances."""
        account = self.get_account()
        balances = []
        for asset in account.get("assets", []):
            wallet = float(asset.get("walletBalance", 0))
            if wallet > 0:
                balances.append(
                    {
                        "asset": asset["asset"],
                        "walletBalance": asset["walletBalance"],
                        "availableBalance": asset.get("availableBalance", "0"),
                    }
                )
        return balances

    # ------------------------------------------------------------------
    # Order endpoints (signed)
    # ------------------------------------------------------------------

    def place_order(self, **kwargs: Any) -> Dict[str, Any]:
        """Place a new order. All Binance order params accepted as kwargs.

        Required kwargs typically include: symbol, side, type, quantity.
        """
        logger.info(
            "Placing order: %s",
            {k: v for k, v in kwargs.items()},
        )
        result = self._request("POST", "/fapi/v1/order", params=kwargs, signed=True)
        logger.info(
            "Order placed — orderId=%s status=%s",
            result.get("orderId"),
            result.get("status"),
        )
        return result

    def query_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query an existing order by *order_id*."""
        return self._request(
            "GET",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def place_algo_order(self, **kwargs: Any) -> Dict[str, Any]:
        """Place a conditional/algo order via ``/fapi/v1/algoOrder``.

        Automatically adds ``algoType=CONDITIONAL``.
        Required kwargs typically: symbol, side, type, quantity, triggerPrice.
        """
        kwargs.setdefault("algoType", "CONDITIONAL")
        logger.info(
            "Placing algo order: %s",
            {k: v for k, v in kwargs.items()},
        )
        result = self._request("POST", "/fapi/v1/algoOrder", params=kwargs, signed=True)
        logger.info(
            "Algo order placed — algoId=%s success=%s",
            result.get("algoId"),
            result.get("success"),
        )
        return result

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._http.close()
        logger.debug("BinanceClient HTTP session closed.")
