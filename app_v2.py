"""AI 股票趨勢分析系統 v2 (AI Stock Trend Analysis System, v2)

依據規格說明書重新實作。
執行方式: streamlit run app_v2.py
"""

import json
import re
import time
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from openai import OpenAI
from plotly.subplots import make_subplots

# ---------------------------------------------------------------------------
# 常數設定
# ---------------------------------------------------------------------------
FMP_ENDPOINT = "https://financialmodelingprep.com/stable/historical-price-eod/full"
OPENAI_MODEL = "gpt-6.1-terra"
MA_PERIODS = (5, 10, 20, 60)
MA_COLORS = {"MA5": "#F5A623", "MA10": "#2D8CF0", "MA20": "#9B51E0", "MA60": "#8D6E63"}
UP_COLOR, DOWN_COLOR = "#26A69A", "#EF5350"
LARGE_RANGE_ROWS = 500
FMP_RETRIES = 2

SYSTEM_PROMPT = """你是一位專業的技術分析師，專精於股票技術分析和歷史數據解讀。你的職責包括：

1. 客觀描述股票價格的歷史走勢和技術指標狀態
2. 解讀歷史市場數據和交易量變化模式
3. 識別技術面的歷史支撐阻力位
4. 提供純教育性的技術分析知識

重要原則：
- 僅提供歷史數據分析和技術指標解讀，絕不提供任何投資建議或預測
- 保持完全客觀中立的分析態度
- 使用專業術語但保持易懂
- 所有分析僅供教育和研究目的
- 強調技術分析的局限性和不確定性
- 使用繁體中文回答

嚴格的表達方式要求：
- 使用「歷史數據顯示」、「技術指標反映」、「過去走勢呈現」等客觀描述
- 避免「可能性」、「預期」、「建議」、「關注」等暗示性用詞
- 禁用「如果...則...」的假設句型，改用「歷史上當...時，曾出現...現象」
- 不提供具體價位的操作參考點，僅描述技術位階的歷史表現
- 強調「歷史表現不代表未來結果」
- 避免任何可能被解讀為操作指引的表達

免責聲明：所提供的分析內容純粹基於歷史數據的技術解讀，僅供教育和研究參考，不構成任何投資建議或未來走勢預測。歷史表現不代表未來結果。"""

USER_PROMPT = """請基於以下股票歷史數據進行深度技術分析：

### 基本資訊
- 股票代號：{symbol}
- 分析期間：{first_date} 至 {last_date}
- 期間價格變化：{price_change:.2f}% (從 ${start_price:.2f} 變化到 ${end_price:.2f})

### 完整交易數據
以下是該期間的完整交易數據，包含日期、開盤價、最高價、最低價、收盤價、成交量和移動平均線：
{data_json}

### 分析架構：技術面完整分析

#### 1. 趨勢分析
- 整體趨勢方向（上升、下降、盤整）
- 關鍵支撐位和阻力位識別
- 趨勢強度評估

#### 2. 技術指標分析
- 移動平均線分析（短期與長期MA的關係）
- 價格與移動平均線的相對位置
- 成交量與價格變動的關聯性

#### 3. 價格行為分析
- 重要的價格突破點
- 波動性評估
- 關鍵的轉折點識別

#### 4. 風險評估
- 當前價位的風險等級
- 潛在的支撐和阻力區間
- 市場情緒指標

#### 5. 市場觀察
- 短期技術面觀察（1-2週）
- 中期技術面觀察（1-3個月）
- 關鍵價位觀察點
- 技術面風險因子

### 綜合評估要求
#### 輸出格式要求
- 條理清晰，分段論述
- 提供具體的數據支撐
- 避免過於絕對的預測，強調分析的局限性
- 在適當位置使用表格或重點標記

分析目標：{symbol}"""

DISCLAIMER = """### 📢 Disclaimer
This system is for academic research and educational purposes only. The data and analysis results provided by the AI are for reference only and **do not constitute investment advice or financial advice**.
Users should make their own investment decisions and bear the related risks. The author of this system is not responsible for any investment actions and accepts no liability for any losses."""


class DataError(Exception):
    """可預期的資料或 API 錯誤，訊息可直接顯示給使用者。"""


