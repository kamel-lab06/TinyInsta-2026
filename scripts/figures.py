import json
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parents[1]; out=root/'figures'; out.mkdir(exist_ok=True); rows=[]
for m in sorted((root/'raw').glob('*.meta.json')):
    meta=json.loads(m.read_text()); path=m.with_name(m.name.replace('.meta.json','.csv'))
    if not path.exists() or not path.stat().st_size: continue
    d=pd.read_csv(path,keep_default_na=False).rename(columns={'T_START':'ts','LATENCY_MS':'client_ms','STATUS':'status','INSTANCE':'instance','SERVER_MS':'server_ms','ERROR':'error','USERS':'users'})
    if d.empty: continue
    for k in ['ts','client_ms','server_ms','status','users']: d[k]=pd.to_numeric(d[k],errors='coerce')
    d['end']=d.ts+d.client_ms/1000
    start=d.ts.min()+10; end=d['end'].max(); duration=end-start
    d=d[(d.ts>=start)&(d.users==meta['C'])].copy()
    if duration<=0 or d.empty: continue
    d['ok']=(d.status==200)&(d.error==''); ok=d[d.ok]; instances=d.loc[d.instance!='','instance'].nunique()
    rows.append(dict(**meta,instances=instances,requests=len(d),failures=len(d)-len(ok),codes=json.dumps(d.status.value_counts().to_dict()),throughput_rps=len(ok)/duration,all_rps=len(d)/duration,client_ms=ok.client_ms.median(),mean_client_ms=d.client_ms.mean(),server_ms=ok.server_ms.median(),network_proxy_ms=(ok.client_ms-ok.server_ms).median(),little_ms=1000*meta['C']/(len(d)/duration),valid=instances==meta['N'] and (ok.instance!='').all() and ok.server_ms.notna().all() and len(ok)>0))
if not rows: raise SystemExit('Aucun journal exploitable. Exécuter les benchmarks.')
d=pd.DataFrame(rows); d.to_csv(out/'runs.csv',index=False); d=d[d.valid]
if d.empty: raise SystemExit('Aucun run valide: consulter runs.csv')
metrics=['throughput_rps','all_rps','client_ms','mean_client_ms','server_ms','network_proxy_ms','little_ms','instances','failures']
def aggregate(data,keys): return data.groupby(keys,as_index=False)[metrics].median()
def save(name,fig,data):
    data.to_csv(out/(name+'.csv'),index=False); fig.tight_layout(); fig.savefig(out/(name+'.png'),dpi=160); plt.close(fig)
def plot(ax,x,y,label=None): ax.plot(x,y,'o-',label=label); ax.grid(alpha=.25)
a=d[d.part=='part1']; b=d[d.part=='part2']; c=d[d.part=='part3']
if not a.empty:
    u=aggregate(a[a.prefix.isin(['u100','base','u10000'])],['U','P','F']); p=aggregate(a[a.prefix.str.startswith('p')],['U','P','F']); fig,axs=plt.subplots(1,2,figsize=(10,4));
    for ax,t,k,caption in [(axs[0],u,'U','P=20, F=20'),(axs[1],p,'P','U=100, F=20')]:
        plot(ax,t[k],t.server_ms); ax.set(xscale='log',xlabel=k,ylabel='Temps serveur médian (ms)',title=caption+' ; N=C=1')
    save('fig1a',fig,pd.concat([u.assign(factor='U'),p.assign(factor='P')]))
    f=aggregate(a[a.prefix.str.startswith('f')],['U','P','F']); fig,ax=plt.subplots(); plot(ax,f.F,f.server_ms,'Serveur'); plot(ax,f.F,f.client_ms,'Client'); ax.set(xlabel='F',ylabel='Temps médian (ms)',title='U=120, P=20, N=C=1'); ax.legend(); save('fig1b',fig,f)
if not b.empty:
    t=aggregate(b,['N','C','U','P','F']);
    for name,y in [('fig2a','throughput_rps'),('fig2b','client_ms')]:
        fig,ax=plt.subplots();
        for n,g in t.groupby('N'):
            plot(ax,g.C,g[y],f'N={n}');
            if name=='fig2b': ax.plot(g.C,g.little_ms,'--',label=f'Little N={n}')
        ax.set(xscale='log',xlabel='Concurrence C',ylabel='Débit réussi (req/s)' if name=='fig2a' else 'Latence (ms)',title='U=1000, P=20, F=20'); ax.legend(); save(name,fig,t)
if not b.empty and not c.empty:
    t=aggregate(pd.concat([b[b.N==1].assign(variant='avant'),c.assign(variant='après')]),['variant','N','C','U','P','F']); fig,ax=plt.subplots();
    for v,g in t.groupby('variant'): plot(ax,g.C,g.throughput_rps,v)
    ax.set(xscale='log',xlabel='C',ylabel='Débit réussi (req/s)',title='N=1, U=1000, P=20, F=20'); ax.legend(); save('fig3',fig,t)
