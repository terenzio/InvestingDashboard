# 規格說明書：AI 股票趨勢分析系統 v4（`app_v4.py`）

> **本文件的目的。** 讓工程師或 AI 代理人只讀這份文件，就能重建出行為與 `app_v4.py` 相同的應用程式。凡是必須逐字照抄的內容（常數、提示語、訊息字串、公式）都以原文完整列出；其餘部分則以「必須具備的行為」描述。
>
> 對照檔案：`spec_v4.md` 是同一份規格的英文版。若兩份內容有出入，以程式碼區塊為準，其次以英文版為準。
>
> **語言規則。** 本文件的中文一律使用繁體中文。程式中的介面文字（按鈕、標籤、提示、錯誤訊息）刻意維持**英文**，所以下文引用這些字串時保留英文原文，不可翻譯。

## 1. 要建置什麼

一支單一檔案的 **Streamlit** 網頁應用程式，功能如下：

1. 讓使用者選擇**市場**：美國（資料來自 Financial Modeling Prep，簡稱 FMP）或台灣（資料來自 FinMind）；
2. 下載單一股票的每日價格歷史（開盤、最高、最低、收盤、成交量）；
3. 計算四條移動平均線（MA5、MA10、MA20、MA60）與 RSI；
4. 繪製一張互動式的三層 Plotly 圖表（K 線加均線、成交量、RSI）；
5. 顯示基本統計資訊與最新 RSI；
6. 請 OpenAI 模型撰寫一份「僅描述歷史、純教育性」的技術分析報告，語言由使用者選擇**繁體中文或英文**；
7. 以表格顯示最近 10 個交易日的資料。

硬性規定：

- **使用者介面一律為英文。** 只有 AI 撰寫的報告可以是繁體中文。
- AI **絕不可**提供投資建議、預測或買賣訊號。第 9 節的提示語負責落實這一點，且必須逐字使用。
- API 金鑰不得儲存、不得記錄到日誌、不得出現在錯誤訊息中。

## 2. 交付內容與檔案配置

| 檔案 | 內容 |
|---|---|
| `app_v4.py` | 整個應用程式（單一檔案，包含 `main()` 函式與 `if __name__ == "__main__": main()`）。 |
| `requirements.txt` | 內容必須與下方區塊完全相同。 |

```text
streamlit>=1.50.0
requests
pandas
numpy
plotly
openai>=1.0.0
```

執行指令：`streamlit run app_v4.py`。必須能在 Python 3.9 以上執行，因此**不可**使用 `X | Y` 形式的型別提示，也不可使用 `match` 敘述。

使用的匯入：`json`、`re`、`time`、`datetime.date`、`datetime.timedelta`、`pandas as pd`、`plotly.graph_objects as go`、`requests`、`streamlit as st`、`openai.OpenAI`、`plotly.subplots.make_subplots`。

## 3. 與版本相關的實作規則

以下都是實際踩過的坑，忽略它們會產生警告或錯誤。

1. `st.title()` 不接受 `divider` 參數。頁面標題請用 `st.header("...", divider="rainbow")`。
2. Streamlit 1.50：`use_container_width` 已被棄用。`st.button` 與 `st.dataframe` 請使用 `width="stretch"`。
3. **不要**對 `st.plotly_chart` 傳入 `width`（或任何額外關鍵字參數）。在 Streamlit 1.50 中它會被當成 Plotly 關鍵字參數，並印出「The keyword arguments have been deprecated」警告。圖表預設就會填滿寬度，直接呼叫 `st.plotly_chart(fig)` 即可。
4. 使用 OpenAI v1 用戶端：`OpenAI(api_key=...)` 搭配 `client.chat.completions.create(...)`。不可使用舊版 `ChatCompletion.create`。**不要**傳入 `temperature` 或 `max_tokens`（推理型模型會拒絕這些參數）。
5. 側邊欄的股票代碼輸入框必須使用**依市場而異的 `key`**（`symbol_us`、`symbol_tw`），這樣切換市場時預設值才會跟著改變。

## 4. 常數與市場設定（逐字照抄）

