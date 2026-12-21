"""Atomic publication of the four dashboard tables."""
from datetime import datetime,timedelta
import hashlib
import io
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo
from zipfile import ZipFile, ZIP_DEFLATED

import psycopg

FILES={n+'.parquet' for n in ('archive','archive_scores','yahoo','yahoo_scores')}


def connect(dsn):
    return psycopg.connect(dsn,sslmode='require',prepare_threshold=None,connect_timeout=20)


def status(dsn):
    with connect(dsn) as db:
        return db.execute('select revision,session_day from anomaly.snapshot where id=1').fetchone()


def download(dsn,root):
    with connect(dsn) as db:
        version,body=db.execute('select revision,payload from anomaly.snapshot where id=1',binary=True).fetchone()
    if hashlib.sha256(body).hexdigest()!=version:
        raise ValueError('Checksum mismatch')
    with ZipFile(io.BytesIO(body)) as z:
        if set(z.namelist())!=FILES or len(z.infolist())!=4 or sum(i.file_size for i in z.infolist())>64*1024**2:
            raise ValueError('Invalid snapshot')
        for name in FILES:
            (root/name).write_bytes(z.read(name))
    return version


def publish(dsn,root):
    import pandas as pd
    raw=pd.read_parquet(root/'yahoo.parquet',columns=['Date','Ticker'])
    scores=pd.read_parquet(root/'yahoo_scores.parquet')
    day=raw.Date.max()
    latest=scores[scores.Date==day]
    if latest.Ticker.nunique()<300 or not latest.Score.between(0,100).all():
        raise ValueError('Incomplete market coverage')
    buf=io.BytesIO()
    with ZipFile(buf,'w',ZIP_DEFLATED) as z:
        for name in sorted(FILES):
            z.write(root/name,name)
    body=buf.getvalue()
    revision=hashlib.sha256(body).hexdigest()
    with connect(dsn) as db:
        row=db.execute("""insert into anomaly.snapshot(id,session_day,revision,payload)
            values(1,%s,%s,%s) on conflict(id) do update set session_day=excluded.session_day,
            revision=excluded.revision,payload=excluded.payload,published_at=now()
            where anomaly.snapshot.session_day<=excluded.session_day returning revision""",
            (day.date(),revision,body)).fetchone()
        if not row: raise ValueError('Refusing older data')
    print(day.date(),len(latest),'stocks',len(body),'bytes',revision)


if __name__=='__main__':
    dsn=os.environ['ANOMALY_WRITER_DSN']
    if sys.argv[1]=='publish':
        publish(dsn,Path('data'))
    elif sys.argv[1]=='check':
        row=status(dsn)
        now=datetime.now(ZoneInfo('Asia/Jakarta'))
        target=now.date()-timedelta(days=int(now.hour<18))
        while target.weekday()>=5:
            target-=timedelta(days=1)
        run=not row or row[1]<target or os.getenv('FORCE')=='true'
        print('Last session:',row[1] if row else None,'target:',target,'refresh:',run)
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:
            print('refresh='+str(run).lower(),file=f)
