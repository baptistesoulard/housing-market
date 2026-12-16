"""Banc : prévision DIRECTE de la croissance du cumul 4 trimestres des ventes de logements
neufs (ECLN brut, nouvelle construction, 1995-), par horizon, sur des variations (OAT sur un an,
élan, permis, mises en vente), seule ou moyennée 50/50 avec Holt-Winters. Sous-périodes en fin
de sortie. Résultat et réserves : journal 06, 2026-12-16."""
import sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import neuf_benchmark as nb
import neuf_ventes_commun as nvc
from statsmodels.tsa.holtwinters import ExponentialSmoothing
warnings.filterwarnings('ignore')
q, mev, x, mq = nvc.charger()
c4 = q.rolling(4).sum().dropna()
H = 6
import sys, itertools, warnings, numpy as np, pandas as pd

stock=x['STOCK'].astype(float)
L=np.log
F=pd.DataFrame(index=c4.index.union(mq.index))
F['dr']=mq['OAT_10ans']-mq['OAT_10ans'].shift(4)
F['dr2']=mq['OAT_10ans']-mq['OAT_10ans'].shift(2)
F['dconf']=mq['Insee_Confiance_Menages']-mq['Insee_Confiance_Menages'].shift(4)
F['dint']=mq['Intentions_Achat_Logement']-mq['Intentions_Achat_Logement'].shift(4)
F['dchom']=mq['Taux_Chomage_BIT']-mq['Taux_Chomage_BIT'].shift(4)
F['dperm']=L(mq['permis_c4'])-L(mq['permis_c4']).shift(4)
F['dmev']=L(mq['mev_c4'])-L(mq['mev_c4']).shift(4)
F['dmev1']=L(mq['mev_c4'])-L(mq['mev_c4']).shift(1)
F['mom']=L(c4)-L(c4).shift(2)
F['mom4']=L(c4)-L(c4).shift(4)
F['dev']=L(c4)-L(c4).rolling(24).mean()
F['stk']=L(stock/q.rolling(4).mean())
F['rate']=mq['OAT_10ans']
SETS0={'dr':['dr'],'dr+dconf':['dr','dconf'],'dr+dperm':['dr','dperm'],'dperm':['dperm'],'dmev':['dmev'],'dmev1+dperm':['dmev1','dperm'],
 'dr+dmev':['dr','dmev'],'dconf':['dconf'],'dint':['dint'],'dchom':['dchom'],'mom':['mom'],'mom+dev':['mom','dev'],'mom+dr':['mom','dr'],
 'mom+dmev':['mom','dmev'],'mom+dperm':['mom','dperm'],'mom+dr+dperm':['mom','dr','dperm'],'stk':['stk'],'mom+stk':['mom','stk'],'dr2+dmev1':['dr2','dmev1']}
SETS={'dr':['dr'],'mom+dr':['mom','dr'],'mom+dr+dperm':['mom','dr','dperm']}
res={}
def rec(n,h,p,r,l,t): res.setdefault(n,{}).setdefault(h,[]).append((abs(p-r)/r,np.sign(p-l)==np.sign(r-l),t))
vint=c4.index[(c4.index>='2012-01-01')][:-1]
lc=L(c4)
for t in vint:
    yt=c4[c4.index<=t]; l=yt.iloc[-1]; qt=q[q.index<=t]
    fut=pd.date_range(t+pd.DateOffset(months=3),periods=H,freq='3MS')
    P={'naive':pd.Series(l,index=fut)}
    f=ExponentialSmoothing(qt.values,trend='add',damped_trend=True,seasonal='add',seasonal_periods=4).fit().forecast(H)
    full=np.concatenate([qt.values[-3:],f]); P['hw_flux']=pd.Series([full[i:i+4].sum() for i in range(H)],index=fut)
    for n,cs in SETS.items():
        out=[]
        for h in range(1,H+1):
            y=(lc.shift(-h)-lc)
            ok=y.index[y.index+pd.DateOffset(months=3*h)<=t]   # issue connu à t
            D=F[cs].reindex(ok).join(y.rename('y')).dropna()
            if len(D)<24: out=None;break
            b,_=nb.ols(D[cs].values,D.y.values)
            xn=F[cs].loc[t].values
            if np.isnan(xn).any(): out=None;break
            out.append(l*np.exp(b[0]+float(np.dot(b[1:],xn))))
        if out: P['G:'+n]=pd.Series(out,index=fut)
    for n in [k for k in P if k.startswith('G:')]: P['c50 '+n+'+hw']=(P[n]+P['hw_flux'])/2
    for n,p in P.items():
        for h,fd in enumerate(fut,1):
            if fd in c4.index: rec(n,h,p[fd],c4[fd],l,t)

blocs=[('1-3m',[1]),('4-6m',[2]),('7-12m',[3,4]),('13-18m',[5,6])]
for lab,cut in [('2012-2019',lambda t:t<pd.Timestamp('2020-01-01')),('2020-2026',lambda t:t>=pd.Timestamp('2020-01-01')),('ensemble 2012-2026',None)]:
    print(lab)
    def sel(n,hs):
        return [e[0] for h in hs for e in res[n][h] if (cut(e[2]) if cut else True)]
    nvv=[np.mean(sel('naive',hs))*100 for _,hs in blocs]
    for n in ['hw_flux','G:dr','G:mom+dr','c50 G:dr+hw','c50 G:mom+dr+hw']:
        mp=[np.mean(sel(n,hs))*100 for _,hs in blocs]
        print(f'  {n:18s}',' '.join(f'{100*(1-a/b):+5.0f}' for a,b in zip(mp,nvv)))
# coefficient courant dr
cs=['mom','dr']
for h in (2,4,6):
    y=(lc.shift(-h)-lc); ok=y.index[y.index+pd.DateOffset(months=3*h)<=c4.index[-1]]
    D=F[cs].reindex(ok).join(y.rename('y')).dropna(); b,r2=nb.ols(D[cs].values,D.y.values); print('h',h,'coef mom,dr',b.round(3),'r2',round(r2,2),len(D))
print('dr actuel',F['dr'].dropna().iloc[-3:].round(2).to_dict(),'mom',F['mom'].dropna().iloc[-1].round(3))