```python
FMP_ENDPOINT = "https://financialmodelingprep.com/stable/historical-price-eod/full"
FINMIND_ENDPOINT = "https://api.finmindtrade.com/api/v4/data"
# 台股只下載「起始日前 WARMUP_DAYS 天」到結束日的資料；
# 這段暖機期讓 MA60 與 RSI（Wilder 平滑）在所選區間一開始就有可靠數值
WARMUP_DAYS = 400
OPENAI_MODEL = "gpt-6.1-terra"
MA_PERIODS = (5, 10, 20, 60)
MA_COLORS = {"MA5": "#F5A623", "MA10": "#2D8CF0", "MA20": "#9B51E0", "MA60": "#8D6E63"}
RSI_COLOR = "#1E88E5"
RSI_OVERBOUGHT, RSI_OVERSOLD = 70, 30
RSI_DEFAULT_PERIOD, RSI_MIN_PERIOD, RSI_MAX_PERIOD = 14, 5, 30
LARGE_RANGE_ROWS = 500
HTTP_RETRIES = 2

# 市場設定：介面選項 -> 該市場的資料來源、幣別、代碼格式與 K 線顏色
MARKETS = {
    "United States (FMP)": dict(
        code="us", name="United States", currency="USD", currency_symbol="$",
        default_symbol="AAPL", examples="AAPL, MSFT, GOOGL",
        symbol_pattern=r"[A-Z][A-Z0-9.\-]{0,9}",
        symbol_help="US stock ticker, e.g. AAPL, MSFT, GOOGL",
        symbol_error="Invalid stock symbol format. Use letters, digits, '.' or '-', e.g. AAPL or BRK-B.",
        up_color="#26A69A", down_color="#EF5350",  # 美股慣例：綠漲紅跌
    ),
    "Taiwan (FinMind)": dict(
        code="tw", name="Taiwan (TWSE / TPEx)", currency="TWD", currency_symbol="NT$",
        default_symbol="2330", examples="2330, 2317, 0050",
        symbol_pattern=r"\d{4,6}[A-Z]{0,2}",
        symbol_help="Taiwan stock code without any suffix, e.g. 2330 (TSMC), 2317 (Hon Hai), 0050 (ETF)",
        symbol_error="Invalid Taiwan stock code. Use 4-6 digits, optionally followed by letters "
                     "for some ETFs (examples: 2330, 0050, 00632R). Do not add '.TW'.",
        up_color="#EF5350", down_color="#26A69A",  # 台股慣例：紅漲綠跌
    ),
}
US_MARKET = MARKETS["United States (FMP)"]

# 介面上顯示的語言選項 -> 內部語言代碼
LANGUAGE_OPTIONS = {"Traditional Chinese (繁體中文)": "zh", "English": "en"}
```

補充說明：

- `WARMUP_DAYS = 400` 只用於台股（見 6.4 節）。
- 不再有 `UP_COLOR` 這類常數；K 線顏色來自市場字典：**美股 = 綠漲紅跌，台股 = 紅漲綠跌**。
- `OPENAI_MODEL = "gpt-6.1-terra"` 是專案擁有者指定的模型，尚未以真實帳號驗證。若呼叫時出現「找不到模型」，修改這一個常數即可。

## 5. 使用者介面

### 5.1 頁面

```python
st.set_page_config(page_title="AI Stock Trend Analysis System", page_icon="📈", layout="wide")
st.header("AI Stock Trend Analysis System", divider="rainbow")
```

### 5.2 側邊欄（放在 `with st.sidebar:` 內，依下列順序）

| # | 元件 | 標籤 | 預設值／選項 | 說明文字（help） |
|---|---|---|---|---|
| 0 | `st.header(..., divider="rainbow")` | `Analysis Settings` | | |
| 1 | `st.radio` | `Market` | 選項為 `MARKETS` 的鍵，`index=0`（美國） | `United States uses Financial Modeling Prep (FMP). Taiwan uses FinMind.` |
| 2 | `st.text_input` | `Stock symbol` | `market["default_symbol"]`，`key=f"symbol_{market['code']}"`；結果做 `.strip().upper()` | `market["symbol_help"]` |
| 3a | `st.text_input(type="password")`，**僅美股** | `FMP API Key` | 空白 | `Get a key: https://site.financialmodelingprep.com/developer/docs` |
| 3b | `st.text_input(type="password")`，**僅台股** | `FinMind API Token (optional)` | 空白 | `Optional. Works without a token at a lower request limit. Register for a free token: https://finmindtrade.com` |
| 4 | `st.text_input(type="password")` | `OpenAI API Key` | 空白 | `Get a key: https://platform.openai.com/api-keys` |
| 5 | `st.date_input` | `Start date` | `date.today() - timedelta(days=90)` | `First day to analyze` |
| 6 | `st.date_input` | `End date` | `date.today()` | `Last day to analyze` |
| 7 | `st.slider` | `RSI period (days)` | 最小 5、最大 30、預設 14（使用常數） | `Look-back window for the RSI. 14 is the standard setting.` |
| 8 | `st.radio` | `AI analysis language` | 選項為 `LANGUAGE_OPTIONS` 的鍵，`index=0`（繁體中文） | `Language of the AI-written report. The rest of the interface stays in English.` |
| 9 | `st.button` | `Analyze` | `type="primary"`、`width="stretch"` | |
| 10 | `st.divider()`，接著 `st.markdown(DISCLAIMER)` | | | |

