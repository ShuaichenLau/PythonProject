# pip install yfinance
import yfinance as yf


# ① 公司名 → 股票代码（LLM 传中文名时用得上）
NAME2TICKER = {
    "苹果公司": "AAPL", "苹果": "AAPL", "apple": "AAPL",
    "微软公司": "MSFT", "微软": "MSFT", "microsoft": "MSFT",
    "谷歌公司": "GOOGL", "谷歌": "GOOGL", "alphabet": "GOOGL",
    "亚马逊": "AMZN", "特斯拉": "TSLA", "英伟达": "NVDA",
    "脸书": "META", "meta": "META",
}


def _resolve_ticker(company: str) -> str:
    """公司名或代码 → 标准 ticker"""
    key = company.strip()
    return NAME2TICKER.get(key, NAME2TICKER.get(key.lower(), key.upper()))


def _guess_currency(symbol: str) -> str:
    """A股 .SS/.SZ → CNY，港股 .HK → HKD，其余按美元"""
    if symbol.endswith((".SS", ".SZ")):
        return "CNY"
    if symbol.endswith(".HK"):
        return "HKD"
    return "USD"


# @tool
def get_stock_price(company: str, timeframe: str = "today") -> str:
    """获取指定公司的股票价格信息。

    Args:
        company: 公司名称或股票代码，例如 "苹果公司"、"微软公司"、"AAPL"
        timeframe: 时间范围，可选 today（今日）、week（本周）、month（本月）
    """
    ticker = _resolve_ticker(company)

    if timeframe not in ("today", "week", "month"):
        return f"不支持的时间范围「{timeframe}」，请使用 today / week / month"

    try:
        t = yf.Ticker(ticker)

        # ② 今日：用 fast_info（不发完整请求，快）
        if timeframe == "today":
            fi = t.fast_info
            current = float(fi["last_price"])
            prev = float(fi["previous_close"])
            label, high, low = "今日", fi["day_high"], fi["day_low"]

        # ③ 本周/本月：拉日线算区间涨跌
        else:
            period = "1mo" if timeframe == "week" else "3mo"
            hist = t.history(period=period, interval="1d")
            if hist.empty:
                return f"未找到「{company}」（{ticker}）的行情数据，请确认名称或代码。"
            current = float(hist["Close"].iloc[-1])
            prev = (float(hist["Close"].iloc[-6]) if timeframe == "week" and len(hist) >= 6
                    else float(hist["Close"].iloc[0]))
            label = "本周" if timeframe == "week" else "本月"
            high, low = float(hist["High"].max()), float(hist["Low"].min())

        change = current - prev
        change_pct = (change / prev * 100) if prev else 0.0
        cur_unit = _guess_currency(ticker)

        return (
            f"{company}（{ticker}）{label}行情：\n"
            f"最新价：{current:.2f} {cur_unit}\n"
            f"{label}初价：{prev:.2f} {cur_unit}\n"
            f"涨跌：{change:+.2f}（{change_pct:+.2f}%）\n"
            f"{label}区间：最高 {high:.2f}，最低 {low:.2f}\n"
            f"数据仅供参考，不构成投资建议。"
        )

    except Exception as e:
        return f"查询「{company}」（{ticker}）股票失败：{type(e).__name__}: {e}"


if __name__ == "__main__":
    print(get_stock_price.invoke({"company": "苹果公司", "timeframe": "today"}))
    print(get_stock_price.invoke({"company": "MSFT", "timeframe": "week"}))
    print(get_stock_price.invoke({"company": "不存在的公司"}))