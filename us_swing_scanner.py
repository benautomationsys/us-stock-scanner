import datetime
import os
import requests
import yfinance as yf

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

WATCHLIST = [
    "QQQ",
    "SPY",
    "NVDA",
    "AMD",
    "META",
    "TSLA",
    "PLTR",
    "COIN",
    "MSTR",
    "ARM",
]

TAKE_PROFIT_PCT = 0.05
STOP_LOSS_PCT = 0.025


def send_telegram(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
    }
    res = requests.post(url, json=payload, timeout=10)
    res.raise_for_status()


def is_earnings_soon(ticker_obj, days_ahead=5) -> bool:
    try:
        cal = ticker_obj.calendar
        if cal is not None and "Earnings Date" in cal:
            earnings_dates = cal["Earnings Date"]
            today = datetime.date.today()
            for ed in earnings_dates:
                if hasattr(ed, "date"):
                    ed = ed.date()
                if 0 <= (ed - today).days <= days_ahead:
                    return True
    except Exception:
        pass
    return False


def analyze_stock(symbol: str):
    ticker = yf.Ticker(symbol)
    if is_earnings_soon(ticker, days_ahead=5):
        print(f"[{symbol}] ข้าม: ใกล้วันประกาศงบ")
        return

    df = ticker.history(period="3mo", interval="1d")
    if len(df) < 55:
        return

    df["EMA20"] = df["Close"].ewm(span=20, adjust=False).mean()
    df["EMA50"] = df["Close"].ewm(span=50, adjust=False).mean()
    df["VOL_AVG20"] = df["Volume"].rolling(20).mean()
    df["HIGH15"] = df["High"].rolling(15).max().shift(1)

    delta = df["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss
    df["RSI"] = 100 - (100 / (1 + rs))

    today = df.iloc[-1]
    prev = df.iloc[-2]
    price = float(today["Close"])

    signal_type = None
    near_ema20 = abs(price - today["EMA20"]) / today["EMA20"] <= 0.012

    if (
        today["EMA20"] > today["EMA50"]
        and near_ema20
        and price > prev["Close"]
        and today["RSI"] < 60
    ):
        signal_type = "สูตร A: ย่อแตะแนวรับ EMA20 แล้วเริ่มเด้ง"
    elif (
        price > today["HIGH15"]
        and today["Volume"] > today["VOL_AVG20"] * 1.5
        and today["RSI"] < 75
    ):
        signal_type = "สูตร B: เบรกแนวต้าน 15 วัน + วอลุ่มพุ่ง"

    if signal_type:
        tp_price = price * (1 + TAKE_PROFIT_PCT)
        sl_price = price * (1 - STOP_LOSS_PCT)
        vol_ratio = today["Volume"] / today["VOL_AVG20"]

        msg = (
            f"<b>สัญญาณเก็งกำไร 2–5 วัน: {symbol}</b>\n"
            f"รูปแบบ: {signal_type}\n"
            f"ราคาปัจจุบัน: <b>${price:.2f}</b>\n"
            f"โซนตั้ง Limit ซื้อ: <b>${price*0.997:.2f} – ${price:.2f}</b>\n"
            f"เป้าขาย (+5%): <b>${tp_price:.2f}</b> | ตัดขาดทุน (-2.5%): <b>${sl_price:.2f}</b>\n"
            f"วอลุ่ม: {vol_ratio:.1f}x | RSI: {today['RSI']:.1f}"
        )
        send_telegram(msg)
        print(f"ส่งแจ้งเตือน {symbol} สำเร็จ")
    else:
        print(f"[{symbol}] ยังไม่เข้าเงื่อนไข")


def send_heartbeat():
    send_telegram("<b>บอทเริ่มทำงานแล้ววันนี้</b> — กำลังสแกนหุ้นสหรัฐฯ 10 ตัว")

if __name__ == "__main__":
    send_heartbeat()
    for sym in WATCHLIST:
        analyze_stock(sym)
        


