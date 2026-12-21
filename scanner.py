"""Fixed chronological holdout. Relative daily scores, not probabilities."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sources import SECTORS, DATA, store

FEATURES=['z','surge','risk']


def features(prices):
    d=prices.drop_duplicates(['Ticker','Date']).sort_values(['Ticker','Date']).reset_index(drop=True)
    d=d[(d.Close>0)&(d.Previous>0)&(d.Volume>=0)].copy()
    d['change']=100*(d.Close/d.Previous-1)
    grp=d.groupby('Ticker')
    prev=grp.change.shift()
    rolling=prev.groupby(d.Ticker).rolling(20)
    mean=rolling.mean().droplevel(0)
    std=rolling.std().droplevel(0)
    d['z']=(d.change-mean)/std.clip(lower=.5)
    baseline=grp.Volume.shift().groupby(d.Ticker).rolling(20).mean().droplevel(0)
    d['relative']=d.Volume/baseline.where(baseline>0)
    d['surge']=np.log1p(d.relative)
    d['risk']=np.log1p(std)
    turnover=(d.Close*d.Volume).groupby(d.Ticker).shift()
    d['typical']=turnover.groupby(d.Ticker).rolling(20).median().droplevel(0)
    return d


def scan(prices):
    prices=prices.drop_duplicates(['Ticker','Date'])
    d=features(prices)
    d=d[~d.Ticker.isin(SECTORS)&(d.Volume>0)&(d.typical>=100_000_000)].dropna(subset=FEATURES).copy()
    sessions=sorted(prices.Date.unique())
    cutoff=sessions[-60]
    training=d[d.Date<cutoff]
    x=training[FEATURES].sample(min(5000,len(training)),random_state=17)
    test=d[d.Date>=cutoff].copy()
    scaler=StandardScaler().fit(x)
    X=scaler.transform(x)
    Y=scaler.transform(test[FEATURES])
    forest=IsolationForest(n_estimators=80,random_state=17).fit(X)
    lof=LocalOutlierFactor(n_neighbors=35,novelty=True).fit(X)
    ae=MLPRegressor(hidden_layer_sizes=(6,2,6),random_state=17,early_stopping=True,max_iter=300).fit(X,X)
    test['IForest']=-forest.score_samples(Y)
    test['LOF']=-lof.score_samples(Y)
    test['AE']=np.mean((Y-ae.predict(Y))**2,axis=1)
    test['Z']=test.z.abs()
    cols=['IForest','LOF','AE','Z']
    ranks=test.groupby('Date')[cols].rank(pct=True)*100
    test[cols]=ranks
    test['Score']=ranks.mean(axis=1)
    # Use exact exchange sessions, excluding missing or suspended exits.
    future=prices[prices.Volume>0].copy()
    future['Date']=future.Date.map(dict(zip(sessions[5:],sessions[:-5])))
    future=future.dropna(subset=['Date'])[['Date','Ticker','Close']].rename(columns={'Close':'exit'})
    test=test.merge(future,on=['Ticker','Date'],how='left',validate='one_to_one')
    test['forward']=100*(test.exit/test.Close-1)
    return test.drop(columns='exit').sort_values(['Date','Score'],ascending=False)


def build(name):
    raw=pd.read_parquet(DATA/f'{name}.parquet')
    results=scan(raw)
    if results.Date.max()!=raw.Date.max(): raise ValueError('No current scores')
    print(name,results.Date.max(),len(results),results.Date.value_counts().get(results.Date.max()))
    print(results[['Ticker','change','relative','Score']].head())
    store(results,name+'_scores')


if __name__=='__main__':
    import sys
    build(sys.argv[1] if len(sys.argv)>1 else 'archive')
