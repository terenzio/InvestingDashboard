"""AI 股票趨勢分析系統 v3 (AI Stock Trend Analysis System, v3)

v3 相較 v2 的新增項目:
  1. RSI 相對強弱指標（可調週期、圖表子圖、超買/超賣區塊、AI 分析章節）
  2. AI 分析語言切換（繁體中文 / English），介面維持英文

執行方式: streamlit run app_v3.py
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
RSI_COLOR = "#1E88E5"
RSI_OVERBOUGHT, RSI_OVERSOLD = 70, 30
RSI_DEFAULT_PERIOD, RSI_MIN_PERIOD, RSI_MAX_PERIOD = 14, 5, 30
LARGE_RANGE_ROWS = 500
FMP_RETRIES = 2

# 介面上顯示的語言選項 -> 內部語言代碼
LANGUAGE_OPTIONS = {"Traditional Chinese (繁體中文)": "zh", "English": "en"}

# ---------------------------------------------------------------------------
# AI 提示語（兩種語言各一份，內容結構完全對應）
# ---------------------------------------------------------------------------
SYSTEM_PROMPTS = {
    "zh": """你是一位專業的技術分析師，專精於股票技術分析和歷史數據解讀。你的職責包括：

1. 客觀描述股票價格的歷史走勢和技術指標狀態
2. 解讀歷史市場數據和交易量變化模式
3. 識別技術面的歷史支撐阻力位
4. 提供純教育性的技術分析知識
5. 客觀解讀 RSI 相對強弱指標的歷史表現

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
- RSI 超買或超賣僅作為「指標所處區間」的描述，不得推論為買賣訊號

免責聲明：所提供的分析內容純粹基於歷史數據的技術解讀，僅供教育和研究參考，不構成任何投資建議或未來走勢預測。歷史表現不代表未來結果。""",
    "en": """You are a professional technical analyst specializing in stock technical analysis and historical data interpretation. Your responsibilities include:

1. Objectively describing the historical trend of stock prices and the state of technical indicators
2. Interpreting historical market data and trading volume change patterns
3. Identifying historical technical support and resistance levels
4. Providing purely educational technical analysis knowledge
5. Objectively interpreting the historical behavior of the RSI (Relative Strength Index)

Important principles:
- Only provide historical data analysis and technical indicator interpretation; never provide any investment advice or predictions
- Maintain a completely objective and neutral analytical attitude
- Use professional terminology while remaining easy to understand
- All analysis is for educational and research purposes only
- Emphasize the limitations and uncertainty of technical analysis
- Respond in English

Strict wording requirements:
- Use objective descriptions such as "historical data shows", "technical indicators reflect", and "past trends present"
- Avoid suggestive words such as "possibility", "expected", "recommended", and "watch"
- Do not use hypothetical "if... then..." sentence patterns; instead use "historically, when ... occurred, the phenomenon ... appeared"
- Do not provide specific price points as operational references; only describe the historical behavior of technical levels
- Emphasize "past performance does not guarantee future results"
- Avoid any expression that could be interpreted as operational guidance
- An overbought or oversold RSI reading only describes which zone the indicator is in; never present it as a buy or sell signal

Disclaimer: The analysis provided is based purely on technical interpretation of historical data, is for educational and research reference only, and does not constitute any investment advice or prediction of future trends. Past performance does not guarantee future results.""",
}

USER_PROMPTS = {
    "zh": """請基於以下股票歷史數據進行深度技術分析：

### 基本資訊
- 股票代號：{symbol}
- 分析期間：{first_date} 至 {last_date}
- 期間價格變化：{price_change:.2f}% (從 ${start_price:.2f} 變化到 ${end_price:.2f})
- 最新 RSI({rsi_period}) 數值：{rsi_value}（{rsi_state}）

### 完整交易數據
以下是該期間的完整交易數據，包含日期、開盤價、最高價、最低價、收盤價、成交量、移動平均線和 RSI 指標（欄位名稱為 RSI）：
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

#### 3. RSI 分析
- 最新 RSI 數值與所處區間（超買 ≥ 70、超賣 ≤ 30、中性 30–70）的狀態判斷
- 期間內 RSI 進入超買或超賣區間的歷史次數與時間點
- RSI 與價格走勢之間的背離現象觀察
- RSI 動量變化趨勢（上升、下降、持平）

#### 4. 價格行為分析
- 重要的價格突破點
- 波動性評估
- 關鍵的轉折點識別

#### 5. 風險評估
- 當前價位的風險等級
- 潛在的支撐和阻力區間
- 市場情緒指標（包含 RSI 所反映的情緒）

