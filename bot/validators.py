"""Input validation for order requests, shared by the CLI and the UI layer."""
import re
from dataclasses import dataclass
from typing import Optional

SYMBOL_RE = re.compile(r"^[A-Z0-9]{5,20}$")
VALID_SIDES = {"BUY", "SELL"}
VALID_TYPES = {"MARKET", "LIMIT", "STOP"}  # STOP = stop-limit order (Binance Futures type=STOP)
VALID_TIME_IN_FORCE = {"GTC", "IOC", "FOK"}


class ValidationError(ValueError):
    """Raised when user-supplied order parameters fail validation."""


@dataclass
class OrderRequest:
    """A validated, ready-to-send order."""
    symbol: str
    side: str
    order_type: str
    quantity: float
    price: Optional[float] = None
    stop_price: Optional[float] = None
    time_in_force: str = "GTC"


def validate_symbol(symbol: str) -> str:
    symbol = (symbol or "").strip().upper()
    if not SYMBOL_RE.match(symbol):
        raise ValidationError(
            f"Invalid symbol '{symbol}'. Expected an uppercase alphanumeric "
            "trading pair, e.g. BTCUSDT."
        )
    return symbol


def validate_side(side: str) -> str:
    side = (side or "").strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(f"Invalid side '{side}'. Must be one of {sorted(VALID_SIDES)}.")
    return side


def validate_order_type(order_type: str) -> str:
    order_type = (order_type or "").strip().upper()
    if order_type not in VALID_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. Must be one of {sorted(VALID_TYPES)}."
        )
    return order_type


def validate_quantity(quantity) -> float:
    try:
        quantity = float(quantity)
    except (TypeError, ValueError):
        raise ValidationError(f"Quantity must be a number, got '{quantity}'.")
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than 0.")
    return quantity


def validate_price(price, field_name: str = "price") -> float:
    try:
        price = float(price)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a number, got '{price}'.")
    if price <= 0:
        raise ValidationError(f"{field_name} must be greater than 0.")
    return price


def validate_time_in_force(tif: str) -> str:
    tif = (tif or "GTC").strip().upper()
    if tif not in VALID_TIME_IN_FORCE:
        raise ValidationError(
            f"Invalid time_in_force '{tif}'. Must be one of {sorted(VALID_TIME_IN_FORCE)}."
        )
    return tif


def build_order_request(
    symbol: str,
    side: str,
    order_type: str,
    quantity,
    price=None,
    stop_price=None,
    time_in_force: str = "GTC",
) -> OrderRequest:
    """Validate raw CLI/UI input end-to-end and return a clean OrderRequest.

    Raises ValidationError with a human-readable message on any bad input.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    order_type = validate_order_type(order_type)
    quantity = validate_quantity(quantity)
    tif = validate_time_in_force(time_in_force)

    clean_price = None
    clean_stop = None

    if order_type == "LIMIT":
        if price is None or price == "":
            raise ValidationError("Price is required for LIMIT orders.")
        clean_price = validate_price(price, "price")

    if order_type == "STOP":
        if price is None or price == "":
            raise ValidationError("Price is required for STOP (stop-limit) orders.")
        if stop_price is None or stop_price == "":
            raise ValidationError("stop_price (trigger price) is required for STOP orders.")
        clean_price = validate_price(price, "price")
        clean_stop = validate_price(stop_price, "stop_price")

    return OrderRequest(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=clean_price,
        stop_price=clean_stop,
        time_in_force=tif,
    )
