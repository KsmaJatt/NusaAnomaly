# NusaAnomaly

An Indonesian-language research dashboard for unusual daily price and trading volume patterns on the Indonesia Stock Exchange. It ranks liquid stocks, displays price and volume history, maps eleven sector indices, and compares five-session outcomes after unusual observations.

## Quick start

Python 3.11. On Windows use PowerShell in this directory.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python sources.py
.venv/Scripts/python scanner.py
.venv/Scripts/python -m pytest -q
.venv/Scripts/python daily.py
.\Start.cmd
```

The first two scripts download and scan the historical archive. An existing ZIP can be passed to sources.py. The daily script fetches Yahoo Finance daily bars for codes in that archive, then builds a separate snapshot. A complete scan takes several minutes. Use Refresh.cmd for later updates and reload the dashboard at http://127.0.0.1:8502. No API key is needed for local analysis.

## Method

- Require a positive trading volume, at least 20 prior valid observations and median estimated daily turnover of at least IDR 100 million. Turnover uses close times volume.
- Compute daily percentage change, standardize against the previous 20 observations with a 0.5 percentage point volatility floor, and compare volume to its prior 20-observation mean.
- Fit a standard scaler, Isolation Forest, novelty-mode Local Outlier Factor and a 3-6-2-6-3 reconstruction network using up to 5,000 observations before the last 60 sessions. Seed 17. The model inputs are signed Z, log(1 + relative volume) and log(1 + volatility).
- Average each session's cross-sectional percentiles for the three anomaly measures and absolute Z. A score of 95 is a ranking statistic. It does not estimate manipulation or predict a return.
- Compare raw closing prices five exchange sessions later. Missing exits and untraded exits are excluded. Outcomes can overlap. This descriptive study does not account for corporate actions, dividends, trading costs, survivorship or changes to index membership. Scores can change as the training window rolls forward.

## Operation and data

GitHub Actions checks Supabase at 18:30, 19:30, 20:30 and 22:00 WIB on weekdays. A current snapshot skips the scan. If a run fails, the last successful release stays online. The manual force option rebuilds the current session. Streamlit Community Cloud runs cloud_app.py and checks for updates every five minutes. Use separate PostgreSQL credentials in GitHub Actions (ANOMALY_WRITER_DSN) and Streamlit Secrets (ANOMALY_READER_DSN). The local dashboard uses its own files. Local Telegram notifications require both TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID environment variables. Do not commit secrets or datasets. Only enable notifications for a destination you control.

Historical directory and index data from [IDX-Dataset](https://github.com/Pholenk/IDX-Dataset) by Bramanditya Adi Prabowo under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Yahoo Finance availability, usage restrictions and rate limits apply. The historical directory can omit new listings and include delisted securities. Today's bar is excluded before 18:00 Jakarta time. A daily refresh aborts if less than 75% of the requested universe reports on the newest date. Check dates and coverage before interpreting the results.
