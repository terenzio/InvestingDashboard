# AI Stock Trend Analysis System (version 4)

A small web app that downloads the price history of a US or Taiwan stock, draws professional-style charts, and asks an AI model to write a technical-analysis report about what the charts show.

You run it on your own computer and use it in your web browser. Nothing is installed system-wide, and nothing is uploaded anywhere except the requests the app sends to the services it needs: a price-data service (FMP for US stocks, FinMind for Taiwan stocks) and OpenAI for the AI report (see [What you need before you start](#what-you-need-before-you-start)).

> **This is an educational tool, not financial advice.** The AI is instructed to describe *history* only: no predictions and no "buy" or "sell" suggestions. Do not make investment decisions based on it.

![The app analysing Taiwan stock 2330 (TSMC): the settings sidebar on the left and, on the right, the page title, the data banner and the top of the candlestick chart with moving averages and the volume panel](screenshot.png)

*The app in the browser. **Left:** the sidebar settings (market, stock symbol, optional FinMind token, OpenAI key, dates, RSI period and AI report language). **Right:** the page title, a status banner and the top of the chart, which shows candlesticks, four moving averages and volume bars. Both key fields are masked. Scroll down in the real app for the RSI panel, the statistics, the AI report and the data table.*

**Just want to look?** Open the [live demo page](https://terenzio.github.io/InvestingDashboard/): an interactive chart built from real Taiwan stock data, no installation needed. (See [Demo web page](#demo-web-page-github-pages).)

The file to run is **`app_v4.py`**. This is the latest version. Older versions (`app_v1.py`, `app_v2.py`, `app_v3.py`) are kept for reference.

**Quick start** (details and explanations follow below):

```
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app_v4.py
```

Then, in the page that opens, choose a market, enter a stock code and your OpenAI key, and click **Analyze**. Taiwan stocks need no price-data key at all.

**Want to rebuild or modify the app?** `spec_v4.md` (English) and `spec_v4.zh-TW.md` (Traditional Chinese) describe it completely enough for a person or an AI agent to recreate it from scratch.

---

## Contents

1. [What the app does](#what-the-app-does)
2. [Key terms explained](#key-terms-explained)
3. [What you need before you start](#what-you-need-before-you-start)
4. [Step-by-step setup and run](#step-by-step-setup-and-run)
5. [Using the app](#using-the-app)
6. [Reading the results](#reading-the-results)
7. [Troubleshooting](#troubleshooting)
8. [Changing the AI model](#changing-the-ai-model)
9. [Privacy and safety](#privacy-and-safety)
10. [How the app works inside](#how-the-app-works-inside)
11. [Project files](#project-files)
12. [Version history: from v1 to v4](#version-history-from-v1-to-v4)
13. [Demo web page (GitHub Pages)](#demo-web-page-github-pages)

---

## What the app does

You type in a stock ticker (for example `AAPL` for Apple) and a date range. The app then:

1. **Downloads** the daily price history. US stocks come from a data provider called Financial Modeling Prep (FMP). Taiwan stocks (listed on TWSE or the TPEx over-the-counter market) come from a free-to-use Taiwanese provider called FinMind.
2. **Calculates** technical indicators from that history: four moving averages and the RSI.
3. **Draws** one interactive chart with three stacked panels: price candlesticks with the moving averages, trading volume, and the RSI.
4. **Shows** a few headline numbers: start price, end price, how much the price changed, and the latest RSI.
5. **Sends** the data to an OpenAI AI model, which writes a structured technical-analysis report. You can choose whether the report is written in **Traditional Chinese (繁體中文)** or **English**.
6. **Lists** the 10 most recent trading days in a table.

The app's menus and labels are always in English. Only the AI-written report changes language. Prices are shown in US dollars (`$`) or New Taiwan dollars (`NT$`) depending on the market you choose.

## Key terms explained

You don't need to know finance to run the app, but these terms appear on the screen.

| Term | Plain-English meaning |
|---|---|
| **Ticker / stock symbol** | A short code for a company's stock, e.g. `AAPL` (Apple), `MSFT` (Microsoft), `GOOGL` (Google). |
| **OHLC / candlestick** | Each trading day is drawn as one "candle" showing the day's **O**pen, **H**igh, **L**ow and **C**lose price. A candle shows whether the price closed at or above where it opened (up) or lower (down). The colours follow each market's habit: for **US** stocks up is green and down is red; for **Taiwan** stocks up is **red** and down is **green**. |
| **TWSE / TPEx** | The two Taiwanese stock markets: the Taiwan Stock Exchange (listed companies, "上市") and the Taipei Exchange (over-the-counter companies, "上櫃"). Taiwan stocks have a numeric code, such as `2330` (TSMC), `2317` (Hon Hai) or `0050` (an ETF). The app handles both markets from the code alone. |
| **FinMind** | A Taiwanese financial-data service with a public API. The app uses it for Taiwan stock prices. It works without an account, and a free token raises the request limit. |
| **Volume** | How many shares were traded that day. Shown as bars under the price chart. |
| **Moving average (MA5, MA10, MA20, MA60)** | The average closing price over the last 5, 10, 20 or 60 trading days. It smooths out day-to-day noise so the overall direction is easier to see. Shown as coloured lines over the candles. |
| **RSI (Relative Strength Index)** | A number from 0 to 100 that compares recent price gains with recent losses. By convention, **70 or above** is called *overbought* and **30 or below** is called *oversold*. These are only labels for where the indicator sits. They are **not** signals to buy or sell. The default window is 14 days. |
| **API** | A way for one program to request data from another. This app talks to up to two at a time: FMP (US prices) or FinMind (Taiwan prices), plus OpenAI (the AI report). |
| **API key** | A secret password-like string that identifies your account with a service. You paste yours into the app. Treat it like a password. |
| **Streamlit** | The Python tool that turns this script into a web page. When you run the app it starts a small web server on your own computer. |
| **Terminal** | The text window where you type commands. On Mac it is the *Terminal* app. On Windows use *PowerShell* or *Command Prompt*. |
| **Virtual environment** | A private folder where this project's Python packages are installed, so they don't interfere with anything else on your computer. |

## What you need before you start

### 1. Python 3.9 or newer

Check whether you have it. Open a terminal and run:

```
python3 --version
```

(On Windows, try `python --version` instead.) If you see something like `Python 3.9.6` or higher, you're set. If not, download Python from <https://www.python.org/downloads/> and install it.

### 2. A price-data key (depends on the market)

- **US stocks need an FMP API key.**
  1. Create an account at <https://site.financialmodelingprep.com/developer/docs>.
  2. Find your API key in your account dashboard and copy it.
  
  FMP offers a free plan with usage limits, and some tickers or history lengths may need a paid plan. Check their site for what your plan includes.
- **Taiwan stocks need no key.** FinMind works without one, but with a lower request limit. If you hit the limit, register at <https://finmindtrade.com>, copy your free token, and paste it into the optional token box.

### 3. An OpenAI API key (for the AI report)

1. Create an account at <https://platform.openai.com> and open <https://platform.openai.com/api-keys>.
2. Create a new key and copy it right away. It is only shown once.
3. The OpenAI API is **billed per use** and is separate from a ChatGPT subscription. Make sure your account has billing or credit set up. Each report costs a small amount, but it is not free.

You paste your keys into the app each time you open it. The app does not save them. For Taiwan stocks you only need the OpenAI key (the FinMind token is optional).

## Step-by-step setup and run

These steps use a terminal. You only need to do steps 1 to 4 once.

### Step 1. Open a terminal in the project folder

**Mac:** open the *Terminal* app, then type `cd ` (with a space), drag the project folder onto the window, and press Enter. Or type the path directly, for example:

```
cd /Users/terence/Documents/Github/InvestingDashboard
```

**Windows:** open the project folder in File Explorer, click the address bar, type `powershell`, and press Enter.

Check you're in the right place: running `ls` (Mac) or `dir` (Windows) should list `app_v4.py` and `requirements.txt`.

### Step 2. Create a virtual environment

```
python3 -m venv .venv
```

(Windows: `python -m venv .venv`.) This creates a hidden folder called `.venv` inside the project. It's the private space for this project's packages.

### Step 3. Activate the virtual environment

**Mac / Linux:**

```
source .venv/bin/activate
```

**Windows (PowerShell):**

```
.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**

```
.venv\Scripts\activate.bat
```

When it works, your terminal prompt starts with `(.venv)`. You need to repeat this step every time you open a new terminal window.

> Windows PowerShell may refuse to run the activation script. If so, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again.

### Step 4. Install the required packages

```
pip install -r requirements.txt
```

This downloads Streamlit, Plotly, pandas, OpenAI's Python library and the other packages listed in `requirements.txt`. It takes a minute or two.

### Step 5. Start the app

```
streamlit run app_v4.py
```

Streamlit prints a local address, normally `http://localhost:8501`, and opens it in your browser automatically. If it doesn't open, copy that address into your browser yourself. If this is the first run, Streamlit may ask for an email address. You can just press Enter to skip.

### Step 6. Stop the app

Click the terminal window and press `Ctrl + C`. Closing the browser tab alone does not stop it.

### Next time

You only need three things:

```
cd /Users/terence/Documents/Github/InvestingDashboard
source .venv/bin/activate        # Windows: see Step 3
streamlit run app_v4.py
```

## Using the app

Everything is controlled from the sidebar on the left.

| Control | What to put in it |
|---|---|
| **Market** | **United States (FMP)** (default) or **Taiwan (FinMind)**. Changing it switches the data source, the currency, the candle colours and the default stock symbol. |
| **Stock symbol** | **US:** a ticker such as `AAPL`, `MSFT` or `GOOGL` (default `AAPL`). **Taiwan:** the plain stock code such as `2330`, `2317` or `0050` (default `2330`). Do **not** add `.TW`. |
| **FMP API Key** | *US only.* Your Financial Modeling Prep key. The text is hidden as you type. |
| **FinMind API Token (optional)** | *Taiwan only.* Leave empty to use FinMind without a token, or paste your free token for a higher request limit. |
| **OpenAI API Key** | Your OpenAI key. The text is hidden as you type. |
| **Start date / End date** | The period to analyse. Default: the last 90 days. |
| **RSI period (days)** | The RSI look-back window, from 5 to 30. Default: 14, the standard setting. Smaller values react faster and look jumpier. Larger values are smoother. |
| **AI analysis language** | **Traditional Chinese (繁體中文)** (default) or **English**. This only changes the language of the AI report. |

Then click **Analyze**. After a few seconds to about half a minute (the AI step is the slowest), the results appear on the page. To try another stock, language or date range, change the settings and click **Analyze** again.

## Reading the results

From top to bottom, the page shows the following (the screenshot at the top of this page shows the sidebar and the first part of the chart):

1. **Chart.** Three panels sharing one date axis. You can zoom, pan and hover over any point to see exact values.
   - *Top:* candlesticks and four coloured moving-average lines (MA5, MA10, MA20, MA60).
   - *Middle:* trading volume bars.
   - *Bottom:* the **RSI** as a blue line. The dashed red lines mark 70 and 30. The pink-shaded band (70 to 100) is the "overbought" zone and the green-shaded band (0 to 30) is the "oversold" zone.
2. **Basic Statistics.** Start price, end price, price change (in dollars and percent) and the latest RSI. A short banner underneath says which RSI zone the latest value is in (neutral, overbought or oversold).
3. **AI Technical Analysis.** The AI's written report, covering trend, indicators, a dedicated RSI section, price action, risk and observations. It describes what the data *did*. It will not tell you what to do.
4. **Historical Data Table.** The 10 most recent trading days, newest first, with prices, volume, moving averages and RSI.

A few things to keep in mind:

- **Blank values at the start.** A moving average or RSI needs a number of earlier days before it can be calculated. The app downloads earlier history first (the full history for US stocks, an extra 400 days for Taiwan stocks) and calculates on that, so the start of your chosen range is normally filled in. A blank only appears when the stock itself doesn't have enough history (a very recent listing, for example).
- **Overbought and oversold are not predictions.** A stock can stay "overbought" for a long time, and "oversold" for just as long.
- **Weekends and holidays** have no trading data, so the chart skips them.
- **Taiwan prices are not dividend-adjusted.** FinMind supplies the raw traded prices, so a stock going ex-dividend can show up as a small price gap, and it slightly affects the moving averages around that date. Days with no trading (suspensions) are left out.
- **Volume is in shares** for both markets. (Taiwan brokers often quote *lots* of 1,000 shares, so divide by 1,000 to compare.)

## Troubleshooting

| What you see | What it means and what to do |
|---|---|
| `zsh: command not found: pip` | Your shell doesn't have `pip` on its path. Make sure the virtual environment is active (prompt starts with `(.venv)`), or use `python3 -m pip install -r requirements.txt`. |
| `zsh: command not found: streamlit` | The packages aren't installed or the environment isn't active. Repeat Steps 3 and 4, then try again. |
| `command not found: python3` or `python is not recognized` | Python isn't installed or isn't on your path. Install it from python.org (on Windows, tick "Add Python to PATH" in the installer). |
| `FMP rejected the API key` | The FMP key is wrong, expired, or not allowed for that data. Re-copy it from your FMP dashboard. |
| `FMP rate limit reached` | You've made too many requests for your plan. Wait a bit and try again. |
| `No data returned for '...'` | The ticker doesn't exist or isn't covered by your FMP plan. Check the spelling (`AAPL`, `MSFT`, `GOOGL`). |
| `FMP API error: ...` | FMP sent back its own error message, such as "Limit Reach" or "Special Endpoint". It's usually a plan or limit issue, so check your FMP account. |
| `Invalid Taiwan stock code` | Taiwan codes are 4 to 6 digits, sometimes followed by a letter for certain ETFs (`2330`, `0050`, `00632R`). Remove any `.TW` or `.TWO` suffix and any spaces. |
| `FinMind request limit reached` | You've used up FinMind's free no-token allowance for now. Wait a while, or register for a free token at <https://finmindtrade.com> and paste it into the token box. |
| `FinMind rejected the API token` | The token is wrong or expired. Re-copy it, or clear the box to use FinMind without a token. |
| `No data returned for '...'` (Taiwan) | The code doesn't exist, or there's no trading in the chosen dates. Check the code and the dates. |
| `Fewer than 2 trading days in the selected range` | The dates cover a weekend, holiday, or are in the future. Widen the date range. |
| `The start date cannot be later than the end date` | Swap or fix the two dates. |
| `AI analysis failed. The OpenAI API key was rejected` | Re-copy your OpenAI key. |
| `AI analysis failed. OpenAI rate limit or quota exceeded` | Your OpenAI account is out of credit or over its limit. Check billing at platform.openai.com. |
| `AI analysis failed. The model '...' was not found for this API key` | Your OpenAI account can't use the model the app is set to. See [Changing the AI model](#changing-the-ai-model). The chart, statistics and table still work. |
| `Address already in use` / port 8501 busy | Another Streamlit app is running. Stop it with `Ctrl + C`, or start this one on another port: `streamlit run app_v4.py --server.port 8502`. |
| The page looks stuck after clicking Analyze | The AI step can take up to about 30 seconds, and longer for big date ranges. Wait for the "AI is analyzing..." spinner to finish. |

## Changing the AI model

The app is configured to use the OpenAI model **`gpt-6.1-terra`**. If your OpenAI account can't use that model (you'll see a "model not found" message), pick one your account can use:

1. Open `app_v4.py` in any text editor.
2. Near the top, find the line `OPENAI_MODEL = "gpt-6.1-terra"`.
3. Replace the text between the quotes with a model name your account can use, for example one listed at <https://platform.openai.com/docs/models>.
4. Save the file. Streamlit notices the change. Click **Rerun** in the top-right of the page if it asks.

## Privacy and safety

- Your **API keys** are typed into the page and used only to call FMP (US), FinMind (Taiwan) and OpenAI. The app does not write them to disk or log them, and its error messages never include them.
- The **price data** is sent to OpenAI so the AI can write the report. Don't enter anything confidential.
- Never commit your API keys to Git or share them in screenshots. If a key leaks, delete it in the service's dashboard and make a new one.
- If you use Git, add `.venv/`, `__pycache__/` and `.DS_Store` to a `.gitignore` file so the virtual environment and other generated files aren't committed.

## How the app works inside

You don't need this section to use the app. It is a map for anyone who wants to read or change `app_v4.py`.

**What happens when you click Analyze:**

1. The inputs are checked (`validate_inputs`). Problems are shown as a red message and nothing else runs.
2. Prices are downloaded (`get_stock_data`, which calls `get_stock_data_fmp` for the US or `get_stock_data_finmind` for Taiwan). Both return the same table: date, open, high, low, close, volume.
3. The indicators are calculated on the **whole** downloaded history (`get_moving_averages`, then `calculate_rsi`).
4. Only then is the table cut down to your chosen dates (`filter_by_date_range`). Doing it in this order is what keeps MA60 and RSI filled in at the start of your range.
5. The page is drawn: chart (`make_chart`), statistics, RSI banner (`show_rsi_status`), AI report (`generate_ai_insights`) and the last-10-days table.

**Where to change things** (all near the top of `app_v4.py`):

| To change... | Edit... |
|---|---|
| The OpenAI model | `OPENAI_MODEL` |
| Moving-average lengths or colours | `MA_PERIODS`, `MA_COLORS` |
| RSI thresholds or allowed period range | `RSI_OVERBOUGHT`, `RSI_OVERSOLD`, `RSI_MIN_PERIOD`, `RSI_MAX_PERIOD` |
| Candle colours, currency or stock-code rules of a market | the `MARKETS` dictionary |
| How much extra history is fetched for Taiwan stocks | `WARMUP_DAYS` |
| What the AI is told to do | `SYSTEM_PROMPTS` and `USER_PROMPTS` (one Traditional Chinese and one English version of each) |

**Design rules worth keeping:**

- The interface is English; only the AI report switches language.
- The AI prompts forbid advice, predictions and buy/sell signals. Keep that wording if you edit them.
- Error messages must never contain a URL, API key or token.

## Project files

| File | What it is |
|---|---|
| **`app_v4.py`** | **The latest app. Run this one.** Adds Taiwan stocks (FinMind) on top of everything in version 3. |
| `app_v3.py` | Version 3: US stocks only, with RSI and the AI language toggle. |
| `app_v2.py` | Version 2: candlesticks, moving averages, AI report in Traditional Chinese only, no RSI. |
| `app_v1.py` | Version 1: the first implementation of the specification. |
| `requirements.txt` | The list of Python packages to install. |
| `spec_v4.md` | Full specification of version 4 in English, detailed enough to recreate the app from scratch (constants, prompts, messages, formulas, acceptance tests). |
| `spec_v4.zh-TW.md` | The same specification in Traditional Chinese (繁體中文). |
| `screenshot.png` | The screenshot shown at the top of this README. |
| `docs/` | The static demo web page for GitHub Pages (`index.html`, a copy of the screenshot, and an empty `.nojekyll` marker file). |
| `tools/build_demo.py` | Regenerates `docs/index.html` from live Taiwan stock data. |
| `.gitignore` | Tells Git which files not to commit (virtual environment, caches, secrets). |

## Version history: from v1 to v4

The app was built in four steps. Each version is a separate file that still runs, so you can compare them. All four grew out of the same written specification, a course document that is not stored in this repository; each later version adds one main capability. `spec_v4.md` is the complete, self-contained specification of the final version.

### At a glance

| Feature | v1 `app_v1.py` | v2 `app_v2.py` | v3 `app_v3.py` | v4 `app_v4.py` |
|---|:---:|:---:|:---:|:---:|
| US stocks (data from FMP) | ✅ | ✅ | ✅ | ✅ |
| Candlestick chart, MA5 / MA10 / MA20 / MA60, volume | ✅ | ✅ | ✅ | ✅ |
| Start price, end price and change statistics | ✅ | ✅ | ✅ | ✅ |
| AI technical-analysis report | ✅ | ✅ | ✅ | ✅ |
| Table of the last 10 trading days | ✅ | ✅ | ✅ | ✅ |
| Friendly error messages, keys kept out of errors | ✅ | ✅ | ✅ | ✅ |
| Automatic retry on network errors | — | ✅ | ✅ | ✅ |
| RSI indicator (adjustable period, chart panel, statistic, AI section) | — | — | ✅ | ✅ |
| AI report language toggle (Traditional Chinese / English) | — | — | ✅ | ✅ |
| Taiwan stocks (data from FinMind, no key needed) | — | — | — | ✅ |
| Currency and candle colours that follow the market | — | — | — | ✅ |
| Chart panels | 2 | 2 | 3 | 3 |
| Headline statistics shown | 3 | 3 | 4 | 4 |
| Languages the AI report can use | 繁體中文 | 繁體中文 | 繁體中文 / English | 繁體中文 / English |

The interface itself has been English in every version. (All four files were also patched later to remove a Streamlit warning about deprecated chart options.)

### Step by step

**v1: the first working app** (`streamlit run app_v1.py`)

- A direct build of the written specification, which was first translated from Chinese into English.
- Pick a US ticker and a date range, and get a candlestick chart with four moving averages and volume, three headline numbers (start price, end price, change), an AI-written technical report (in Traditional Chinese) and a table of the latest 10 trading days.
- Basic checks and error messages for a missing ticker or key, bad dates, FMP and OpenAI problems.
- Indicators are calculated on the full price history and then cut to your dates, so the start of your range isn't left empty.
- The specification originally named the `o4-mini` model; the project later switched to `gpt-6.1-terra`.

**v2: a cleaner, sturdier rewrite** (`streamlit run app_v2.py`)

- Same features as v1, rebuilt from the same specification with a tidier structure.
- Retries the price download once if the network hiccups.
- Input checks gathered into one place and clearer, plain-language messages for OpenAI problems.

**v3: RSI and a choice of report language** (`streamlit run app_v3.py`)

- **RSI added** (Relative Strength Index), based on a change request: an adjustable period (5 to 30 days, default 14), a third chart panel with 70/30 lines and red/green overbought/oversold zones, a fourth statistic with a banner that names the zone, an RSI column in the table, and an "RSI analysis" section in the AI report.
- RSI uses Wilder's smoothing, the method most charting platforms use.
- **AI language toggle:** choose Traditional Chinese or English for the report. The rest of the interface stays in English.
- **Wording kept neutral:** the change request asked for overbought and oversold "recommendations". The app describes the RSI zone instead and tells the AI never to present it as a buy or sell signal, in line with the specification's "no investment advice" rule.

**v4: Taiwan stocks** (`streamlit run app_v4.py`, **the current version**)

- **New *Market* switch** in the sidebar: *United States (FMP)* or *Taiwan (FinMind)*.
- Taiwan data comes from the FinMind API using the plain stock code (for example `2330`). It works without a key; an optional free token raises the request limit.
- The currency (`$` / `NT$`), the candle colours (US: green up, red down; Taiwan: red up, green down), the default stock symbol, the stock-code check and the required keys all follow the chosen market.
- For Taiwan the app downloads an extra 400 days before your start date so the moving averages and RSI are fully calculated from your first day. Days with no trading are left out, and a note reminds you that Taiwan prices are not adjusted for dividends.
- Everything from v3 (RSI, language toggle) works for both markets.

### Where the specifications fit

| Step | Specification |
|---|---|
| v1 and v2 | Built from the original course specification (Chinese), translated into English. Not stored in this repository. |
| v3 | The same specification plus the RSI and language-toggle additions. Not stored in this repository. |
| v4 (Taiwan stocks) | `spec_v4.md` (English) and `spec_v4.zh-TW.md` (Traditional Chinese). Written to be complete enough to recreate the final app from scratch. |

## Demo web page (GitHub Pages)

The Streamlit app needs Python and API keys, so it can't run inside a web page. For people who just want a look, the repository also contains a **static demo page**, `docs/index.html`. It shows the screenshot, an interactive chart (hover, zoom, pan) built from real Taiwan stock data for `2330` (TSMC), a short explanation of the app, run instructions and the version history. It does not include an AI report, because that needs your own OpenAI key.

**To publish it on GitHub** (one-time setup, done in your browser):

1. Open the repository on GitHub and go to **Settings**, then **Pages**.
2. Under **Build and deployment**, set **Source** to *Deploy from a branch*.
3. Choose branch **`main`** and folder **`/docs`**, then click **Save**.
4. After a minute or two the page is live at <https://terenzio.github.io/InvestingDashboard/>.

GitHub shows `.html` files as source code when you browse the repository, which is why this setting is needed.

**To refresh the chart with the latest data**, run this from the project folder with the virtual environment active, then commit and push the changed files in `docs/`:

```
python tools/build_demo.py
```

The script downloads recent `2330` prices from FinMind (no key needed), draws the chart with the same code the app uses, and rewrites `docs/index.html`.