# ---------------------------------------------------------------------------
# 核心函數
# ---------------------------------------------------------------------------
def get_stock_data(symbol: str, api_key: str) -> pd.DataFrame:
    """從 FMP API 取得完整歷史 OHLCV 數據（日期升序）。"""
    resp = None
    for attempt in range(FMP_RETRIES):
        try:
            # 金鑰以 params 傳遞，且錯誤訊息一律不帶出 URL，避免金鑰外洩
            resp = requests.get(
                FMP_ENDPOINT, params={"symbol": symbol, "apikey": api_key}, timeout=15
            )
            break
        except requests.exceptions.RequestException:
            if attempt == FMP_RETRIES - 1:
                raise DataError(
                    "Could not reach the FMP API (network error or timeout). "
                    "Check your connection and try again."
                )
            time.sleep(1)

    if resp.status_code in (401, 403):
        raise DataError("FMP rejected the API key. Check that the key is correct and active.")
    if resp.status_code == 429:
        raise DataError("FMP rate limit reached. Wait a moment, then try again.")
    if resp.status_code != 200:
        raise DataError(f"FMP API returned HTTP {resp.status_code}.")

    try:
        payload = resp.json()
    except ValueError:
        raise DataError("FMP API returned a response that could not be read.")

    # 失敗時 FMP 通常回傳 dict；成功時為 list
    if isinstance(payload, dict):
        detail = payload.get("Error Message") or payload.get("message") or "unknown error"
        raise DataError(f"FMP API error: {detail}")
    if not payload:
        raise DataError(
            f"No data returned for '{symbol}'. Check the ticker (examples: AAPL, MSFT, GOOGL)."
        )

    df = pd.DataFrame(payload)
    needed = ["date", "open", "high", "low", "close", "volume"]
    if any(c not in df.columns for c in needed):
        raise DataError("FMP response is missing required columns (date/open/high/low/close/volume).")

    df = df[needed].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=["close"]).drop_duplicates("date")
    return df.sort_values("date").reset_index(drop=True)


def get_moving_averages(df: pd.DataFrame) -> pd.DataFrame:
    """以收盤價計算 MA5 / MA10 / MA20 / MA60。"""
    out = df.sort_values("date").reset_index(drop=True).copy()
    for n in MA_PERIODS:
        out[f"MA{n}"] = out["close"].rolling(window=n).mean()
    return out


def filter_by_date_range(df: pd.DataFrame, start_date: date, end_date: date) -> pd.DataFrame:
    """取出使用者所選日期區間（含頭尾）的數據。"""
    in_range = df["date"].between(pd.Timestamp(start_date), pd.Timestamp(end_date))
    return df[in_range].reset_index(drop=True)


def generate_ai_insights(symbol: str, stock_data: pd.DataFrame, openai_api_key: str) -> str:
    """呼叫 OpenAI 對技術分析數據產生分析報告。"""
    start_price = float(stock_data["close"].iloc[0])
    end_price = float(stock_data["close"].iloc[-1])

    records = stock_data.copy()
    records["date"] = records["date"].dt.strftime("%Y-%m-%d")
    records = records.round(2)
    # NaN 轉為 None，json 才會輸出標準的 null
    data_json = json.dumps(
        records.astype(object).where(records.notna(), None).to_dict(orient="records"),
        ensure_ascii=False,
    )

    prompt = USER_PROMPT.format(
        symbol=symbol,
        first_date=records["date"].iloc[0],
        last_date=records["date"].iloc[-1],
        price_change=(end_price - start_price) / start_price * 100,
        start_price=start_price,
        end_price=end_price,
        data_json=data_json,
    )

    client = OpenAI(api_key=openai_api_key)
    completion = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    )
    return completion.choices[0].message.content


# ---------------------------------------------------------------------------
# 介面輔助函數
# ---------------------------------------------------------------------------
def make_chart(df: pd.DataFrame, symbol: str) -> go.Figure:
    """K 線 + 移動平均線（上圖）與成交量（下圖）。"""
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.75, 0.25]
    )
    fig.add_trace(
        go.Candlestick(
            x=df["date"], open=df["open"], high=df["high"], low=df["low"], close=df["close"],
            name="Candlestick",
            increasing_line_color=UP_COLOR, decreasing_line_color=DOWN_COLOR,
        ),
        row=1, col=1,
    )
    for name, color in MA_COLORS.items():
        fig.add_trace(
            go.Scatter(x=df["date"], y=df[name], name=name, mode="lines",
                       line=dict(color=color, width=1.5)),
            row=1, col=1,
        )
    bar_colors = [UP_COLOR if c >= o else DOWN_COLOR for o, c in zip(df["open"], df["close"])]
    fig.add_trace(
        go.Bar(x=df["date"], y=df["volume"], name="Volume", marker_color=bar_colors, showlegend=False),
        row=2, col=1,
    )
    fig.update_layout(
        title=f"{symbol}: {df['date'].iloc[0]:%Y-%m-%d} to {df['date'].iloc[-1]:%Y-%m-%d}",
        height=650,
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    fig.update_xaxes(title_text="Date", row=2, col=1)
    return fig


def explain_openai_error(exc: Exception) -> str:
    """將 OpenAI SDK 例外轉成對使用者有幫助的訊息。"""
    tips = {
        "AuthenticationError": "The OpenAI API key was rejected. Check that it is correct.",
        "PermissionDeniedError": "This OpenAI key is not allowed to use that model or region.",
        "RateLimitError": "OpenAI rate limit or quota exceeded. Check billing, or retry shortly.",
        "APIConnectionError": "Could not reach OpenAI. Check your network connection.",
        "APITimeoutError": "The OpenAI request timed out. Try again, or choose a shorter date range.",
        "NotFoundError": f"The model '{OPENAI_MODEL}' was not found for this API key.",
        "BadRequestError": "OpenAI rejected the request (the date range may be too large).",
    }
    return tips.get(type(exc).__name__, f"Unexpected error ({type(exc).__name__}).")


def validate_inputs(symbol, fmp_key, openai_key, start_date, end_date):
    """回傳錯誤訊息；通過驗證則回傳 None。"""
    if not symbol:
        return "Please enter a stock symbol (examples: AAPL, MSFT, GOOGL)."
    if not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,9}", symbol):
        return "Invalid stock symbol format. Use letters, digits, '.' or '-', e.g. AAPL or BRK-B."
    if start_date > end_date:
        return "The start date cannot be later than the end date."
    if not fmp_key:
        return "Please enter your FMP API Key."
    if not openai_key:
        return "Please enter your OpenAI API Key."
    return None


