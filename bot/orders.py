"""Order placement orchestration — ties validation and the API client together.

This is the layer the CLI and the UI both call into, so business logic
(which params go with which order type, etc.) lives in exactly one place.
"""
import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional

from .client import BinanceAPIError, BinanceFuturesClient, BinanceNetworkError
from .validators import OrderRequest, ValidationError, build_order_request

logger = logging.getLogger("trading_bot.orders")


@dataclass
class OrderResult:
    """Outcome of an order placement attempt."""
    success: bool
    request: OrderRequest
    response: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class OrderManager:
    """High-level order placement API used by the CLI and the UI layer.

    Supports three order types on Binance USDT-M Futures:
      - MARKET      : executes immediately at the best available price
      - LIMIT       : executes at the specified price or better
      - STOP        : stop-limit order — triggers a LIMIT order once the
                       market reaches stop_price (Binance type=STOP)
    """

    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    def place(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity,
        price=None,
        stop_price=None,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        # 1. Validate input. Raises ValidationError — callers should catch this
        #    separately from API/network errors so they can show a clean message.
        request = build_order_request(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
            time_in_force=time_in_force,
        )

        # 2. Translate validated request -> Binance API params
        params: Dict[str, Any] = {
            "symbol": request.symbol,
            "side": request.side,
            "type": request.order_type,
            "quantity": request.quantity,
        }

        if request.order_type == "LIMIT":
            params["price"] = request.price
            params["timeInForce"] = request.time_in_force

        if request.order_type == "STOP":
            params["price"] = request.price
            params["stopPrice"] = request.stop_price
            params["timeInForce"] = request.time_in_force

        logger.info("Placing order: %s", params)

        # 3. Call the API, translating exceptions into an OrderResult so
        #    calling code has one uniform success/failure shape to handle.
        try:
            response = self.client.place_order(**params)
            logger.info("Order placed successfully: orderId=%s", response.get("orderId"))
            return OrderResult(success=True, request=request, response=response)
        except BinanceAPIError as exc:
            logger.error("Order rejected by API: %s", exc)
            return OrderResult(success=False, request=request, error=str(exc))
        except BinanceNetworkError as exc:
            logger.error("Order failed due to network error: %s", exc)
            return OrderResult(success=False, request=request, error=str(exc))


__all__ = ["OrderManager", "OrderResult", "ValidationError"]
