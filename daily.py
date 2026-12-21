"""One local refresh. Optional Telegram summary only when explicitly configured."""
import os
import pandas as pd
import requests
from scanner import scan
from sources import DATA, archive, refresh, store


def notify(scores):
    token=os.getenv('TELEGRAM_BOT_TOKEN')
    chat=os.getenv('TELEGRAM_CHAT_ID')
    if not token or not chat:
        return
    date=scores.Date.max()
    top=scores[(scores.Date==date)&(scores.Score>=95)].head(10)
    if top.empty:
        return
    lines=[f'NusaAnomaly • {date:%d %b %Y} • skor ≥ 95']
    for row in top.itertuples():
        lines.append(f'{row.Ticker}  {row.Score:.1f}  |  {row.change:+.2f}%  |  {row.relative:.1f}×')
    lines.append('Sinyal statistik untuk riset, bukan rekomendasi transaksi.')
    try:
        r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',
                        json={'chat_id':chat,'text':'\n'.join(lines)},timeout=15)
        r.raise_for_status()
    except requests.RequestException:
        raise RuntimeError('Telegram delivery failed. Check bot settings.') from None


if __name__=='__main__':
    if not (DATA/'archive.parquet').exists():
        archive(DATA/'idx.zip')
    raw=refresh(save=False)
    scores=scan(raw)
    if scores.Date.max()!=raw.Date.max():
        raise RuntimeError('No eligible stocks for latest session')
    previous=DATA/'yahoo_scores.parquet'
    if previous.exists() and scores.Date.max()<pd.read_parquet(previous,columns=['Date']).Date.max():
        raise RuntimeError('Refusing older snapshot')
    store(raw,'yahoo')
    store(scores,'yahoo_scores')
    print('Completed',scores.Date.max(),len(scores))
    notify(scores)