# ---------------------------------------------------------------------------
# 主程式
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="AI Stock Trend Analysis System", page_icon="📈", layout="wide")
    st.header("AI Stock Trend Analysis System", divider="rainbow")

    with st.sidebar:
        st.header("Analysis Settings", divider="rainbow")
        symbol = st.text_input(
            "Stock symbol", value="AAPL", help="US stock ticker, e.g. AAPL, MSFT, GOOGL"
        ).strip().upper()
        fmp_key = st.text_input(
            "FMP API Key", type="password",
            help="Get a key: https://site.financialmodelingprep.com/developer/docs",
        )
        openai_key = st.text_input(
            "OpenAI API Key", type="password",
            help="Get a key: https://platform.openai.com/api-keys",
        )
        start_date = st.date_input(
            "Start date", value=date.today() - timedelta(days=90), help="First day to analyze"
        )
        end_date = st.date_input("End date", value=date.today(), help="Last day to analyze")
        run = st.button("Analyze", type="primary", width="stretch")
        st.divider()
        st.markdown(DISCLAIMER)

    if not run:
        st.info(
            "Fill in the sidebar and click **Analyze**.\n\n"
            "**Indicators:** MA5 / MA10 / MA20 / MA60 are the average closing prices over the last "
            "5 / 10 / 20 / 60 trading days. They smooth out daily noise so the trend is easier to read."
        )
        return

    error = validate_inputs(symbol, fmp_key, openai_key, start_date, end_date)
    if error:
        st.error(error)
        return

    # 1) 取得並處理數據
    try:
        with st.spinner("Fetching price data..."):
            raw = get_stock_data(symbol, fmp_key)
        st.info(f"Fetched {len(raw)} daily records for {symbol}. Calculating moving averages...")
        # 先用完整歷史計算 MA，再切出所選區間，MA60 才不會在區間前段全是空值
        df = filter_by_date_range(get_moving_averages(raw), start_date, end_date)
    except DataError as exc:
        st.error(str(exc))
        return

    if len(df) < 2:
        st.error("Fewer than 2 trading days in the selected range. Please widen the date range.")
        return
    if len(df) > LARGE_RANGE_ROWS:
        st.warning(f"{len(df)} trading days selected. Rendering and AI analysis may be slow.")

    # 2) K 線圖
    st.subheader("Stock Candlestick Chart and Technical Indicators")
    st.plotly_chart(make_chart(df, symbol))

    # 3) 基本統計
    st.subheader("Basic Statistics")
    first_close, last_close = float(df["close"].iloc[0]), float(df["close"].iloc[-1])
    diff = last_close - first_close
    col1, col2, col3 = st.columns(3)
    col1.metric("Start price", f"${first_close:.2f}")
    col2.metric("End price", f"${last_close:.2f}")
    col3.metric("Price change", f"{diff:+.2f} USD", f"{diff / first_close * 100:+.2f}%")

    # 4) AI 分析
    st.subheader("AI Technical Analysis")
    try:
        with st.spinner("AI is analyzing..."):
            report = generate_ai_insights(symbol, df, openai_key)
        st.markdown(report)
        st.success("Analysis complete.")
    except Exception as exc:  # OpenAI SDK 例外種類多，統一轉成友善訊息
        st.error(f"AI analysis failed. {explain_openai_error(exc)}")

    # 5) 最近 10 筆數據
    st.subheader("Historical Data Table")
    recent = df.tail(10).sort_values("date", ascending=False).copy()
    recent["date"] = recent["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(recent.round(2), width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