`DISCLAIMER`（逐字照抄）：

```markdown
### 📢 Disclaimer
This system is for academic research and educational purposes only. The data and analysis results provided by the AI are for reference only and **do not constitute investment advice or financial advice**.
Users should make their own investment decisions and bear the related risks. The author of this system is not responsible for any investment actions and accepts no liability for any losses.
```

### 5.3 按下按鈕之前

顯示下列內容後直接 `return`：

```python
st.info(
    "Fill in the sidebar and click **Analyze**. Choose **United States** (data from FMP) "
    "or **Taiwan** (data from FinMind, no API key required) in the *Market* box first.\n\n"
    "**Indicators**\n"
    "- **MA5 / MA10 / MA20 / MA60**: average closing price over the last 5 / 10 / 20 / 60 "
    "trading days. They smooth out daily noise so the trend is easier to read.\n"
    "- **RSI (Relative Strength Index)**: a 0-100 momentum gauge comparing recent gains with "
    "recent losses. By convention, 70 or above is called *overbought* and 30 or below "
    "*oversold*. These are descriptions of the indicator's zone, not buy or sell signals."
)
```

### 5.4 按下按鈕之後的處理順序

1. 呼叫 `validate_inputs(...)`；若回傳訊息，執行 `st.error(message)` 並停止。
2. 在 `with st.spinner("Fetching price data..."):` 內呼叫 `get_stock_data(...)`。
3. `st.info(f"Fetched {len(raw)} daily records for {symbol} ({market['name']}). Calculating indicators...")`。
4. 若為台股：`st.caption("Taiwan prices come from FinMind in TWD and are not adjusted for dividends or splits, so ex-dividend days can appear as small price gaps.")`。
5. **先對完整下載的歷史資料計算指標，再篩選日期**：`enriched = calculate_rsi(get_moving_averages(raw), rsi_period)`；`df = filter_by_date_range(enriched, start_date, end_date)`。（若先篩選再計算，區間前段的 MA60 與 RSI 會是空值。）
6. 步驟 2 到 5 中只要出現 `DataError`：`st.error(str(exc))` 並停止。
7. 若 `len(df) < 2`：`st.error("Fewer than 2 trading days in the selected range. Please widen the date range.")` 並停止。
8. 若 `len(df) > 500`：`st.warning(f"{len(df)} trading days selected. Rendering and AI analysis may be slow.")`（繼續執行）。
9. 由上而下顯示下列四個結果區塊。

### 5.5 結果區塊

**a) `st.subheader("Stock Candlestick Chart and Technical Indicators")`**，接著 `st.plotly_chart(make_chart(df, symbol, rsi_period, market))`。細節見第 8 節。

**b) `st.subheader("Basic Statistics")`**，使用 `st.columns(4)`：

| 欄 | `st.metric` |
|---|---|
| 1 | 標籤 `Start price`，值 `f"{cs}{first_close:,.2f}"`（`df` 的第一筆收盤價） |
| 2 | 標籤 `End price`，值 `f"{cs}{last_close:,.2f}"`（`df` 的最後一筆收盤價） |
| 3 | 標籤 `Price change`，值 `f"{diff:+,.2f} {cur}"`，delta `f"{diff / first_close * 100:+.2f}%"`，台股 `delta_color="inverse"`，美股 `"normal"` |
| 4 | 標籤 `RSI({period})`，值為 NaN 時 `"N/A"`，否則 `f"{rsi:.2f}"`，`help="Above 70 is the overbought zone, below 30 is the oversold zone."` |

`cs` = 市場的 `currency_symbol`，`cur` = 市場的 `currency`，`diff = last_close - first_close`。欄位下方呼叫 `show_rsi_status(latest_rsi, rsi_period)`：

