"""Banc d'essai (suite de neuf_benchmark.py) : références STATISTIQUES pour le neuf.

Holt-Winters amorti saisonnier sur les flux mensuels (cumul reconstruit), lissage amorti
du cumul, retour à la moyenne directe, et leurs moyennes 50/50 avec la naïve. Même
protocole que neuf_benchmark.py. Usage : python bench/neuf_statistique.py [chantiers|surface|permis|ancien]
Dépend de statsmodels (hors requirements.txt : banc d'essai seulement).
"""
import sys, warnings, numpy as np, pandas as pd
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import neuf_benchmark as nb
from statsmodels.tsa.holtwinters import ExponentialSmoothing
warnings.filterwarnings('ignore')
cible=sys.argv[1] if len(sys.argv)>1 else 'chantiers'
flux,m=nb.charger(cible); y=nb.cumul12(flux)
mil=pd.date_range('2010-01-01',y.index.max()-pd.DateOffset(months=1),freq='MS')
H=18
res={}
def add(n,h,p,r,last):
    res.setdefault(n,{}).setdefault(h,[]).append((abs(p-r)/r, np.sign(p-last)==np.sign(r-last)))
for t in mil:
    ft=flux[flux.index<=t]; yt=y[y.index<=t]; last=yt.iloc[-1]
    fut=pd.date_range(t+pd.DateOffset(months=1),periods=H,freq='MS')
    P={'naive':pd.Series(last,index=fut)}
    try:
        f=ExponentialSmoothing(ft.values.astype(float),trend='add',damped_trend=True,seasonal='add',seasonal_periods=12).fit()
        fc=f.forecast(H); full=np.concatenate([ft.values[-11:],fc])
        P['hw_flux']=pd.Series([full[i:i+12].sum() for i in range(H)],index=fut)
    except Exception as e: pass
    try:
        f=ExponentialSmoothing(yt.values.astype(float),trend='add',damped_trend=True).fit()
        P['ets_cumul']=pd.Series(f.forecast(H),index=fut)
    except Exception: pass
    # mean reversion direct: log change over h on log deviation from 5y mean & momentum
    ly=np.log(yt); 
    out=[]
    for h in range(1,H+1):
        dh=(ly.shift(-h)-ly)
        X=pd.DataFrame({'dev':ly-ly.rolling(60).mean(),'mom':ly-ly.shift(6)}).join(dh.rename('y')).dropna()
        if len(X)<60: out.append(last); continue
        b,_=nb.ols(X[['dev','mom']].values,X['y'].values)
        xn=[ (ly-ly.rolling(60).mean()).iloc[-1],(ly-ly.shift(6)).iloc[-1]]
        out.append(last*np.exp(b[0]+b[1]*xn[0]+b[2]*xn[1]))
    P['reversion']=pd.Series(out,index=fut)
    for k in ['hw_flux','ets_cumul','reversion']:
        if k in P: P['c50_'+k]=(P[k]+P['naive'])/2
    for n,p in P.items():
        for h,d in enumerate(fut,1):
            if d in y.index: add(n,h,p[d],y[d],last)
B=nb.BLOCS
naiv=[np.mean([x[0] for h in range(lo,hi+1) for x in res['naive'][h]])*100 for _,lo,hi in B]
print(cible,'naive',' '.join(f'{v:6.2f}' for v in naiv))
for n in res:
    mp=[np.mean([x[0] for h in range(lo,hi+1) for x in res[n][h]])*100 for _,lo,hi in B]
    dr=[np.mean([x[1] for h in range(lo,hi+1) for x in res[n][h]])*100 for _,lo,hi in B]
    print(f'{n:14s}',' '.join(f'{v:6.2f}' for v in mp),'| évité',' '.join(f'{100*(1-a/b):+6.1f}' for a,b in zip(mp,naiv)),'| sens',' '.join(f'{v:3.0f}' for v in dr))
