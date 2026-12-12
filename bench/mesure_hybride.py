"""Modèle hybride (2026-12-12, demande de Baptiste) : sans intentions d'achat aux premiers
mois, le modèle publié au-delà, en bascule nette (3 ou 6 mois) ou en fondu linéaire (6 ou 9
mois, 9 = `forecast.FADE_MONTHS`). Lit les prévisions rejouées par
`bench/mesure_double_comptage.py` (à lancer d'abord, il écrit /tmp/double_comptage.pkl).
Résultats au journal 06.

    VARIANTES="publie,sans intentions" python bench/mesure_double_comptage.py
    python bench/mesure_hybride.py
"""
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sys, numpy as np, pandas as pd
sys.path.insert(0,'.')
import queries as q
tx=q.transactions_run_rate(q.open_warehouse()); tx.index=pd.to_datetime(tx.index); obs=tx.dropna()
df=pd.read_pickle('/tmp/double_comptage.pkl')
w=df.pivot_table(index=['vintage','h','target','naive'],columns='variante',values='pred').reset_index()
w['real']=w['target'].map(obs)
for H in (3,6):
    w[f'hybride {H}']=np.where(w.h<=H,w['sans intentions'],w['publie'])
# saut à la jonction (h=H vs h=H+1), en % du niveau, avant de filtrer le réalisé
for H in (3,6):
    a=w[w.h==H].set_index('vintage'); b=w[w.h==H+1].set_index('vintage')
    j_h=((b[f'hybride {H}']-a[f'hybride {H}'])/a['naive']*100).abs(); j_p=((b['publie']-a['publie'])/a['naive']*100).abs()
    print(f'saut moyen entre h={H} et h={H+1} : hybride {j_h.mean():.2f} % / publié {j_p.mean():.2f} % (max {j_h.max():.1f} %)')
w['naive_pred']=w['naive']
w=w.dropna(subset=['real'])
w['bloc']=pd.cut(w.h,[0,3,6,12,18],labels=['1-3','4-6','7-12','13-18'])
w['periode']=np.where(w.vintage<'2018-01-01','2009-2017','2018-2026')
def tab(d,title):
    print('\n==',title,d.vintage.nunique(),'millésimes')
    for v in ['publie','hybride 3','hybride 6','naive_pred']:
        ape=(d[v]-d.real).abs()/d.real*100
        se=(np.sign(d[v]-d.naive)==np.sign(d.real-d.naive)) if v!='naive_pred' else pd.Series(np.nan,index=d.index)
        g=pd.DataFrame({'ape':ape,'se':se,'bloc':d.bloc}).groupby('bloc',observed=True).mean()
        print(f'{v:11s}',' '.join(f"{b}: {g.loc[b,'ape']:.2f}"+(f" ({g.loc[b,'se']*100:.0f} %)" if v!='naive_pred' else '') for b in g.index))
tab(w,'Tous')
for p,d in w.groupby('periode'): tab(d,p)
# épisode en cours
tab(w[w.vintage>='2024-01-01'],'depuis 2024')
print('\n######## fondu')
w=df.pivot_table(index=['vintage','h','target','naive'],columns='variante',values='pred').reset_index()
w['real']=w['target'].map(obs)
for N in (6,9):
    a=np.clip(1-(w.h-1)/N,0,1); w[f'fondu {N}']=a*w['sans intentions']+(1-a)*w['publie']
    p=w.pivot(index='vintage',columns='h',values=f'fondu {N}'); d=(p.diff(axis=1).abs().div(w.groupby('vintage').naive.first(),axis=0)*100)
    print(f'fondu {N}: plus grand saut mensuel moyen {d.mean().max():.2f} %, max {d.max().max():.1f} %')
w=w.dropna(subset=['real']); w['bloc']=pd.cut(w.h,[0,3,6,12,18],labels=['1-3','4-6','7-12','13-18'])
w['periode']=np.where(w.vintage<'2018-01-01','2009-2017','2018-2026')
def tab2(d,title):
    print('\n==',title)
    for v in ['publie','fondu 6','fondu 9']:
        ape=(d[v]-d.real).abs()/d.real*100; se=(np.sign(d[v]-d.naive)==np.sign(d.real-d.naive))
        g=pd.DataFrame({'ape':ape,'se':se,'bloc':d.bloc}).groupby('bloc',observed=True).mean()
        print(f'{v:8s}',' '.join(f"{b}: {g.loc[b,'ape']:.2f} ({g.loc[b,'se']*100:.0f} %)" for b in g.index))
tab2(w,'Tous'); [tab2(d,p) for p,d in w.groupby('periode')]; tab2(w[w.vintage>='2024-01-01'],'depuis 2024')
