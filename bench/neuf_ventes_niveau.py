"""Banc : régression de NIVEAU (mécanique de l'ancien) sur les ventes de logements neufs.
Résultat 2026-12-16 : échoue (sens < 50 %, erreur 1,5 à 3 fois celle de la naïve). Voir journal 06."""
import sys, itertools, warnings
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import neuf_benchmark as nb
import neuf_ventes_commun as nvc
from statsmodels.tsa.holtwinters import ExponentialSmoothing
warnings.filterwarnings('ignore')
q, mev, x, mq = nvc.charger()
c4 = q.rolling(4).sum().dropna()
SPECS={'oat+conf':['OAT_10ans','Insee_Confiance_Menages'],'oat+chom':['OAT_10ans','Taux_Chomage_BIT'],
 'oat+intent':['OAT_10ans','Intentions_Achat_Logement'],'oat+permis':['OAT_10ans','permis_c4'],'permis':['permis_c4'],
 'conf+chom':['Insee_Confiance_Menages','Taux_Chomage_BIT'],'oat+conf+permis':['OAT_10ans','Insee_Confiance_Menages','permis_c4'],
 'oat':['OAT_10ans']}
H=6; MAXK=6
def fitpred(cols_,t,yt,fade=3):
    best=None
    for ks in itertools.product(range(0,MAXK+1),repeat=len(cols_)):
        X=pd.concat([mq[c].shift(k) for c,k in zip(cols_,ks)],axis=1).reindex(yt.index)
        dd=X.join(yt.rename('y')).dropna()
        if len(dd)<24: continue
        b,r2=nb.ols(dd.iloc[:,:-1].values,dd.y.values)
        if best is None or r2>best[0]: best=(r2,ks,b)
    if best is None: return None
    _,ks,b=best
    last={c:mq[c][mq.index<=t].dropna().iloc[-1] for c in cols_}
    def lvl(dte):
        v=[]
        for c,k in zip(cols_,ks):
            dd=dte-pd.DateOffset(months=3*k)
            val=mq[c].get(dd) if dd<=t else None
            v.append(last[c] if val is None or pd.isna(val) else float(val))
        return b[0]+float(np.dot(b[1:],v))
    anc=yt.iloc[-1]-lvl(t)
    fut=pd.date_range(t+pd.DateOffset(months=3),periods=H,freq='3MS')
    return pd.Series([lvl(f)+anc*max(0,1-(h-1)/fade) for h,f in enumerate(fut,1)],index=fut)
res={}
def rec(n,h,p,r,l): res.setdefault(n,{}).setdefault(h,[]).append((abs(p-r)/r,np.sign(p-l)==np.sign(r-l),(r-p)/p))
vint=c4.index[(c4.index>='2012-01-01')][:-1]
for t in vint:
    yt=c4[c4.index<=t]; l=yt.iloc[-1]; qt=q[q.index<=t]
    fut=pd.date_range(t+pd.DateOffset(months=3),periods=H,freq='3MS')
    P={'naive':pd.Series(l,index=fut)}
    P['ets_c4']=pd.Series(ExponentialSmoothing(yt.values,trend='add',damped_trend=True).fit().forecast(H),index=fut)
    f=ExponentialSmoothing(qt.values,trend='add',damped_trend=True,seasonal='add',seasonal_periods=4).fit().forecast(H)
    full=np.concatenate([qt.values[-3:],f]); P['hw_flux']=pd.Series([full[i:i+4].sum() for i in range(H)],index=fut)
    for n,cs in SPECS.items():
        r=fitpred(cs,t,yt)
        if r is not None: P['M:'+n]=r
    for n in [k for k in P if k.startswith('M:')]:
        P['c50 '+n+'+hw']=(P[n]+P['hw_flux'])/2
    for n,p in P.items():
        for h,f in enumerate(fut,1):
            if f in c4.index: rec(n,h,p[f],c4[f],l)
print('vintages',len(vint),vint[0].date(),vint[-1].date())
blocs=[('1-3m',[1]),('4-6m',[2]),('7-12m',[3,4]),('13-18m',[5,6])]
nv=[np.mean([e[0] for h in hs for e in res['naive'][h]])*100 for _,hs in blocs]
print(f"{'':26s}",' '.join(f'{b:>6s}' for b,_ in blocs),'| évité vs naïve %','| sens %')
for n in res:
    mp=[np.mean([e[0] for h in hs for e in res[n][h]])*100 for _,hs in blocs]
    dr=[np.mean([e[1] for h in hs for e in res[n][h]])*100 for _,hs in blocs]
    print(f'{n:26s}',' '.join(f'{v:6.1f}' for v in mp),'|',' '.join(f'{100*(1-a/b):+5.0f}' for a,b in zip(mp,nv)),'|',' '.join(f'{v:3.0f}' for v in dr))
