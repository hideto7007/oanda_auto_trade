import numpy as np
import oandapyV20
from oandapyV20.endpoints.pricing import PricingStream
from oandapyV20.endpoints.orders import OrderCreate
from typing import Literal
import logging
import time
import talib

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)


class OandapyV20Service:
    def __init__(
        self,
        access_token: str | None,
        account_id: str | None,
        instrument: str = "USD_JPY",
        units: int = 1000,
    ):
        if not access_token or not account_id:
            raise ValueError("ACCESS_TOKEN or ACCOUNT_ID is not set")

        self._access_token = access_token
        self._account_id = account_id
        self._instrument = instrument
        self._units = units

        self._params = {"instruments": self._instrument}

        self.client = oandapyV20.API(access_token=self._access_token)
        self.stream = PricingStream(
            accountID=self._account_id,
            params=self._params,
        )
        self.prices: list[float] = []
        self.in_position = False
        self.last_trade_ts = 0.0
        self.trade_cooldown_sec = 60

    # 売買判断（ここでしか注文しない）
    def _try_trade(self, rsi, prev_rsi, ma25, ma75):
        now = time.time()

        if now - self.last_trade_ts < self.trade_cooldown_sec:
            return

        if (
            not self.in_position
            and ma25 > ma75
            and rsi < 30
            and rsi > prev_rsi
        ):
            self.place_order("BUY")
            self.in_position = True
            self.last_trade_ts = now
            logging.info("BUY order executed")

        elif (
            self.in_position
            and ma25 < ma75
            and rsi > 70
            and rsi < prev_rsi
        ):
            self.place_order("SELL")
            self.in_position = False
            self.last_trade_ts = now
            logging.info("SELL order executed")

    def place_order(self, side: Literal["BUY", "SELL"]):
        order = {
            "order": {
                "instrument": self._instrument,
                "units": str(self._units if side == "BUY" else -self._units),
                "type": "MARKET",
            }
        }
        r = OrderCreate(self._account_id, data=order)
        self.client.request(r)

    # 無限ストリーム
    def price_stream_loop(self):
        if self.stream.response is None:
            raise RuntimeError("Price stream not available")

        for msg in self.stream.response:
            yield msg

    # 1ティック分の処理（止まらない）
    def handle_price_message(self, msg: dict):
        if msg.get("type") != "PRICE":
            return

        price = float(msg["bids"][0]["price"])
        self.prices.append(price)

        if len(self.prices) < 80:
            return

        close = np.array(self.prices[-80:])
        rsi_series = talib.RSI(close, timeperiod=14)
        ma25 = talib.SMA(close, timeperiod=25)
        ma75 = talib.SMA(close, timeperiod=75)

        rsi = rsi_series[-1]
        prev_rsi = rsi_series[-2]

        if np.isnan(rsi) or np.isnan(prev_rsi):
            return

        logging.info(
            f"Price={price:.5f}, RSI={rsi:.2f}, "
            f"MA25={ma25[-1]:.5f}, MA75={ma75[-1]:.5f}"
        )

        self._try_trade(rsi, prev_rsi, ma25[-1], ma75[-1])
