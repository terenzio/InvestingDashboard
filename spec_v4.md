# Specification: AI Stock Trend Analysis System v4 (`app_v4.py`)

> **Purpose of this document.** It is written so that an engineer or an AI agent can rebuild the application **from this file alone** and get a program that behaves the same as `app_v4.py`. Everything that must be copied exactly (constants, prompts, message strings, formulas) is given verbatim. Everything else is described as required behaviour.
>
> Companion file: `spec_v4.zh-TW.md` is the same specification written in Traditional Chinese. If the two ever disagree, the code blocks win, and then this English file.

## 1. What to build

A single-file **Streamlit** web app that:

1. lets the user pick a **market**: United States (data from Financial Modeling Prep, "FMP") or Taiwan (data from FinMind);
2. downloads the daily price history (open, high, low, close, volume) of one stock;
3. calculates four moving averages (MA5, MA10, MA20, MA60) and the RSI;
4. draws one interactive three-panel Plotly chart (candlesticks + moving averages, volume, RSI);
5. shows headline statistics and the latest RSI;
6. asks an OpenAI model for a purely historical, educational technical-analysis report, in **Traditional Chinese or English** as chosen by the user;
7. shows the 10 most recent trading days in a table.

Hard rules:

- **The user interface is always English.** Only the AI-written report can be Traditional Chinese.
- The AI must **never** give investment advice, predictions or buy/sell signals. The prompts in section 9 enforce this and must be used verbatim.
- API keys are never stored, logged, or shown in error messages.

## 2. Deliverables and layout

| File | Content |
|---|---|
| `app_v4.py` | The whole application (one file, a `main()` function, `if __name__ == "__main__": main()`). |
| `requirements.txt` | Exactly the block below. |

```text
streamlit>=1.50.0
requests
pandas
numpy
plotly
openai>=1.0.0
```

Run command: `streamlit run app_v4.py`. Python 3.9 or newer must work, so **do not** use `X | Y` union type hints or `match` statements.

Imports used: `json`, `re`, `time`, `datetime.date`, `datetime.timedelta`, `pandas as pd`, `plotly.graph_objects as go`, `requests`, `streamlit as st`, `openai.OpenAI`, `plotly.subplots.make_subplots`.

## 3. Version-sensitive implementation rules

These were learned the hard way; ignoring them produces warnings or errors.

1. `st.title()` does not accept `divider`. Use `st.header("...", divider="rainbow")` for the page title.
2. Streamlit 1.50: `use_container_width` is deprecated. Use `width="stretch"` on `st.button` and `st.dataframe`.
3. **Do not pass `width` (or any extra keyword) to `st.plotly_chart`.** In Streamlit 1.50 it is swallowed as a Plotly keyword and prints "The keyword arguments have been deprecated". The chart already fills the width by default: call `st.plotly_chart(fig)`.
4. Use the OpenAI v1 client: `OpenAI(api_key=...)` and `client.chat.completions.create(...)`. Never use the legacy `ChatCompletion.create`. Do **not** pass `temperature` or `max_tokens` (reasoning-style models reject them).
5. The sidebar symbol input must use a **market-specific `key`** (`symbol_us`, `symbol_tw`) so the default value changes when the market changes.

## 4. Constants and market configuration (copy exactly)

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

Notes:

- `WARMUP_DAYS = 400` is only used for Taiwan (see section 6.4).
- `UP_COLOR` style constants do not exist any more; candle colours come from the market dictionary: **US = green up / red down, Taiwan = red up / green down**.
- `OPENAI_MODEL = "gpt-6.1-terra"` was chosen by the project owner and has not been verified against a real account. If calls fail with "model not found", changing this one constant is the intended fix.

## 5. User interface

### 5.1 Page

```python
st.set_page_config(page_title="AI Stock Trend Analysis System", page_icon="📈", layout="wide")
st.header("AI Stock Trend Analysis System", divider="rainbow")
```

### 5.2 Sidebar (inside `with st.sidebar:`, in this order)