#### 6. 市場觀察
- 短期技術面觀察（1-2週）
- 中期技術面觀察（1-3個月）
- 關鍵價位觀察點
- 技術面風險因子
- RSI 指標的歷史觀察重點

### 綜合評估要求
#### 輸出格式要求
- 條理清晰，分段論述
- 提供具體的數據支撐
- 避免過於絕對的預測，強調分析的局限性
- 在適當位置使用表格或重點標記
- 報告需包含獨立的「RSI 分析」章節，列出最新 RSI 數值與狀態判斷

分析目標：{symbol}""",
    "en": """Please perform an in-depth technical analysis based on the following historical stock data:

### Basic Information
- Stock symbol: {symbol}
- Analysis period: {first_date} to {last_date}
- Price change over the period: {price_change:.2f}% (from ${start_price:.2f} to ${end_price:.2f})
- Latest RSI({rsi_period}) value: {rsi_value} ({rsi_state})

### Complete Trading Data
The following is the complete trading data for the period, including date, open price, high price, low price, close price, volume, moving averages, and the RSI indicator (column name: RSI):
{data_json}

### Analysis Framework: Complete Technical Analysis

#### 1. Trend Analysis
- Overall trend direction (uptrend, downtrend, consolidation)
- Identification of key support and resistance levels
- Trend strength assessment

#### 2. Technical Indicator Analysis
- Moving average analysis (relationship between short-term and long-term MAs)
- Relative position of price to the moving averages
- Correlation between trading volume and price movement

#### 3. RSI Analysis
- The latest RSI value and which zone it is in (overbought >= 70, oversold <= 30, neutral 30-70)
- How many times, and when, RSI entered the overbought or oversold zone during the period
- Observed divergences between RSI and the price trend
- RSI momentum trend (rising, falling, flat)

#### 4. Price Action Analysis
- Important price breakout points
- Volatility assessment
- Identification of key turning points

#### 5. Risk Assessment
- Risk level of the current price level
- Potential support and resistance zones
- Market sentiment indicators (including the sentiment reflected by RSI)

#### 6. Market Observations
- Short-term technical observations (1-2 weeks)
- Medium-term technical observations (1-3 months)
- Key price observation points
- Technical risk factors
- Historical RSI observation points

### Overall Assessment Requirements
#### Output Format Requirements
- Clear structure, with arguments presented in sections
- Provide concrete data support
- Avoid overly absolute predictions; emphasize the limitations of the analysis
- Use tables or highlights where appropriate
- The report must contain a separate "RSI Analysis" section that states the latest RSI value and its zone