| RSI 區間（`rsi_zone`） | Streamlit 呼叫 | 文字 |
|---|---|---|
| `na` | `st.info` | `f"RSI({p}) needs at least {p + 1} trading days of history and could not be calculated for the latest day."` |
| `overbought`（值 >= 70） | `st.warning` | `f"RSI({p}) is {v:.2f}: in the overbought zone (70 or above)."` |
| `oversold`（值 <= 30） | `st.warning` | `f"RSI({p}) is {v:.2f}: in the oversold zone (30 or below)."` |
| `neutral` | `st.info` | `f"RSI({p}) is {v:.2f}: in the neutral zone (between 30 and 70)."` |

**c) `st.subheader("AI Technical Analysis")`**：在 `with st.spinner("AI is analyzing..."):` 內呼叫 `generate_ai_insights(symbol, df, openai_key, language, rsi_period, market)`；接著 `st.markdown(report)` 與 `st.success("Analysis complete.")`。整段包在 `try/except Exception as exc` 中，失敗時顯示 `st.error(f"AI analysis failed. {explain_openai_error(exc)}")`。這裡的失敗**不可**影響上方與下方的區塊顯示。

**d) `st.subheader("Historical Data Table")`**：取 `df.tail(10)`，依 `date` 由新到舊排序，將 `date` 格式化為 `YYYY-MM-DD`，把 `RSI` 欄位改名為 `RSI({period})`，四捨五入到小數兩位，以 `st.dataframe(..., width="stretch", hide_index=True)` 顯示。欄位順序：date、open、high、low、close、volume、MA5、MA10、MA20、MA60、RSI(n)。

## 6. 資料層

所有價格函式都回傳 `pandas.DataFrame`，欄位固定為 `date`（datetime64）、`open`、`high`、`low`、`close`、`volume`，依日期遞增排序並重設整數索引。可預期的失敗要丟出 `DataError(Exception)`，其訊息會原樣顯示給使用者。

### 6.1 共用的 HTTP 輔助函式

`_get_with_retry(url, params, service)` 呼叫 `requests.get(url, params=params, timeout=15)`。遇到 `requests.exceptions.RequestException` 時先 `time.sleep(1)` 再重試；共嘗試 `HTTP_RETRIES`（2）次後丟出：

`DataError(f"Could not reach the {service} API (network error or timeout). Check your connection and try again.")`

訊息**不可**包含網址、參數或金鑰（直接使用 `requests` 的例外訊息會洩漏金鑰）。

### 6.2 `get_stock_data(market, symbol, api_key, start_date, end_date)`

分派函式：`market["code"] == "tw"` 時呼叫 `get_stock_data_finmind(symbol, start_date, end_date, api_key)`；否則呼叫 `get_stock_data_fmp(symbol, api_key)`。

### 6.3 美股：`get_stock_data_fmp(symbol, api_key)`

- `GET https://financialmodelingprep.com/stable/historical-price-eod/full`，參數為 `symbol`、`apikey`。不帶日期參數：它會回傳完整歷史，正好滿足指標計算所需。
- 成功時的回應是 JSON **陣列**，例如 `{"symbol":"AAPL","date":"2025-02-04","open":227.2,"high":233.13,"low":226.65,"close":232.8,"volume":44489128,"change":5.6,"changePercent":2.46479,"vwap":230.86}`。
- 錯誤處理依下列順序（訊息逐字照抄）：

| 條件 | `DataError` 訊息 |
|---|---|
| HTTP 401 或 403 | `FMP rejected the API key. Check that the key is correct and active.` |
| HTTP 429 | `FMP rate limit reached. Wait a moment, then try again.` |
| 其他非 200 狀態 | `f"FMP API returned HTTP {code}."` |
| 回應內容不是 JSON | `FMP API returned a response that could not be read.` |
| 回應是 JSON 物件（dict） | `f"FMP API error: {detail}"`，其中 detail = `payload["Error Message"]` 或 `payload["message"]` 或 `unknown error` |
| 空陣列 | `f"No data returned for '{symbol}'. Check the ticker (examples: AAPL, MSFT, GOOGL)."` |
| 缺少必要欄位 | `FMP response is missing required columns (date/open/high/low/close/volume).` |

- 之後只保留六個欄位，用 `pd.to_datetime` 轉換 `date`，刪除 `close` 缺值的列與重複日期，依日期遞增排序。

### 6.4 台股：`get_stock_data_finmind(symbol, start_date, end_date, token="")`

