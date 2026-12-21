"""Build a reproducible IDX archive or a separate Yahoo Finance snapshot."""
from pathlib import Path
from zipfile import ZipFile
import re
import time
import pandas as pd
import requests

DATA=Path(__file__).resolve().parent/'data'
DATA.mkdir(exist_ok=True)
SECTORS=dict(zip('IDXENERGY IDXBASIC IDXINDUST IDXNONCYC IDXCYCLIC IDXHEALTH IDXFINANCE IDXPROPERT IDXTECHNO IDXINFRA IDXTRANS'.split(),
                 ['Energi','Bahan baku','Industri','Konsumen primer','Konsumen nonprimer','Kesehatan','Keuangan','Properti','Teknologi','Infrastruktur','Transportasi']))
ARCHIVE='https://codeload.github.com/Pholenk/IDX-Dataset/zip/refs/heads/main'


def store(frame,name):
    tmp=DATA/(name+'.tmp')
    frame.to_parquet(tmp,index=False)
    tmp.replace(DATA/(name+'.parquet'))


def archive(path):
    if not path.exists():
        with requests.get(ARCHIVE,stream=True,timeout=90) as response:
            response.raise_for_status()
            with path.with_suffix('.part').open('wb') as out:
                for chunk in response.iter_content(1<<20):
                    out.write(chunk)
        path.with_suffix('.part').replace(path)
    rows=[]
    with ZipFile(path) as z:
        for item in z.namelist():
            code=Path(item).stem
            sector=code in SECTORS and '/indices/csv/' in item
            if not sector and not re.search(r'/stocks/csv/[A-Z]{4,5}\.csv$',item):
                continue
            with z.open(item) as f:
                d=pd.read_csv(f,usecols=['Date','Previous','Close','Volume']+([] if sector else ['Name']))
            if d.empty: continue
            d=d.sort_values('Date').tail(300).copy()
            d['Ticker']=code
            if sector: d['Name']=SECTORS[code]
            rows.append(d)
    frame=pd.concat(rows,ignore_index=True)
    frame.Date=pd.to_datetime(frame.Date)
    store(frame,'archive')
    print('Archive',frame.Ticker.nunique(),frame.Date.max(),flush=True)


def yahoo(code,name):
    response=requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{code}.JK',
        params={'range':'2y','interval':'1d'},headers={'User-Agent':'Mozilla/5.0'},timeout=12)
    response.raise_for_status()
    obj=response.json()['chart']['result'][0]
    quote=obj['indicators']['quote'][0]
    dates=pd.to_datetime(obj['timestamp'],unit='s',utc=True).tz_convert('Asia/Jakarta').tz_localize(None).normalize()
    frame=pd.DataFrame(dict(Date=dates,Close=quote['close'],Volume=quote['volume'],Ticker=code,Name=name))
    frame=frame.dropna().drop_duplicates('Date').sort_values('Date')
    now=pd.Timestamp.now(tz='Asia/Jakarta').tz_localize(None)
    frame=frame[frame.Date<now.normalize()+pd.Timedelta(days=int(now.hour>=18))].copy()
    frame['Previous']=frame.Close.shift()
    return frame.tail(300)


def refresh(save=True):
    base=pd.read_parquet(DATA/'archive.parquet')
    names=base.sort_values('Date').groupby('Ticker').Name.last()
    from concurrent.futures import ThreadPoolExecutor
    frames=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i in range(0,len(names),4):
            jobs=[pool.submit(yahoo,code,name) for code,name in names.iloc[i:i+4].items()]
            for job in jobs:
                try:
                    d=job.result()
                    if len(d): frames.append(d)
                except requests.HTTPError as e:
                    if e.response.status_code in [429,403]: raise
                except (requests.RequestException,ValueError,TypeError,KeyError,IndexError):
                    continue
            if i%40==0: print(i,len(frames),flush=True)
            time.sleep(.4)
    if not frames: raise RuntimeError('Yahoo unavailable')
    frame=pd.concat(frames,ignore_index=True)
    count=frame[frame.Date==frame.Date.max()].Ticker.nunique()
    if count<len(names)*.75: raise RuntimeError(f'Incomplete session: {count}/{len(names)}')
    if save: store(frame,'yahoo')
    return frame


if __name__=='__main__':
    import sys
    if '--live' in sys.argv: refresh()
    else: archive(Path(sys.argv[1]) if len(sys.argv)>1 else DATA/'idx.zip')
