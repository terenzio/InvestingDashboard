"""AI 股票趨勢分析系統 (AI Stock Trend Analysis System)

執行方式: streamlit run app.py
"""

import json
import re
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from openai import OpenAI
from plotly.subplots import make_subplots

FMP_URL = "https://financialmodelingprep.com/stable/historical-price-eod/full"
AI_MODEL = "gpt-6.1-terra"
MA_WINDOWS = [5, 10, 20, 60]
MA_COLORS = {"MA5": "#FF9800", "MA10": "#2196F3", "MA20": "#9C27B0", "MA60": "#795548"}
LARGE_DATA_THRESHOLD = 500  # 超過此筆數時顯示警告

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

USER_PROMPT_TEMPLATE = """請基於以下股票歷史數據進行深度技術分析：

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


def get_stock_data(symbol: str, api_key: str) -> pd.DataFrame:
    """從 FMP API 獲取股票完整歷史價格數據，依日期升序回傳。"""
    # 使用 params 傳遞金鑰；錯誤訊息中不得洩露金鑰
    try:
        resp = requests.get(FMP_URL, params={"symbol": symbol, "apikey": api_key}, timeout=15)
    except requests.exceptions.Timeout:
        raise RuntimeError("The FMP API request timed out. Please try again later.")
    except requests.exceptions.RequestException:
        raise RuntimeError("Could not connect to the FMP API. Check your network connection.")

    if resp.status_code in (401, 403):
        raise RuntimeError("FMP rejected the API key. Check that your FMP API key is correct.")
    if resp.status_code == 429:
        raise RuntimeError("FMP rate limit reached. Please wait a moment and try again.")
    if resp.status_code != 200:
        raise RuntimeError(f"FMP API returned HTTP {resp.status_code}.")

    try:
        payload = resp.json()
    except ValueError:
        raise RuntimeError("FMP API returned an unreadable response.")

    # FMP 錯誤時通常回傳 dict（含 Error Message），成功時為 list
    if isinstance(payload, dict):
        msg = payload.get("Error Message") or payload.get("message") or "Unknown error"
        raise RuntimeError(f"FMP API error: {msg}")
    if not payload:
        raise RuntimeError(
            f"No data found for symbol '{symbol}'. Check the ticker (examples: AAPL, MSFT, GOOGL)."
        )

    df = pd.DataFrame(payload)
    required = {"date", "open", "high", "low", "close", "volume"}
    if not required.issubset(df.columns):
        raise RuntimeError("FMP response is missing required price columns.")

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)  # 升序，確保時間序列一致
    return df[["date", "open", "high", "low", "close", "volume"]]


def get_moving_averages(df: pd.DataFrame) -> pd.DataFrame:
    """計算 MA5 / MA10 / MA20 / MA60（以收盤價 rolling 平均）。"""
    out = df.sort_values("date").reset_index(drop=True).copy()
    for w in MA_WINDOWS:
        out[f"MA{w}"] = out["close"].rolling(window=w).mean()
    return out


def filter_by_date_range(df: pd.DataFrame, start_date: date, end_date: date) -> pd.DataFrame:
    """依使用者選擇的日期範圍過濾數據。"""
    mask = (df["date"] >= pd.Timestamp(start_date)) & (df["date"] <= pd.Timestamp(end_date))
    return df.loc[mask].reset_index(drop=True)


def generate_ai_insights(symbol: str, stock_data: pd.DataFrame, openai_api_key: str) -> str:
    """使用 OpenAI o4-mini 對技術數據進行分析。"""
    start_price = float(stock_data["close"].iloc[0])
    end_price = float(stock_data["close"].iloc[-1])
    price_change = (end_price - start_price) / start_price * 100

    export = stock_data.copy()
    export["date"] = export["date"].dt.strftime("%Y-%m-%d")
    export = export.round(2).astype(object).where(export.notna(), None)  # NaN -> null
    data_json = json.dumps(export.to_dict(orient="records"), ensure_ascii=False)

    user_prompt = USER_PROMPT_TEMPLATE.format(
        symbol=symbol,
        first_date=export["date"].iloc[0],
        last_date=export["date"].iloc[-1],
        price_change=price_change,
        start_price=start_price,
        end_price=end_price,
        data_json=data_json,
    )

    client = OpenAI(api_key=openai_api_key)
    response = client.chat.completions.create(
        model=AI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content


def build_chart(df: pd.DataFrame, symbol: str) -> go.Figure:
    """繪製 K 線圖、移動平均線與成交量。"""
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.75, 0.25]
    )
    fig.add_trace(
        go.Candlestick(
            x=df["date"], open=df["open"], high=df["high"], low=df["low"], close=df["close"],
            name="Candlestick",
            increasing_line_color="#26A69A", decreasing_line_color="#EF5350",
        ),
        row=1, col=1,
    )
    for name, color in MA_COLORS.items():
        fig.add_trace(
            go.Scatter(x=df["date"], y=df[name], mode="lines", name=name, line=dict(color=color, width=1.5)),
            row=1, col=1,
        )
    colors = ["#26A69A" if c >= o else "#EF5350" for o, c in zip(df["open"], df["close"])]
    fig.add_trace(
        go.Bar(x=df["date"], y=df["volume"], name="Volume", marker_color=colors, showlegend=False),
        row=2, col=1,
    )
    fig.update_layout(
        title=f"{symbol} Price Chart ({df['date'].iloc[0]:%Y-%m-%d} to {df['date'].iloc[-1]:%Y-%m-%d})",
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=650,
        hovermode="x unified",
    )
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    fig.update_xaxes(title_text="Date", row=2, col=1)
    return fig


def main():
    st.set_page_config(page_title="AI Stock Trend Analysis System", page_icon="📈", layout="wide")
    # st.title 不支援 divider 參數，改用 st.header 以實現彩虹分隔線
    st.header("AI Stock Trend Analysis System", divider="rainbow")

    # ---------- 側邊欄 ----------
    with st.sidebar:
        st.header("Analysis Settings", divider="rainbow")
        symbol = st.text_input("Stock symbol", value="AAPL", help="US tickers, e.g. AAPL, MSFT, GOOGL").strip().upper()
        fmp_key = st.text_input(
            "FMP API Key", type="password",
            help="Get a key at https://site.financialmodelingprep.com/developer/docs",
        )
        openai_key = st.text_input(
            "OpenAI API Key", type="password",
            help="Get a key at https://platform.openai.com/api-keys",
        )
        start_date = st.date_input("Start date", value=date.today() - timedelta(days=90),
                                   help="First day of the analysis period")
        end_date = st.date_input("End date", value=date.today(),
                                 help="Last day of the analysis period")
        analyze = st.button("Analyze", type="primary", width="stretch")
        st.divider()
        st.markdown(DISCLAIMER)

    if not analyze:
        st.info(
            "Enter a stock symbol, your API keys and a date range in the sidebar, then click **Analyze**.\n\n"
            "- **MA5/MA10/MA20/MA60**: average closing price over the last 5/10/20/60 trading days; "
            "they smooth price action and show trend direction."
        )
        return

    # ---------- 輸入驗證 ----------
    if not symbol:
        st.error("Please enter a stock symbol (e.g. AAPL, MSFT, GOOGL).")
        return
    if not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,9}", symbol):
        st.error("Invalid stock symbol format. Use letters only, e.g. AAPL, MSFT, GOOGL.")
        return
    if start_date > end_date:
        st.error("The start date cannot be later than the end date.")
        return
    if not fmp_key or not openai_key:
        st.error("Please enter both the FMP API Key and the OpenAI API Key.")
        return

    # ---------- 數據獲取與處理 ----------
    try:
        with st.status("Fetching and processing data...", expanded=False) as status:
            st.write(f"Fetching historical prices for {symbol} from FMP")
            raw = get_stock_data(symbol, fmp_key)
            st.write("Calculating moving averages (MA5, MA10, MA20, MA60)")
            # 先在完整歷史上計算 MA，再依日期過濾，避免 MA60 在期間初段全為空值
            full = get_moving_averages(raw)
            df = filter_by_date_range(full, start_date, end_date)
            status.update(label="Data ready", state="complete")
    except RuntimeError as e:
        st.error(f"{e}")
        return

    if df.empty:
        st.error("No trading data in the selected date range. Try widening the range.")
        return
    if len(df) < 2:
        st.warning("Only one trading day found in this range; price change cannot be computed.")
        return
    if len(df) > LARGE_DATA_THRESHOLD:
        st.warning(f"The range contains {len(df)} trading days. Charting and AI analysis may be slow.")

    # ---------- 圖表 ----------
    st.subheader("Stock Candlestick Chart and Technical Indicators")
    st.plotly_chart(build_chart(df, symbol))

    # ---------- 基本統計 ----------
    st.subheader("Basic Statistics")
    start_price = float(df["close"].iloc[0])
    end_price = float(df["close"].iloc[-1])
    change = end_price - start_price
    pct = change / start_price * 100
    c1, c2, c3 = st.columns(3)
    c1.metric("Start price", f"${start_price:.2f}")
    c2.metric("End price", f"${end_price:.2f}")
    c3.metric("Price change", f"${change:+.2f}", f"{pct:+.2f}%")

    # ---------- AI 分析 ----------
    st.subheader("AI Technical Analysis")
    try:
        with st.spinner("AI is analyzing..."):
            report = generate_ai_insights(symbol, df, openai_key)
        st.markdown(report)
        st.success("Analysis complete.")
    except Exception as e:  # OpenAI SDK 例外種類多，統一給出友善訊息
        name = type(e).__name__
        hints = {
            "AuthenticationError": "The OpenAI API key was rejected. Check that it is correct.",
            "RateLimitError": "OpenAI rate limit or quota exceeded. Check your plan/billing or retry later.",
            "APIConnectionError": "Could not reach OpenAI. Check your network connection.",
            "NotFoundError": f"The model '{AI_MODEL}' is not available to this API key.",
        }
        st.error(f"AI analysis failed: {hints.get(name, name)}")

    # ---------- 歷史數據表 ----------
    st.subheader("Historical Data Table")
    table = df.tail(10).sort_values("date", ascending=False).copy()
    table["date"] = table["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(table.round(2), width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