- `GET https://api.finmindtrade.com/api/v4/data`，參數為 `dataset=TaiwanStockPrice`、`data_id=<股票代碼>`、`start_date = (所選起始日 - 400 天)`、`end_date = 所選結束日`（兩者格式皆為 `YYYY-MM-DD`），**只有在使用者輸入了 token 時**才加上 `token`。400 天的暖機期讓 MA60 與（Wilder 平滑的）RSI 在所選區間的第一天就已可靠。
- 不需要帳號；此行為已用真實 API 驗證過。
- 成功時的回應內容（已驗證）：`{"msg":"success","status":200,"data":[{"date":"2026-12-01","stock_id":"2330","Trading_Volume":40249937,"Trading_money":92405821913,"open":2270.0,"max":2335.0,"min":2270.0,"close":2280.0,"spread":0.0,"Trading_turnover":104751}, ...]}`。
- 狀態碼放在**回應內容**的 `status` 欄位。已驗證的行為：查無此代碼時回傳 `status 200` 與 `"data": []`；token 錯誤時回傳 `{"msg":"Token is illegal.","status":400}`。
- 錯誤處理依下列順序（訊息逐字照抄）：

| 條件 | `DataError` 訊息 |
|---|---|
| 回應內容不是 JSON | `FinMind API returned a response that could not be read.` |
| 回應內容不是物件 | `FinMind API returned an unexpected response.` |
| `status` 為 402 或 429，或 HTTP 狀態為 402 或 429 | `FinMind request limit reached. Wait a while, or enter a (free) FinMind API token in the sidebar to raise the limit.` |
| `status != 200` 且 `msg` 含有 `"token"`（不分大小寫） | `f"FinMind rejected the API token ({msg}). Check the token, or leave it empty."` |
| 其他 `status != 200` | `f"FinMind API error (status {status}): {msg or 'unknown error'}"` |
| `data` 為空 | `f"No data returned for '{symbol}' between {start_date} and {end_date}. Check the stock code (examples: 2330, 2317, 0050) and the dates."`（日期為**實際送出**的字串，包含暖機起始日） |
| 改名後缺少必要欄位 | `FinMind response is missing required columns (date/open/high/low/close/volume).` |
| 清理後沒有任何資料 | `f"No usable trading days found for '{symbol}'."` |

- 欄位對應：`max -> high`、`min -> low`、`Trading_Volume -> volume`（單位為**股**）。保留 `date, open, high, low, close, volume`。
- 清理：對數值欄位做 `pd.to_numeric(errors="coerce")`；**刪除 `close <= 0` 的列**（停牌或無成交的日子價格為 0，會破壞均線）；刪除重複日期。
- 價格為原始價格，**未**還原權息與分割。

參考實作（文字描述有歧義時以此為準）：

```python
def get_stock_data_finmind(symbol: str, start_date: date, end_date: date, token: str = "") -> pd.DataFrame:
    """從 FinMind 取得台股（上市/上櫃）日 K 數據，欄位統一成 date/open/high/low/close/volume。

    FinMind 的欄位為 open / max / min / close / Trading_Volume（成交股數），
    此處改名以對應美股資料的欄位。價格為未還原權息的原始價格。
    """
    params = {
        "dataset": "TaiwanStockPrice",
        "data_id": symbol,
        "start_date": (start_date - timedelta(days=WARMUP_DAYS)).strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
    }
    if token:
        params["token"] = token
    resp = _get_with_retry(FINMIND_ENDPOINT, params, "FinMind")

    try:
        payload = resp.json()
    except ValueError:
        raise DataError("FinMind API returned a response that could not be read.")
    if not isinstance(payload, dict):
        raise DataError("FinMind API returned an unexpected response.")

    # FinMind 把狀態碼放在回應內容的 status 欄位
    status = payload.get("status", resp.status_code)
    message = str(payload.get("msg", ""))
    if status in (402, 429) or resp.status_code in (402, 429):
        raise DataError(
            "FinMind request limit reached. Wait a while, or enter a (free) FinMind API token "
            "in the sidebar to raise the limit."
        )
    if status != 200:
        if "token" in message.lower():
            raise DataError(f"FinMind rejected the API token ({message}). Check the token, or leave it empty.")
        raise DataError(f"FinMind API error (status {status}): {message or 'unknown error'}")

    rows = payload.get("data") or []
    if not rows:
        raise DataError(
            f"No data returned for '{symbol}' between {params['start_date']} and {params['end_date']}. "
            "Check the stock code (examples: 2330, 2317, 0050) and the dates."
        )

    df = pd.DataFrame(rows)
    mapping = {"max": "high", "min": "low", "Trading_Volume": "volume"}
    df = df.rename(columns=mapping)
    needed = ["date", "open", "high", "low", "close", "volume"]
    if any(c not in df.columns for c in needed):
        raise DataError("FinMind response is missing required columns (date/open/high/low/close/volume).")

    df = df[needed].copy()
    df["date"] = pd.to_datetime(df["date"])
    for col in needed[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # 停牌或無成交的日子價格為 0，會破壞均線與 RSI，予以排除
    df = df[df["close"] > 0].drop_duplicates("date")
    if df.empty:
        raise DataError(f"No usable trading days found for '{symbol}'.")
    return df.sort_values("date").reset_index(drop=True)
```

