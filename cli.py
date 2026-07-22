#!/usr/bin/env python3
"""
Command-line interface for the Binance Futures Testnet trading bot.

Two modes:
  1. Direct mode      - pass all arguments on the command line (scriptable).
                         `python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01`
  2. Interactive mode - run with no arguments (or `python cli.py interactive`)
                         for a guided, menu-driven flow with prompts and
                         inline validation messages.
"""
import argparse
import os
import sys

from dotenv import load_dotenv

try:
    from rich.console import Console
    from rich.table import Table
    from rich.prompt import Confirm, FloatPrompt, Prompt
    RICH_AVAILABLE = True
except ImportError:  # pragma: no cover - rich is a declared dependency; degrade gracefully
    RICH_AVAILABLE = False

from bot.client import BinanceAPIError, BinanceFuturesClient, BinanceNetworkError
from bot.logging_config import setup_logging
from bot.orders import OrderManager
from bot.validators import ValidationError, build_order_request

console = Console() if RICH_AVAILABLE else None


def _print(msg: str, style: str = "") -> None:
    if RICH_AVAILABLE:
        console.print(msg, style=style)
    else:
        print(msg)


def build_client() -> BinanceFuturesClient:
    load_dotenv()
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    base_url = os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com")

    if not api_key or not api_secret:
        _print(
            "Missing credentials. Set BINANCE_API_KEY and BINANCE_API_SECRET "
            "(e.g. in a .env file - see README.md).",
            style="bold red",
        )
        sys.exit(1)

    try:
        return BinanceFuturesClient(api_key=api_key, api_secret=api_secret, base_url=base_url)
    except ValueError as exc:
        _print(f"Configuration error: {exc}", style="bold red")
        sys.exit(1)


def print_order_summary(request) -> None:
    if RICH_AVAILABLE:
        table = Table(title="Order Request Summary", show_header=True, header_style="bold cyan")
        table.add_column("Field")
        table.add_column("Value")
        table.add_row("Symbol", request.symbol)
        table.add_row("Side", request.side)
        table.add_row("Type", request.order_type)
        table.add_row("Quantity", str(request.quantity))
        if request.price is not None:
            table.add_row("Price", str(request.price))
        if request.stop_price is not None:
            table.add_row("Stop Price (trigger)", str(request.stop_price))
        if request.order_type != "MARKET":
            table.add_row("Time In Force", request.time_in_force)
        console.print(table)
    else:
        print("Order Request Summary:")
        print(f"  Symbol:   {request.symbol}")
        print(f"  Side:     {request.side}")
        print(f"  Type:     {request.order_type}")
        print(f"  Quantity: {request.quantity}")
        if request.price is not None:
            print(f"  Price:    {request.price}")
        if request.stop_price is not None:
            print(f"  Stop Price: {request.stop_price}")


def print_order_response(result) -> None:
    if not result.success:
        _print(f"Order FAILED: {result.error}", style="bold red")
        return

    resp = result.response or {}
    if RICH_AVAILABLE:
        table = Table(title="Order Response", show_header=True, header_style="bold green")
        table.add_column("Field")
        table.add_column("Value")
        table.add_row("Order ID", str(resp.get("orderId", "-")))
        table.add_row("Status", str(resp.get("status", "-")))
        table.add_row("Executed Qty", str(resp.get("executedQty", "-")))
        table.add_row("Avg Price", str(resp.get("avgPrice", "-")))
        table.add_row("Client Order ID", str(resp.get("clientOrderId", "-")))
        console.print(table)
        console.print("Order placed successfully.", style="bold green")
    else:
        print("Order Response:")
        print(f"  Order ID:     {resp.get('orderId', '-')}")
        print(f"  Status:       {resp.get('status', '-')}")
        print(f"  Executed Qty: {resp.get('executedQty', '-')}")
        print(f"  Avg Price:    {resp.get('avgPrice', '-')}")
        print("Order placed successfully.")


def run_order(args, order_manager: OrderManager) -> int:
    """Direct (non-interactive) mode: validate, preview, submit."""
    try:
        request_preview = build_order_request(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
            time_in_force=args.time_in_force,
        )
    except ValidationError as exc:
        _print(f"Invalid input: {exc}", style="bold red")
        return 1

    print_order_summary(request_preview)

    try:
        result = order_manager.place(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
            time_in_force=args.time_in_force,
        )
    except ValidationError as exc:
        _print(f"Invalid input: {exc}", style="bold red")
        return 1
    except (BinanceAPIError, BinanceNetworkError) as exc:
        _print(f"Order failed: {exc}", style="bold red")
        return 1

    print_order_response(result)
    return 0 if result.success else 1