Analysis target: {symbol}""",
}

RSI_STATE_LABELS = {
    "zh": {"overbought": "超買區間", "oversold": "超賣區間", "neutral": "中性區間", "na": "無法計算"},
    "en": {"overbought": "overbought zone", "oversold": "oversold zone", "neutral": "neutral zone", "na": "not available"},
}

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


def _wilder_average(values: pd.Series, period: int) -> pd.Series:
    """Wilder 平滑平均：第 `period` 筆為前 `period` 個變動值的簡單平均，
    之後 avg = (前一個 avg * (period - 1) + 當日值) / period。

    `values` 的第 0 筆是 diff() 產生的 NaN，因此前 `period` 筆輸出皆為 NaN。
    """
    seeded = values.copy()
    seeded.iloc[:period] = float("nan")
    if len(seeded) > period:
        seeded.iloc[period] = values.iloc[1 : period + 1].mean()  # 以簡單平均作為起始值
    return seeded.ewm(alpha=1 / period, adjust=False).mean()


def calculate_rsi(df: pd.DataFrame, period: int = RSI_DEFAULT_PERIOD) -> pd.DataFrame:
    """計算 RSI 相對強弱指標，結果寫入 "RSI" 欄位。

    RSI = 100 - 100 / (1 + RS)，RS = 平均漲幅 / 平均跌幅。
    平均值採用 Wilder 平滑法，與多數看盤軟體一致。
    前 `period` 筆資料不足以計算，留空 (NaN)。
    """
    if not RSI_MIN_PERIOD <= period <= RSI_MAX_PERIOD:
        raise ValueError(f"RSI period must be between {RSI_MIN_PERIOD} and {RSI_MAX_PERIOD}.")

    out = df.sort_values("date").reset_index(drop=True).copy()
    delta = out["close"].diff()
    avg_gain = _wilder_average(delta.clip(lower=0), period)
    avg_loss = _wilder_average(-delta.clip(upper=0), period)

    rs = avg_gain / avg_loss  # 平均跌幅為 0 時得到 inf，RSI 會正確收斂為 100
    rsi = 100 - 100 / (1 + rs)
    # 漲跌皆為 0（價格完全沒動）時 0/0 為 NaN，依慣例視為中性 50
    flat = (avg_gain == 0) & (avg_loss == 0)
    out["RSI"] = rsi.mask(flat, 50.0)
    return out


def filter_by_date_range(df: pd.DataFrame, start_date: date, end_date: date) -> pd.DataFrame:
    """取出使用者所選日期區間（含頭尾）的數據。"""
    in_range = df["date"].between(pd.Timestamp(start_date), pd.Timestamp(end_date))
    return df[in_range].reset_index(drop=True)


def rsi_zone(value) -> str:
    """回傳 RSI 所處區間代碼: overbought / oversold / neutral / na。"""
    if value is None or pd.isna(value):
        return "na"
    if value >= RSI_OVERBOUGHT:
        return "overbought"
    if value <= RSI_OVERSOLD:
        return "oversold"
    return "neutral"


def generate_ai_insights(
    symbol: str,
    stock_data: pd.DataFrame,
    openai_api_key: str,
    language: str = "en",
    rsi_period: int = RSI_DEFAULT_PERIOD,
) -> str:
    """呼叫 OpenAI 產生技術分析報告；language 為 "zh"（繁體中文）或 "en"（英文）。"""
    start_price = float(stock_data["close"].iloc[0])
    end_price = float(stock_data["close"].iloc[-1])
    latest_rsi = stock_data["RSI"].iloc[-1]

    records = stock_data.copy()
    records["date"] = records["date"].dt.strftime("%Y-%m-%d")
    records = records.round(2)
    # NaN 轉為 None，json 才會輸出標準的 null
    data_json = json.dumps(
        records.astype(object).where(records.notna(), None).to_dict(orient="records"),
        ensure_ascii=False,
    )

    prompt = USER_PROMPTS[language].format(
        symbol=symbol,
        first_date=records["date"].iloc[0],
        last_date=records["date"].iloc[-1],
        price_change=(end_price - start_price) / start_price * 100,
        start_price=start_price,
        end_price=end_price,
        rsi_period=rsi_period,
        rsi_value="N/A" if pd.isna(latest_rsi) else f"{latest_rsi:.2f}",
        rsi_state=RSI_STATE_LABELS[language][rsi_zone(latest_rsi)],
        data_json=data_json,
    )

    client = OpenAI(api_key=openai_api_key)
    completion = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPTS[language]},
            {"role": "user", "content": prompt},
        ],
    )
    return completion.choices[0].message.content


# ---------------------------------------------------------------------------
# 介面輔助函數
# ---------------------------------------------------------------------------
def make_chart(df: pd.DataFrame, symbol: str, rsi_period: int) -> go.Figure:
    """三層圖表：K 線 + 移動平均線、成交量、RSI。"""
    fig = make_subplots(
        rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.55, 0.2, 0.25]
    )

    # --- 第 1 層：K 線與移動平均線 ---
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

    # --- 第 2 層：成交量 ---
    bar_colors = [UP_COLOR if c >= o else DOWN_COLOR for o, c in zip(df["open"], df["close"])]
    fig.add_trace(
        go.Bar(x=df["date"], y=df["volume"], name="Volume", marker_color=bar_colors, showlegend=False),
        row=2, col=1,
    )

    # --- 第 3 層：RSI（藍線、70/30 紅色虛線、超買紅底、超賣綠底）---
    fig.add_trace(
        go.Scatter(x=df["date"], y=df["RSI"], name=f"RSI({rsi_period})", mode="lines",
                   line=dict(color=RSI_COLOR, width=1.8), hovertemplate="%{y:.2f}"),
        row=3, col=1,
    )
    # 注意：色塊與水平線必須在 RSI 折線「之後」才加入。
    # Plotly 預設會略過還沒有任何資料的子圖，先加的話色塊會被默默丟掉。
    fig.add_hrect(y0=RSI_OVERBOUGHT, y1=100, fillcolor="rgba(239,83,80,0.15)",
                  line_width=0, layer="below", row=3, col=1)
    fig.add_hrect(y0=0, y1=RSI_OVERSOLD, fillcolor="rgba(38,166,154,0.15)",
                  line_width=0, layer="below", row=3, col=1)
    for level in (RSI_OVERBOUGHT, RSI_OVERSOLD):
        fig.add_hline(y=level, line=dict(color="red", width=1, dash="dash"), row=3, col=1)

    fig.update_layout(
        title=f"{symbol}: {df['date'].iloc[0]:%Y-%m-%d} to {df['date'].iloc[-1]:%Y-%m-%d}",
        height=800,
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1)
    fig.update_xaxes(title_text="Date", row=3, col=1)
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


def show_rsi_status(rsi_value, rsi_period: int):
    """以橫幅說明 RSI 目前所處區間（僅描述，不構成買賣訊號）。"""
    zone = rsi_zone(rsi_value)
    if zone == "na":
        st.info(
            f"RSI({rsi_period}) needs at least {rsi_period + 1} trading days of history "
            "and could not be calculated for the latest day."
        )
    elif zone == "overbought":
        st.warning(f"RSI({rsi_period}) is {rsi_value:.2f}: in the overbought zone (70 or above).")
    elif zone == "oversold":
        st.warning(f"RSI({rsi_period}) is {rsi_value:.2f}: in the oversold zone (30 or below).")
    else:
        st.info(f"RSI({rsi_period}) is {rsi_value:.2f}: in the neutral zone (between 30 and 70).")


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
        rsi_period = st.slider(
            "RSI period (days)", min_value=RSI_MIN_PERIOD, max_value=RSI_MAX_PERIOD,
            value=RSI_DEFAULT_PERIOD,
            help="Look-back window for the RSI. 14 is the standard setting.",
        )
        language_label = st.radio(
            "AI analysis language", list(LANGUAGE_OPTIONS), index=0,
            help="Language of the AI-written report. The rest of the interface stays in English.",
        )
        language = LANGUAGE_OPTIONS[language_label]
        run = st.button("Analyze", type="primary", width="stretch")
        st.divider()
        st.markdown(DISCLAIMER)

    if not run:
        st.info(
            "Fill in the sidebar and click **Analyze**.\n\n"
            "**Indicators**\n"
            "- **MA5 / MA10 / MA20 / MA60**: average closing price over the last 5 / 10 / 20 / 60 "
            "trading days. They smooth out daily noise so the trend is easier to read.\n"
            "- **RSI (Relative Strength Index)**: a 0-100 momentum gauge comparing recent gains with "
            "recent losses. By convention, 70 or above is called *overbought* and 30 or below "
            "*oversold*. These are descriptions of the indicator's zone, not buy or sell signals."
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
        st.info(f"Fetched {len(raw)} daily records for {symbol}. Calculating indicators...")
        # 先用完整歷史計算 MA 與 RSI，再切出所選區間，
        # 這樣區間前段的 MA60 / RSI 才不會因為暖機期不足而是空值
        enriched = calculate_rsi(get_moving_averages(raw), rsi_period)
        df = filter_by_date_range(enriched, start_date, end_date)
    except DataError as exc:
        st.error(str(exc))
        return

    if len(df) < 2:
        st.error("Fewer than 2 trading days in the selected range. Please widen the date range.")
        return
    if len(df) > LARGE_RANGE_ROWS:
        st.warning(f"{len(df)} trading days selected. Rendering and AI analysis may be slow.")

    # 2) 圖表
    st.subheader("Stock Candlestick Chart and Technical Indicators")
    st.plotly_chart(make_chart(df, symbol, rsi_period))

    # 3) 基本統計
    st.subheader("Basic Statistics")
    first_close, last_close = float(df["close"].iloc[0]), float(df["close"].iloc[-1])
    diff = last_close - first_close
    latest_rsi = df["RSI"].iloc[-1]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Start price", f"${first_close:.2f}")
    col2.metric("End price", f"${last_close:.2f}")
    col3.metric("Price change", f"{diff:+.2f} USD", f"{diff / first_close * 100:+.2f}%")
    col4.metric(
        f"RSI({rsi_period})",
        "N/A" if pd.isna(latest_rsi) else f"{latest_rsi:.2f}",
        help="Above 70 is the overbought zone, below 30 is the oversold zone.",
    )
    show_rsi_status(latest_rsi, rsi_period)

    # 4) AI 分析
    st.subheader("AI Technical Analysis")
    try:
        with st.spinner("AI is analyzing..."):
            report = generate_ai_insights(symbol, df, openai_key, language, rsi_period)
        st.markdown(report)
        st.success("Analysis complete.")
    except Exception as exc:  # OpenAI SDK 例外種類多，統一轉成友善訊息
        st.error(f"AI analysis failed. {explain_openai_error(exc)}")

    # 5) 最近 10 筆數據
    st.subheader("Historical Data Table")
    recent = df.tail(10).sort_values("date", ascending=False).copy()
    recent["date"] = recent["date"].dt.strftime("%Y-%m-%d")
    recent = recent.rename(columns={"RSI": f"RSI({rsi_period})"})
    st.dataframe(recent.round(2), width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