## 7. 技術指標

### 7.1 移動平均線

對 `n` 屬於 (5, 10, 20, 60)：先依日期排序，欄位 `MA{n}` = `close.rolling(window=n).mean()`（不設 `min_periods`，所以前 `n-1` 列為 NaN）。

### 7.2 RSI（Wilder），欄位名稱 `RSI`

週期必須介於 5 到 30（否則丟出 `ValueError`），預設 14。

- `delta = close.diff()`；`gain = max(delta, 0)`；`loss = max(-delta, 0)`。
- 週期為 `p` 的 Wilder 平均：位置 `p` 的值是**前 `p` 個變動值（位置 1 到 `p`）的簡單平均**；之後 `avg[i] = (avg[i-1] * (p - 1) + x[i]) / p`。位置 `p` 之前為 NaN。（若改用「以第一個值為起點」的指數平均，是錯誤做法：在下方測試向量上會得到 50.66，而不是 70.46。）
- `RS = avg_gain / avg_loss`；`RSI = 100 - 100 / (1 + RS)`。平均跌幅為 0 時 `RS = inf`，RSI 為 100。平均漲幅**與**平均跌幅皆為 0（價格完全沒動）時，RSI 為 50。
- 參考實作：

```python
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
```

- `rsi_zone(value)`：NaN／None -> `"na"`；`>= 70` -> `"overbought"`；`<= 30` -> `"oversold"`；其餘 -> `"neutral"`。

**測試向量。** 20 筆收盤價（日期可任意取連續營業日）：

`44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00, 46.03, 46.41, 46.22, 45.64`

週期 14 時：前 14 個 RSI 值為 NaN，`RSI[14] = 70.46`，`RSI[15] = 66.25`。價格完全不變的序列得到 50，持續上漲的序列得到 100。

### 7.3 日期篩選

`filter_by_date_range(df, start_date, end_date)` 保留 `start <= date <= end`（含頭尾）的列，並重設索引。

## 8. 圖表：`make_chart(df, symbol, rsi_period, market)`

`make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.55, 0.2, 0.25])`。

| 列 | 內容 |
|---|---|
| 1 | `go.Candlestick`（名稱 `Candlestick`，`increasing_line_color = market["up_color"]`，`decreasing_line_color = market["down_color"]`），加上四條 `go.Scatter` 折線 `MA5`、`MA10`、`MA20`、`MA60`，顏色取自 `MA_COLORS`，線寬 1.5 |
| 2 | `go.Bar` 成交量，名稱 `Volume`，`showlegend=False`，`close >= open` 時用上漲色，否則用下跌色 |
| 3 | RSI 折線 `go.Scatter`，名稱 `RSI({period})`，顏色 `RSI_COLOR`，線寬 1.8，`hovertemplate="%{y:.2f}"`；折線下方兩個 `add_hrect` 色塊（**必須在 RSI 折線加入之後才加**：Plotly 會默默丟掉加在「尚無資料的子圖」上的圖形，先加的話色塊會消失）：70 到 100 填 `rgba(239,83,80,0.15)`（超買，紅色），0 到 30 填 `rgba(38,166,154,0.15)`（超賣，綠色），`line_width=0`、`layer="below"`；兩條 `add_hline` 虛線位於 70 與 30，`color="red"`、`width=1`、`dash="dash"` |

版面：標題 `f"{symbol}: {first_date:%Y-%m-%d} to {last_date:%Y-%m-%d}"`，`height=800`，`xaxis_rangeslider_visible=False`，`hovermode="x unified"`，圖例水平排列在圖表上方（`orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0`）。
座標軸標題：第 1 列 y 軸 `f"Price ({market['currency']})"`；第 2 列 y 軸 `Volume (shares)`；第 3 列 y 軸 `RSI`，並設定 `range=[0, 100]`；x 軸標題 `Date` 放在第 3 列。

## 9. AI 分析

### 9.1 函式

`generate_ai_insights(symbol, stock_data, openai_api_key, language="en", rsi_period=14, market=None)`（`market=None` 代表使用美股設定）。`language` 為 `"zh"`（繁體中文）或 `"en"`。