| # | Widget | Label | Default / options | Help text |
|---|---|---|---|---|
| 0 | `st.header(..., divider="rainbow")` | `Analysis Settings` | | |
| 1 | `st.radio` | `Market` | options = keys of `MARKETS`, `index=0` (United States) | `United States uses Financial Modeling Prep (FMP). Taiwan uses FinMind.` |
| 2 | `st.text_input` | `Stock symbol` | `market["default_symbol"]`, `key=f"symbol_{market['code']}"`; result is `.strip().upper()` | `market["symbol_help"]` |
| 3a | `st.text_input(type="password")`, **US only** | `FMP API Key` | empty | `Get a key: https://site.financialmodelingprep.com/developer/docs` |
| 3b | `st.text_input(type="password")`, **Taiwan only** | `FinMind API Token (optional)` | empty | `Optional. Works without a token at a lower request limit. Register for a free token: https://finmindtrade.com` |
| 4 | `st.text_input(type="password")` | `OpenAI API Key` | empty | `Get a key: https://platform.openai.com/api-keys` |
| 5 | `st.date_input` | `Start date` | `date.today() - timedelta(days=90)` | `First day to analyze` |
| 6 | `st.date_input` | `End date` | `date.today()` | `Last day to analyze` |
| 7 | `st.slider` | `RSI period (days)` | min 5, max 30, value 14 (use the constants) | `Look-back window for the RSI. 14 is the standard setting.` |
| 8 | `st.radio` | `AI analysis language` | options = keys of `LANGUAGE_OPTIONS`, `index=0` (Traditional Chinese) | `Language of the AI-written report. The rest of the interface stays in English.` |
| 9 | `st.button` | `Analyze` | `type="primary"`, `width="stretch"` | |
| 10 | `st.divider()` then `st.markdown(DISCLAIMER)` | | | |

`DISCLAIMER` (copy exactly):

```markdown
### 📢 Disclaimer
This system is for academic research and educational purposes only. The data and analysis results provided by the AI are for reference only and **do not constitute investment advice or financial advice**.
Users should make their own investment decisions and bear the related risks. The author of this system is not responsible for any investment actions and accepts no liability for any losses.
```

### 5.3 Before the button is pressed

Show, and then `return`:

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

### 5.4 After the button is pressed: processing order

1. `validate_inputs(...)`; on a message, `st.error(message)` and stop.
2. `with st.spinner("Fetching price data..."):` call `get_stock_data(...)`.
3. `st.info(f"Fetched {len(raw)} daily records for {symbol} ({market['name']}). Calculating indicators...")`.
4. If Taiwan: `st.caption("Taiwan prices come from FinMind in TWD and are not adjusted for dividends or splits, so ex-dividend days can appear as small price gaps.")`.
5. **Indicators on the full downloaded history, then filter**: `enriched = calculate_rsi(get_moving_averages(raw), rsi_period)`; `df = filter_by_date_range(enriched, start_date, end_date)`. (Filtering first would leave MA60 and RSI empty at the start of the range.)
6. Any `DataError` in steps 2-5: `st.error(str(exc))` and stop.
7. If `len(df) < 2`: `st.error("Fewer than 2 trading days in the selected range. Please widen the date range.")` and stop.
8. If `len(df) > 500`: `st.warning(f"{len(df)} trading days selected. Rendering and AI analysis may be slow.")` (continue).
9. Render the four result sections below, top to bottom.

### 5.5 Result sections

**a) `st.subheader("Stock Candlestick Chart and Technical Indicators")`** then `st.plotly_chart(make_chart(df, symbol, rsi_period, market))`. See section 8.

**b) `st.subheader("Basic Statistics")`** with `st.columns(4)`:

| Column | `st.metric` |
|---|---|
| 1 | label `Start price`, value `f"{cs}{first_close:,.2f}"` (first close of `df`) |
| 2 | label `End price`, value `f"{cs}{last_close:,.2f}"` (last close of `df`) |
| 3 | label `Price change`, value `f"{diff:+,.2f} {cur}"`, delta `f"{diff / first_close * 100:+.2f}%"`, `delta_color="inverse"` for Taiwan and `"normal"` for US |
| 4 | label `RSI({period})`, value `"N/A"` if NaN else `f"{rsi:.2f}"`, `help="Above 70 is the overbought zone, below 30 is the oversold zone."` |

