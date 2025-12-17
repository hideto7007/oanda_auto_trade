import os
import logging
from dotenv import load_dotenv
from lib.oandapyV20.oandapyV20 import OandapyV20Service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

load_dotenv()


class OandaAutoTradeUseCase:
    def __init__(self):
        self.oanda_service = OandapyV20Service(
            access_token=os.getenv("ACCESS_TOKEN"),
            account_id=os.getenv("ACCOUNT_ID"),
        )

    # 永久に価格を処理する
    def execute(self):
        logging.info("Auto trade started")

        try:
            for msg in self.oanda_service.price_stream_loop():
                self.oanda_service.handle_price_message(msg)

        except KeyboardInterrupt:
            logging.info("Auto trade stopped by user")