1. `start_price`、`end_price` 為 `stock_data` 第一筆與最後一筆 `close`；`latest_rsi` 為最後一筆 `RSI`。
2. 建立 `data_json`：複製資料表，將 `date` 格式化為 `YYYY-MM-DD`，所有數字四捨五入到小數兩位，NaN 轉成 `None`，再 `json.dumps(字典組成的串列, ensure_ascii=False)`。每筆紀錄包含所有欄位：date、open、high、low、close、volume、MA5、MA10、MA20、MA60、RSI。
3. 用 `str.format` 填入使用者提示語，欄位如下：`symbol`、`first_date`、`last_date`、`price_change`（`(end - start) / start * 100`）、`start_price`、`end_price`、`market_name`、`currency`、`currency_symbol`、`rsi_period`、`rsi_value`（NaN 時為 `"N/A"`，否則取小數兩位）、`rsi_state`（依語言與 `rsi_zone` 查下表）、`data_json`。
4. 呼叫 `OpenAI(api_key=openai_api_key).chat.completions.create(model=OPENAI_MODEL, messages=[{"role":"system","content":SYSTEM_PROMPTS[language]},{"role":"user","content":prompt}])`，回傳 `choices[0].message.content`。

`RSI_STATE_LABELS`（逐字照抄）：

```python
RSI_STATE_LABELS = {"zh": {"overbought": "超買區間", "oversold": "超賣區間", "neutral": "中性區間", "na": "無法計算"}, "en": {"overbought": "overbought zone", "oversold": "oversold zone", "neutral": "neutral zone", "na": "not available"}}
```

### 9.2 錯誤訊息：`explain_openai_error(exc)`

以 `type(exc).__name__` 查表：

| 例外類別名稱 | 訊息 |
|---|---|
| `AuthenticationError` | `The OpenAI API key was rejected. Check that it is correct.` |
| `PermissionDeniedError` | `This OpenAI key is not allowed to use that model or region.` |
| `RateLimitError` | `OpenAI rate limit or quota exceeded. Check billing, or retry shortly.` |
| `APIConnectionError` | `Could not reach OpenAI. Check your network connection.` |
| `APITimeoutError` | `The OpenAI request timed out. Try again, or choose a shorter date range.` |
| `NotFoundError` | `f"The model '{OPENAI_MODEL}' was not found for this API key."` |
| `BadRequestError` | `OpenAI rejected the request (the date range may be too large).` |
| 其他 | `f"Unexpected error ({class_name})."` |

### 9.3 提示語（逐字照抄；它們是格式化樣板，`{name}` 為佔位符）

共有**四份**提示語：每種語言各有一份系統提示語與一份使用者提示語。兩種語言的結構完全相同；中文版為繁體中文。

**系統提示語，`zh`：**

```text
你是一位專業的技術分析師，專精於股票技術分析和歷史數據解讀。你的職責包括：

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

免責聲明：所提供的分析內容純粹基於歷史數據的技術解讀，僅供教育和研究參考，不構成任何投資建議或未來走勢預測。歷史表現不代表未來結果。
```

**系統提示語，`en`：**

```text
You are a professional technical analyst specializing in stock technical analysis and historical data interpretation. Your responsibilities include:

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

Disclaimer: The analysis provided is based purely on technical interpretation of historical data, is for educational and research reference only, and does not constitute any investment advice or prediction of future trends. Past performance does not guarantee future results.
```

**使用者提示語，`zh`：**

```text
請基於以下股票歷史數據進行深度技術分析：

### 基本資訊
- 股票代號：{symbol}
- 市場與幣別：{market_name}，價格單位 {currency}
- 分析期間：{first_date} 至 {last_date}
- 期間價格變化：{price_change:.2f}% (從 {currency_symbol}{start_price:.2f} 變化到 {currency_symbol}{end_price:.2f})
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

分析目標：{symbol}
```

**使用者提示語，`en`：**

```text
Please perform an in-depth technical analysis based on the following historical stock data:

### Basic Information
- Stock symbol: {symbol}
- Market and currency: {market_name}, prices in {currency}
- Analysis period: {first_date} to {last_date}
- Price change over the period: {price_change:.2f}% (from {currency_symbol}{start_price:.2f} to {currency_symbol}{end_price:.2f})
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

Analysis target: {symbol}
```

## 10. 輸入驗證：`validate_inputs(market, symbol, data_key, openai_key, start_date, end_date)`