`cs` = market `currency_symbol`, `cur` = market `currency`, `diff = last_close - first_close`. Below the columns call `show_rsi_status(latest_rsi, rsi_period)`:

| RSI zone (`rsi_zone`) | Streamlit call | Text |
|---|---|---|
| `na` | `st.info` | `f"RSI({p}) needs at least {p + 1} trading days of history and could not be calculated for the latest day."` |
| `overbought` (value >= 70) | `st.warning` | `f"RSI({p}) is {v:.2f}: in the overbought zone (70 or above)."` |
| `oversold` (value <= 30) | `st.warning` | `f"RSI({p}) is {v:.2f}: in the oversold zone (30 or below)."` |
| `neutral` | `st.info` | `f"RSI({p}) is {v:.2f}: in the neutral zone (between 30 and 70)."` |

**c) `st.subheader("AI Technical Analysis")`**: inside `with st.spinner("AI is analyzing..."):` call `generate_ai_insights(symbol, df, openai_key, language, rsi_period, market)`; then `st.markdown(report)` and `st.success("Analysis complete.")`. Wrap in `try/except Exception as exc` and on failure show `st.error(f"AI analysis failed. {explain_openai_error(exc)}")`. A failure here must **not** hide the sections above or below it.

**d) `st.subheader("Historical Data Table")`**: take `df.tail(10)`, sort by `date` descending, format `date` as `YYYY-MM-DD`, rename `RSI` to `RSI({period})`, round to 2 decimals, and show with `st.dataframe(..., width="stretch", hide_index=True)`. Columns, in order: date, open, high, low, close, volume, MA5, MA10, MA20, MA60, RSI(n).

## 6. Data layer

Every price function returns a `pandas.DataFrame` with exactly the columns `date` (datetime64), `open`, `high`, `low`, `close`, `volume`, sorted by date ascending with a fresh integer index. Expected failures raise `DataError(Exception)` whose message is shown to the user as is.

### 6.1 Shared HTTP helper

`_get_with_retry(url, params, service)` calls `requests.get(url, params=params, timeout=15)`. On `requests.exceptions.RequestException` it waits `time.sleep(1)` and tries again; after `HTTP_RETRIES` (2) attempts it raises:

`DataError(f"Could not reach the {service} API (network error or timeout). Check your connection and try again.")`

The message **must not** contain the URL, the parameters or the key (a raw `requests` exception would leak the key).

### 6.2 `get_stock_data(market, symbol, api_key, start_date, end_date)`

Dispatcher: `market["code"] == "tw"` -> `get_stock_data_finmind(symbol, start_date, end_date, api_key)`; otherwise `get_stock_data_fmp(symbol, api_key)`.

### 6.3 US: `get_stock_data_fmp(symbol, api_key)`

- `GET https://financialmodelingprep.com/stable/historical-price-eod/full` with params `symbol`, `apikey`. No date params: it returns the full history, which is what the indicators need.
- Success response: a JSON **list** of objects, e.g. `{"symbol":"AAPL","date":"2025-02-04","open":227.2,"high":233.13,"low":226.65,"close":232.8,"volume":44489128,"change":5.6,"changePercent":2.46479,"vwap":230.86}`.
- Error handling, in this order (messages exact):

| Condition | `DataError` message |
|---|---|
| HTTP 401 or 403 | `FMP rejected the API key. Check that the key is correct and active.` |
| HTTP 429 | `FMP rate limit reached. Wait a moment, then try again.` |
| any other non-200 | `f"FMP API returned HTTP {code}."` |
| body is not JSON | `FMP API returned a response that could not be read.` |
| body is a JSON object (dict) | `f"FMP API error: {detail}"` where detail = `payload["Error Message"]` or `payload["message"]` or `unknown error` |
| empty list | `f"No data returned for '{symbol}'. Check the ticker (examples: AAPL, MSFT, GOOGL)."` |
| a required column is missing | `FMP response is missing required columns (date/open/high/low/close/volume).` |

- Then keep only the six columns, convert `date` with `pd.to_datetime`, drop rows with a missing `close`, drop duplicate dates, sort ascending.

### 6.4 Taiwan: `get_stock_data_finmind(symbol, start_date, end_date, token="")`

