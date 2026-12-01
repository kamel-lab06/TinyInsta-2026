import time
import requests
import argparse,os,subprocess,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(); p.add_argument('action',choices=['seed','part1','part2','part3']); p.add_argument('--repo',default=str(ROOT)); p.add_argument('--project',required=True); p.add_argument('--host-template',help='URL avec {version}'); p.add_argument('--user-pattern',default='{prefix}{i}'); p.add_argument('--user-offset',type=int,default=0); p.add_argument('--seconds',type=int,default=45); p.add_argument('--repeats',type=int,default=1); p.add_argument('--purge-first',action='store_true'); p.add_argument('--optimized-version',default='optimized1'); a=p.parse_args(); repo=Path(a.repo).resolve()
def cmd(args,cwd=repo,env=None): subprocess.run(args,cwd=cwd,env=env,check=True)
sets=[('base',1000,20,20),('u100',100,20,20),('u10000',10000,20,20)]+[(f'p{x}',100,x,20) for x in (10,100,1000)]+[(f'f{x:02}',120,20,x) for x in range(5,101,5)]
if a.action=='seed':
    marker=ROOT/'raw'/f'seed-{a.project}.started'
    if marker.exists() and not a.purge_first: raise SystemExit('Seed déjà tenté : vérifier les données ou utiliser --purge-first (suppression des préfixes du projet).')
    marker.touch()
    for prefix,u,p_,f in sets:
        args=[sys.executable,'bench/seed_exact.py','--prefix',prefix,'--users',str(u),'--posts-per-user',str(p_),'--followees',str(f),'--project',a.project]
        if a.purge_first: cmd(args+['--purge'])
        cmd(args)
    sys.exit()
if not a.host_template or '{version}' not in a.host_template: p.error('--host-template doit contenir {version}')
if a.seconds<30 or a.repeats<1: p.error('minimum 30 secondes et 1 répétition')
raw=ROOT/'raw'; raw.mkdir(exist_ok=True)

def warmup(host, prefix):
    url = host + "/api/timeline"
    consecutive = 0
    deadline = time.monotonic() + 180

    print("[WARMUP] Verification de la disponibilite...", flush=True)

    while time.monotonic() < deadline:
        try:
            r = requests.get(
                url,
                params={"user": f"{prefix}_u00000", "limit": 20},
                timeout=15
            )
            if (
                r.status_code == 200
                and r.headers.get("X-Instance")
                and r.headers.get("Server-Timing")
                and r.json().get("count") == 20
            ):
                consecutive += 1
                print(f"[WARMUP] OK {consecutive}/5", flush=True)
                if consecutive >= 5:
                    print("[WARMUP] Instance prete", flush=True)
                    return
            else:
                consecutive = 0
                print(f"[WARMUP] HTTP {r.status_code}", flush=True)
        except (requests.RequestException, ValueError):
            consecutive = 0

        time.sleep(3)

    raise RuntimeError("Instance indisponible apres 180 secondes")

def measure(part,version,n,dataset,c,rep):
    prefix,u,posts,f=dataset; stem=f'{part}_{version}_{prefix}_c{c}_r{rep}'; path=raw/(stem+'.csv'); meta=raw/(stem+'.meta.json')
    if path.exists():
        print(f'[SKIP] Mesure existante : {path.name}', flush=True)
        return
    env=dict(os.environ,TINY_PREFIX=prefix,TINY_USERS=str(u),TINY_LIMIT='20',TINY_LOG=str(path)); host=a.host_template.format(version=version)
    warmup(host, prefix)
    meta.write_text(json.dumps(dict(part=part,version=version,N=n,U=u,P=posts,F=f,C=c,prefix=prefix,rep=rep,seconds=a.seconds,host=host),indent=2))
    cmd([sys.executable,'-m','locust','-f',str(repo/'bench/locustfile.py'),'--headless','-H',host,'-u',str(c),'-r',str(c),'-t',f'{a.seconds}s','--only-summary','--exit-code-on-error','0'],cwd=ROOT,env=env)
def fixed(n,fn):
    v=f'fixed{n}'
    try:
        if n == 1:
            v = 'fixed1-r2'
            cmd(['gcloud','app','versions','start',v,
                 '--project',a.project,'--quiet'])
        else:
            cmd(['bash','deploy_fixed.sh',str(n),'--project',a.project],env=dict(os.environ,GOOGLE_CLOUD_PROJECT=a.project,CLOUDSDK_CORE_PROJECT=a.project))
        fn(v)
    finally: cmd(['gcloud','app','versions','stop',v,'--project',a.project,'--quiet'])
if a.action=='part1':
    def run(v):
        for rep in range(1,a.repeats+1):
            for d in (sets if rep%2 else sets[::-1]): measure('part1',v,1,d,1,rep)
    fixed(1,run)
elif a.action=='part2':
    for n in (1,2,4):
        def run(v):
            for rep in range(1,a.repeats+1):
                for c in ((1,2,4,8,16,32,64) if rep%2 else (64,32,16,8,4,2,1)): measure('part2',v,n,sets[0],c,rep)
        fixed(n,run)
else:
    try:
        cmd(['gcloud','app','deploy','app-optimized.yaml','--version',a.optimized_version,'--no-promote','--quiet','--project',a.project])
        for rep in range(1,a.repeats+1):
            for c in ((1,2,4,8,16,32,64) if rep%2 else (64,32,16,8,4,2,1)): measure('part3',a.optimized_version,1,sets[0],c,rep)
    finally: cmd(['gcloud','app','versions','stop',a.optimized_version,'--project',a.project,'--quiet'])
