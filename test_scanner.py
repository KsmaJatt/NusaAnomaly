from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scanner import scan,features
from sources import DATA


def sample():
    rng=np.random.default_rng(7)
    days=pd.bdate_range('2024-01-01',periods=135)
    return pd.concat([pd.DataFrame(dict(Ticker=str(i),Date=days,Volume=rng.integers(200000,400000,len(days)),
                    Previous=2000.,Close=2000+rng.normal(0,20,len(days)))) for i in range(9)],ignore_index=True)


def test_baseline():
    x=sample().iloc[:21].copy()
    x.loc[20,'Volume']*=10
    assert features(x).relative.iloc[-1]==pytest.approx(x.Volume.iloc[-1]/x.Volume.iloc[:20].mean())


def test_holdout():
    raw=sample()
    scored=scan(raw)
    assert scored.Score.between(0,100).all()
    assert scored.Date.nunique()==60
    target=scored.Date.max()
    raw.loc[raw.Date==target,'Close']*=1.2
    after=scan(raw)
    def prior(df):
        return df[df.Date<target].set_index(['Date','Ticker']).Score.sort_index()
    pd.testing.assert_series_equal(prior(scored),prior(after))
    assert scored[scored.Date==target].forward.isna().all()
    assert not scored.duplicated(['Date','Ticker']).any()


@pytest.mark.skipif(not (DATA/'archive_scores.parquet').exists(),reason='Requires archive')
def test_pages():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file('app.py',default_timeout=60).run()
    assert not app.exception
    assert len(app.dataframe[0].value)>0
    code=app.dataframe[0].value.iloc[0,0]
    app.text_input[0].set_value(code).run()
    assert len(app.dataframe[0].value)==1
    for page in ['Peta sektor','Uji historis','Metode','Pemindai']:
        app.segmented_control[0].set_value(page).run()
        assert not app.exception,page
        if page=='Uji historis':
            for threshold in (95,99):
                app.slider[0].set_value(threshold).run()
                assert not app.exception
                table=app.dataframe[0].value
                for group,rule in [('Anomali','≥'),('Pembanding','<')]:
                    label=f'Naik setelah 5 sesi · skor {rule} {threshold}'
                    metric=next(m for m in app.metric if m.label==label)
                    if group in table.index:
                        assert float(metric.value.rstrip('%').replace(',','.'))==pytest.approx(table.loc[group,'Naik %'],abs=0.011)
                    else:
                        assert metric.value=='—'