- `GET https://api.finmindtrade.com/api/v4/data` with params `dataset=TaiwanStockPrice`, `data_id=<code>`, `start_date = (selected start - 400 days)`, `end_date = selected end` (both `YYYY-MM-DD`), plus `token` **only if the user typed one**. The 400-day warm-up lets MA60 and the (Wilder-smoothed) RSI be reliable on the first day of the selected range.
- No account is needed; this was verified against the live API.
- Success body (verified): `{"msg":"success","status":200,"data":[{"date":"2026-12-01","stock_id":"2330","Trading_Volume":40249937,"Trading_money":92405821913,"open":2270.0,"max":2335.0,"min":2270.0,"close":2280.0,"spread":0.0,"Trading_turnover":104751}, ...]}`.
- The status code lives in the **body** field `status`. Verified behaviours: an unknown code returns `status 200` with `"data": []`; a bad token returns `{"msg":"Token is illegal.","status":400}`.
- Error handling, in this order (messages exact):

| Condition | `DataError` message |
|---|---|
| body is not JSON | `FinMind API returned a response that could not be read.` |
| body is not an object | `FinMind API returned an unexpected response.` |
| `status` in (402, 429) or HTTP status in (402, 429) | `FinMind request limit reached. Wait a while, or enter a (free) FinMind API token in the sidebar to raise the limit.` |
| `status != 200` and `"token"` appears (case-insensitive) in `msg` | `f"FinMind rejected the API token ({msg}). Check the token, or leave it empty."` |
| any other `status != 200` | `f"FinMind API error (status {status}): {msg or 'unknown error'}"` |
| `data` empty | `f"No data returned for '{symbol}' between {start_date} and {end_date}. Check the stock code (examples: 2330, 2317, 0050) and the dates."` (dates are the *requested* strings, including the warm-up start) |
| required column missing after renaming | `FinMind response is missing required columns (date/open/high/low/close/volume).` |
| nothing left after cleaning | `f"No usable trading days found for '{symbol}'."` |

- Column mapping: `max -> high`, `min -> low`, `Trading_Volume -> volume` (number of **shares**). Keep `date, open, high, low, close, volume`.
- Cleaning: `pd.to_numeric(errors="coerce")` on the numeric columns; **drop rows where `close <= 0`** (suspended or untraded days are reported with zero prices and would destroy the averages); drop duplicate dates.
- Prices are raw, **not** adjusted for dividends or splits.

Reference implementation (authoritative where the prose is ambiguous):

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

## 7. Indicators

### 7.1 Moving averages

For `n` in (5, 10, 20, 60): column `MA{n}` = `close.rolling(window=n).mean()` (no `min_periods`, so the first `n-1` rows are NaN) after sorting by date.

### 7.2 RSI (Wilder), column `RSI`

Required period range 5 to 30 (otherwise `ValueError`), default 14.

- `delta = close.diff()`; `gain = max(delta, 0)`; `loss = max(-delta, 0)`.
- Wilder average of a series with period `p`: the value at position `p` is the **simple mean of the first `p` changes** (positions 1 to `p`); after that `avg[i] = (avg[i-1] * (p - 1) + x[i]) / p`. Positions before `p` are NaN. (Seeding an exponential average with the first value instead is a bug; it gives 50.66 instead of 70.46 on the test vector below.)
- `RS = avg_gain / avg_loss`; `RSI = 100 - 100 / (1 + RS)`. Zero average loss gives `RS = inf` and therefore RSI 100. Zero average gain **and** zero average loss (flat price) gives RSI 50.
- Reference implementation:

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

- `rsi_zone(value)`: NaN/None -> `"na"`; `>= 70` -> `"overbought"`; `<= 30` -> `"oversold"`; else `"neutral"`.

**Test vector.** Closes (20 values), dates arbitrary business days:

`44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00, 46.03, 46.41, 46.22, 45.64`

With `period=14`: the first 14 RSI values are NaN, `RSI[14] = 70.46`, `RSI[15] = 66.25`. A constant price series gives 50 and a strictly rising series gives 100.

### 7.3 Date filter

`filter_by_date_range(df, start_date, end_date)` keeps rows with `start <= date <= end` (inclusive) and resets the index.

