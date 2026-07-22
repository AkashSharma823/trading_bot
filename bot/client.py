"""
Binance USDT-M Futures Testnet REST API client wrapper.

Handles request signing (HMAC-SHA256), HTTP communication, and low-level
error handling. This module has no knowledge of CLI/UI concerns — it only
knows how to talk to the Binance Futures API.
"""
import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot.client")

DEFAULT_BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5000


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a 4xx/5xx error response."""

    def __init__(self, status_code: int, code: Optional[int], message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error [HTTP {status_code}, code={code}]: {message}")


class BinanceNetworkError(Exception):
    """Raised when a network-level failure occurs (timeout, DNS, connection refused, etc.)."""


class BinanceFuturesClient:
    """Thin wrapper around the Binance USDT-M Futures REST API (testnet by default)."""

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 10,
    ):
        if not api_key or not api_secret:
            raise ValueError("API key and API secret must both be provided.")
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})

    # -- internal helpers ----------------------------------------------------

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Attach timestamp + recvWindow + HMAC-SHA256 signature to a param dict."""
        params = dict(params)
        params["timestamp"] = int(time.time() * 1000)
        params.setdefault("recvWindow", RECV_WINDOW)
        query_string = urlencode(params, doseq=True)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        url = f"{self.base_url}{path}"
        params = params or {}
        if signed:
            params = self._sign(params)

        logger.info("API REQUEST  %s %s params=%s", method, path, _redact(params))

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params if method == "GET" else None,
                data=params if method != "GET" else None,
                timeout=self.timeout,
            )
        except requests.exceptions.RequestException as exc:
            logger.error("NETWORK ERROR on %s %s: %s", method, path, exc)
            raise BinanceNetworkError(f"Network error calling {path}: {exc}") from exc

        try:
            payload = response.json()
        except ValueError:
            payload = {"raw": response.text}

        if response.status_code >= 400:
            code = payload.get("code") if isinstance(payload, dict) else None
            message = payload.get("msg") if isinstance(payload, dict) else str(payload)
            logger.error(
                "API ERROR RESPONSE %s %s status=%s code=%s msg=%s",
                method, path, response.status_code, code, message,
            )
            raise BinanceAPIError(response.status_code, code, message or "Unknown error")

        logger.info(
            "API RESPONSE %s %s status=%s body=%s", method, path, response.status_code, payload
        )
        return payload

    # -- public (unsigned) endpoints ------------------------------------------

    def ping(self) -> Dict[str, Any]:
        """Test connectivity to the REST API."""
        return self._request("GET", "/fapi/v1/ping")

    def get_exchange_info(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_symbol_price(self, symbol: str) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v1/ticker/price", {"symbol": symbol})

    # -- signed / account & trading endpoints ---------------------------------

    def get_account(self) -> Dict[str, Any]:
        """Account information (balances, positions, etc.). Useful for a connectivity check."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **params: Any) -> Dict[str, Any]:
        """Place a new order. Keyword args follow the Binance /fapi/v1/order spec
        (symbol, side, type, quantity, price, stopPrice, timeInForce, ...)."""
        clean_params = {k: v for k, v in params.items() if v is not None}
        return self._request("POST", "/fapi/v1/order", clean_params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request(
            "GET", "/fapi/v1/order", {"symbol": symbol, "orderId": order_id}, signed=True
        )

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request(
            "DELETE", "/fapi/v1/order", {"symbol": symbol, "orderId": order_id}, signed=True
        )


def _redact(params: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of params with the signature masked, for cleaner/safer logs."""
    redacted = dict(params)
    if "signature" in redacted:
        redacted["signature"] = "***"
    return redacted