def interactive_mode(order_manager: OrderManager) -> int:
    """Guided, menu-driven flow: prompts + inline validation + confirmation."""
    _print("\n== Binance Futures Testnet Trading Bot (interactive) ==\n", style="bold cyan")

    while True:
        if RICH_AVAILABLE:
            symbol = Prompt.ask("Symbol (e.g. BTCUSDT)").strip().upper()
            side = Prompt.ask("Side", choices=["BUY", "SELL"], default="BUY")
            order_type = Prompt.ask(
                "Order type", choices=["MARKET", "LIMIT", "STOP"], default="MARKET"
            )
            quantity = FloatPrompt.ask("Quantity")
            price = None
            stop_price = None
            if order_type in ("LIMIT", "STOP"):
                price = FloatPrompt.ask("Price")
            if order_type == "STOP":
                stop_price = FloatPrompt.ask("Stop price (trigger)")
        else:
            symbol = input("Symbol (e.g. BTCUSDT): ").strip().upper()
            side = input("Side (BUY/SELL): ").strip().upper()
            order_type = input("Order type (MARKET/LIMIT/STOP): ").strip().upper()
            quantity = input("Quantity: ").strip()
            price = None
            stop_price = None
            if order_type in ("LIMIT", "STOP"):
                price = input("Price: ").strip()
            if order_type == "STOP":
                stop_price = input("Stop price (trigger): ").strip()

        try:
            request_preview = build_order_request(
                symbol=symbol, side=side, order_type=order_type,
                quantity=quantity, price=price, stop_price=stop_price,
            )
            print_order_summary(request_preview)

            if RICH_AVAILABLE:
                confirmed = Confirm.ask("Submit this order to the testnet?", default=True)
            else:
                confirmed = input("Submit this order? [Y/n]: ").strip().lower() != "n"

            if confirmed:
                result = order_manager.place(
                    symbol=symbol, side=side, order_type=order_type,
                    quantity=quantity, price=price, stop_price=stop_price,
                )
                print_order_response(result)
            else:
                _print("Order cancelled by user.\n")

        except ValidationError as exc:
            _print(f"Invalid input: {exc}\n", style="bold red")
        except (BinanceAPIError, BinanceNetworkError) as exc:
            _print(f"Order failed: {exc}\n", style="bold red")

        if RICH_AVAILABLE:
            again = Confirm.ask("Place another order?", default=False)
        else:
            again = input("Place another order? [y/N]: ").strip().lower() == "y"
        if not again:
            break

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        description="Place MARKET / LIMIT / STOP(-limit) orders on Binance USDT-M Futures Testnet.",
    )
    sub = parser.add_subparsers(dest="command")

    order_parser = sub.add_parser("order", help="Place an order (non-interactive / scriptable).")
    order_parser.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    order_parser.add_argument(
        "--side", required=True, type=str.upper, choices=["BUY", "SELL"]
    )
    order_parser.add_argument(
        "--type", required=True, type=str.upper, choices=["MARKET", "LIMIT", "STOP"],
        help="MARKET, LIMIT, or STOP (stop-limit)",
    )
    order_parser.add_argument("--quantity", required=True, help="Order quantity")
    order_parser.add_argument("--price", default=None, help="Required for LIMIT and STOP orders")
    order_parser.add_argument(
        "--stop-price", dest="stop_price", default=None,
        help="Required for STOP orders (trigger price)",
    )
    order_parser.add_argument(
        "--time-in-force", dest="time_in_force", default="GTC",
        help="GTC / IOC / FOK (default: GTC)",
    )

    sub.add_parser("interactive", help="Run the guided interactive menu.")

    return parser


def main() -> int:
    setup_logging()
    parser = build_parser()
    args = parser.parse_args()

    client = build_client()
    order_manager = OrderManager(client)

    if args.command == "order":
        return run_order(args, order_manager)

    # No subcommand, or explicit "interactive" -> guided menu
    return interactive_mode(order_manager)


if __name__ == "__main__":
    sys.exit(main())