## 8. Chart: `make_chart(df, symbol, rsi_period, market)`

`make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.55, 0.2, 0.25])`.

| Row | Content |
|---|---|
| 1 | `go.Candlestick` (name `Candlestick`, `increasing_line_color = market["up_color"]`, `decreasing_line_color = market["down_color"]`) and four `go.Scatter` lines `MA5`, `MA10`, `MA20`, `MA60` using `MA_COLORS`, width 1.5 |
| 2 | `go.Bar` volume, name `Volume`, `showlegend=False`, bar colour = up colour if `close >= open` else down colour |
| 3 | RSI line `go.Scatter`, name `RSI({period})`, colour `RSI_COLOR`, width 1.8, `hovertemplate="%{y:.2f}"`; two `add_hrect` bands below the line (**add them after the RSI trace**: Plotly silently drops shapes added to a subplot that has no data yet, so adding them first makes the zones disappear): 70 to 100 filled `rgba(239,83,80,0.15)` (overbought, red) and 0 to 30 filled `rgba(38,166,154,0.15)` (oversold, green), `line_width=0`, `layer="below"`; two `add_hline` dashed lines at 70 and 30, `color="red"`, `width=1`, `dash="dash"` |

Layout: title `f"{symbol}: {first_date:%Y-%m-%d} to {last_date:%Y-%m-%d}"`, `height=800`, `xaxis_rangeslider_visible=False`, `hovermode="x unified"`, horizontal legend above the chart (`orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0`).
Axis titles: row 1 y = `f"Price ({market['currency']})"`; row 2 y = `Volume (shares)`; row 3 y = `RSI` with `range=[0, 100]`; x axis title `Date` on row 3.

## 9. AI analysis

### 9.1 Function

`generate_ai_insights(symbol, stock_data, openai_api_key, language="en", rsi_period=14, market=None)` (`market=None` means the US config). `language` is `"zh"` (Traditional Chinese) or `"en"`.

1. `start_price`, `end_price` = first and last `close` of `stock_data`; `latest_rsi` = last `RSI`.
2. Build `data_json`: copy the frame, format `date` as `YYYY-MM-DD`, round all numbers to 2 decimals, convert NaN to `None`, then `json.dumps(records_as_list_of_dicts, ensure_ascii=False)`. The records contain every column: date, open, high, low, close, volume, MA5, MA10, MA20, MA60, RSI.
3. Fill the user prompt with `str.format` using these fields: `symbol`, `first_date`, `last_date`, `price_change` (`(end - start) / start * 100`), `start_price`, `end_price`, `market_name`, `currency`, `currency_symbol`, `rsi_period`, `rsi_value` (`"N/A"` if NaN else two decimals), `rsi_state` (from the table below, by language and `rsi_zone`), `data_json`.
4. Call `OpenAI(api_key=openai_api_key).chat.completions.create(model=OPENAI_MODEL, messages=[{"role":"system","content":SYSTEM_PROMPTS[language]},{"role":"user","content":prompt}])` and return `choices[0].message.content`.

`RSI_STATE_LABELS` (copy exactly):

```python
RSI_STATE_LABELS = {"zh": {"overbought": "超買區間", "oversold": "超賣區間", "neutral": "中性區間", "na": "無法計算"}, "en": {"overbought": "overbought zone", "oversold": "oversold zone", "neutral": "neutral zone", "na": "not available"}}
```

### 9.2 Error messages: `explain_openai_error(exc)`

Look up `type(exc).__name__`:

| Exception class name | Message |
|---|---|
| `AuthenticationError` | `The OpenAI API key was rejected. Check that it is correct.` |
| `PermissionDeniedError` | `This OpenAI key is not allowed to use that model or region.` |
| `RateLimitError` | `OpenAI rate limit or quota exceeded. Check billing, or retry shortly.` |
| `APIConnectionError` | `Could not reach OpenAI. Check your network connection.` |
| `APITimeoutError` | `The OpenAI request timed out. Try again, or choose a shorter date range.` |
| `NotFoundError` | `f"The model '{OPENAI_MODEL}' was not found for this API key."` |
| `BadRequestError` | `OpenAI rejected the request (the date range may be too large).` |
| anything else | `f"Unexpected error ({class_name})."` |