回傳第一個符合條件的訊息，都不符合則回傳 `None`：

| 順序 | 條件 | 訊息 |
|---|---|---|
| 1 | 股票代碼為空 | `f"Please enter a stock symbol (examples: {market['examples']})."` |
| 2 | `re.fullmatch(market["symbol_pattern"], symbol)` 不成立 | `market["symbol_error"]` |
| 3 | `start_date > end_date` | `The start date cannot be later than the end date.` |
| 4 | 美股且 `data_key` 為空 | `Please enter your FMP API Key.` |
| 5 | `openai_key` 為空 | `Please enter your OpenAI API Key.` |

FinMind token 為選填，因此永遠不會被要求。台股的 `.TW`／`.TWO` 後綴會在第 2 條規則被擋下（樣式中沒有句點）。

## 11. 安全與隱私要求

- 金鑰與 token 的輸入框使用 `type="password"`；不寫入磁碟，也不寫入日誌。
- 任何錯誤訊息都不可包含網址、查詢字串、金鑰或 token（見 6.1）。捕捉網路例外後，改用固定訊息。
- 價格資料會作為提示語的一部分傳送給 OpenAI；README 必須說明這一點。

## 12. 驗收測試

對完成的應用程式執行下列測試（模擬測試使用 `streamlit.testing.v1.AppTest`，並對 `requests.get` 與 `openai.OpenAI` 打補丁）。

1. **編譯：** 在 Python 3.9 上 `python -m py_compile app_v4.py` 成功。
2. **RSI 向量：** 第 7.2 節的數值在小數兩位內吻合；價格不變 -> 50；持續上漲 -> 100；資料少於 `period + 1` 列 -> 全為 NaN。
3. **美股流程（模擬 FMP 陣列、模擬 OpenAI）：** 沒有例外、顯示四個指標、第一個指標以 `$` 開頭、OpenAI 呼叫收到 `model="gpt-6.1-terra"`、一則 system 訊息與一則 user 訊息，且**沒有** `temperature` 或 `max_tokens`。
4. **台股流程（模擬 FinMind 回應）：** 預設代碼為 `2330`；請求包含 `dataset=TaiwanStockPrice`、`start_date` 比所選起始日早 400 天，且 token 欄位空白時**不帶** `token` 參數；指標以 `NT$` 開頭；顯示「價格未還原」的說明文字；模擬資料中價格全為 0 的列不會出現在提示語資料中。
5. **語言切換：** 選擇繁體中文時送出中文系統提示語（開頭為 `你是一位專業的技術分析師`）；選擇英文時送出英文版（開頭為 `You are a professional technical analyst`）。兩份使用者提示語都包含所選週期的 `RSI(<period>)`。
6. **驗證：** 台股代碼 `2330.TW` -> 顯示台股代碼錯誤；美股未填 FMP 金鑰 -> `Please enter your FMP API Key.`；台股 token 空白 -> 接受。
7. **FinMind 錯誤：** 回應 `{"msg":"Token is illegal.","status":400}` -> token 訊息；`status 402` -> 用量上限訊息；`{"status":200,"data":[]}` -> 查無資料訊息。三者都不可包含 token 文字。
8. **網路錯誤：** `requests.get` 丟出內容含金鑰的 `ConnectionError` -> 顯示固定的「Could not reach the ... API」訊息，且不含金鑰。
9. **RSI 色塊：** `make_chart(...).layout.shapes` 恰好包含兩個矩形（70-100 紅、0-30 綠）與兩條虛線（70 與 30）。
10. **無警告：** 應用程式日誌不可出現「The keyword arguments have been deprecated」，也不可出現 `use_container_width` 的棄用通知。
11. **真實連線冒煙測試（選用，不需金鑰）：** `get_stock_data_finmind("2330", 今天 - 90 天, 今天)` 回傳含六個標準欄位的資料；代碼 `99999` 丟出查無資料錯誤；token `badtoken123` 丟出 token 錯誤。

## 13. 已知限制（請寫進 README，不要默默「修正」）

- 台股價格未還原權息，因此除息日可能出現看似缺口的價差。
- FMP 免費方案可能限制標的或歷史長度；FinMind 在沒有 token 時有請求次數限制。
- `gpt-6.1-terra` 尚未驗證；即使模型無法使用，價格圖表與統計仍可正常顯示。
- 兩個市場的成交量單位都是「股」（台灣券商常以 1,000 股為一張報價）。
- 報告只描述歷史，僅供教育用途，不構成投資建議。
