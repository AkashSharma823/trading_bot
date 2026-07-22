"""
Lightweight Streamlit UI for the Binance Futures Testnet trading bot.

This is a thin presentation layer over bot.orders.OrderManager — it does not
duplicate any validation or API logic, it just calls the same code path the
CLI uses.

Run with (from the project root):
    streamlit run ui/app.py
"""
import os
import sys

import streamlit as st
from dotenv import load_dotenv

# Allow running "streamlit run ui/app.py" from the project root without
# needing the package installed.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot.client import BinanceFuturesClient  # noqa: E402
from bot.logging_config import setup_logging  # noqa: E402
from bot.orders import OrderManager  # noqa: E402
from bot.validators import ValidationError  # noqa: E402

setup_logging(console=False)
load_dotenv()

st.set_page_config(page_title="Binance Futures Testnet Bot", page_icon="📈")
st.title("📈 Binance Futures Testnet — Trading Bot")
st.caption("USDT-M Futures · Testnet only · https://testnet.binancefuture.com")


@st.cache_resource
def get_order_manager():
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    base_url = os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com")
    if not api_key or not api_secret:
        return None
    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret, base_url=base_url)
    return OrderManager(client)


order_manager = get_order_manager()

if order_manager is None:
    st.error(
        "Missing credentials. Set BINANCE_API_KEY and BINANCE_API_SECRET "
        "(e.g. in a .env file in the project root) and restart the app."
    )
    st.stop()

with st.form("order_form"):
    col1, col2 = st.columns(2)
    with col1:
        symbol = st.text_input("Symbol", value="BTCUSDT").strip().upper()
        side = st.selectbox("Side", ["BUY", "SELL"])
        order_type = st.selectbox("Order Type", ["MARKET", "LIMIT", "STOP"])
    with col2:
        quantity = st.number_input(
            "Quantity", min_value=0.0, value=0.001, step=0.001, format="%.6f"
        )
        price = None
        stop_price = None
        if order_type in ("LIMIT", "STOP"):
            price = st.number_input("Price", min_value=0.0, value=0.0, step=0.1, format="%.2f")
        if order_type == "STOP":
            stop_price = st.number_input(
                "Stop Price (trigger)", min_value=0.0, value=0.0, step=0.1, format="%.2f"
            )

    submitted = st.form_submit_button("Place Order")

if submitted:
    try:
        result = order_manager.place(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price if order_type in ("LIMIT", "STOP") else None,
            stop_price=stop_price if order_type == "STOP" else None,
        )
    except ValidationError as exc:
        st.error(f"Invalid input: {exc}")
    else:
        st.subheader("Order Request")
        st.json(
            {
                "symbol": result.request.symbol,
                "side": result.request.side,
                "type": result.request.order_type,
                "quantity": result.request.quantity,
                "price": result.request.price,
                "stop_price": result.request.stop_price,
            }
        )

        if result.success:
            st.success("Order placed successfully.")
            st.subheader("Order Response")
            resp = result.response or {}
            st.json(resp)
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Order ID", resp.get("orderId", "-"))
            c2.metric("Status", resp.get("status", "-"))
            c3.metric("Executed Qty", resp.get("executedQty", "-"))
            c4.metric("Avg Price", resp.get("avgPrice", "-"))
        else:
            st.error(f"Order failed: {result.error}")

st.divider()
st.caption("Requests, responses, and errors are logged to logs/trading_bot.log")