### 9.3 Prompts (copy verbatim; they are format templates, so `{name}` are placeholders)

There are **four** prompt texts: a system prompt and a user prompt for each language. The two languages have identical structure; the Chinese ones are in Traditional Chinese.

**System prompt, `zh`:**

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

**System prompt, `en`:**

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

**User prompt, `zh`:**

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

**User prompt, `en`:**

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

## 10. Input validation: `validate_inputs(market, symbol, data_key, openai_key, start_date, end_date)`

Return the first matching message, else `None`:

| Order | Condition | Message |
|---|---|---|
| 1 | symbol empty | `f"Please enter a stock symbol (examples: {market['examples']})."` |
| 2 | `re.fullmatch(market["symbol_pattern"], symbol)` fails | `market["symbol_error"]` |
| 3 | `start_date > end_date` | `The start date cannot be later than the end date.` |
| 4 | US and `data_key` empty | `Please enter your FMP API Key.` |
| 5 | `openai_key` empty | `Please enter your OpenAI API Key.` |

The FinMind token is optional, so it is never required. `.TW` / `.TWO` suffixes fail rule 2 for Taiwan (the pattern has no dot).

## 11. Security and privacy requirements

- Key and token inputs use `type="password"`; nothing is written to disk or logged.
- No error message may contain a URL, query string, key or token (see 6.1). Catch network exceptions and replace them with the fixed messages.
- Price data is sent to OpenAI as part of the prompt; the README must say so.

## 12. Acceptance tests

Run these against the finished app (the mocks use `streamlit.testing.v1.AppTest` with `requests.get` and `openai.OpenAI` patched).

1. **Compile:** `python -m py_compile app_v4.py` succeeds on Python 3.9.
2. **RSI vector:** section 7.2 values match to two decimals; flat -> 50; rising -> 100; fewer than `period + 1` rows -> all NaN.
3. **US flow (mocked FMP list, mocked OpenAI):** no exceptions, four metrics shown, first metric starts with `$`, the OpenAI call receives `model="gpt-6.1-terra"`, a system message and a user message, and **no** `temperature`/`max_tokens`.
4. **Taiwan flow (mocked FinMind body):** default symbol is `2330`; the request has `dataset=TaiwanStockPrice`, `start_date` 400 days before the selected start, and **no** `token` key when the box is empty; metrics start with `NT$`; the caption about unadjusted prices is shown; a row with all-zero prices in the mock is absent from the prompt data.
5. **Language toggle:** choosing Traditional Chinese sends the Chinese system prompt (starts with `你是一位專業的技術分析師`); choosing English sends the English one (starts with `You are a professional technical analyst`). Both user prompts contain `RSI(<period>)` for the chosen period.
6. **Validation:** Taiwan symbol `2330.TW` -> the Taiwan symbol error; empty US FMP key -> `Please enter your FMP API Key.`; empty Taiwan token -> accepted.
7. **FinMind errors:** body `{"msg":"Token is illegal.","status":400}` -> token message; `status 402` -> limit message; `{"status":200,"data":[]}` -> no-data message. None may contain the token text.
8. **Network error:** `requests.get` raising a `ConnectionError` whose text contains the key -> the fixed "Could not reach the ... API" message without the key.
9. **RSI zones:** `make_chart(...).layout.shapes` contains exactly two rectangles (70-100 red, 0-30 green) and two dashed lines (70 and 30).
10. **No warnings:** the app log must not contain "The keyword arguments have been deprecated" or `use_container_width` deprecation notices.
11. **Live smoke test (optional, no key needed):** `get_stock_data_finmind("2330", today - 90 days, today)` returns rows with the six standard columns; the code `99999` raises the no-data error; token `badtoken123` raises the token error.

## 13. Known limitations (state them in the README, do not "fix" silently)

- Taiwan prices are unadjusted, so ex-dividend days can look like gaps.
- FMP free plans may restrict tickers or history length; FinMind limits requests without a token.
- `gpt-6.1-terra` is unverified; the price panel still works if the model is unavailable.
- Volume is in shares for both markets (Taiwan brokers often quote lots of 1,000 shares).
- The report describes history only. It is educational, not financial advice.
