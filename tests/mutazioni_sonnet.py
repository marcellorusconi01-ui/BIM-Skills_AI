"""Undici mutazioni Sonnet adattate al contratto v3.2, sempre su copie temporanee."""
import json,re,shutil,subprocess,sys,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
M=[
 ('allplan-modeling/scripts/nativo.py',"max(abs(i-j) for i,j in zip(box,row[\"box\"]))<=0.1","max(abs(i-j) for i,j in zip(box,row[\"box\"]))<=1e9",'match geometrico senza tolleranza'),
 ('allplan-modeling/scripts/nativo.py',"geom.Width = v-y if along_y else u-x","geom.Width = 1",'larghezza vano errata'),
 ('allplan-modeling/scripts/nativo.py',"tier.SetThickness(width)","tier.SetThickness(1)",'spessore muro errato'),
 ('allplan-modeling/scripts/nativo.py',"ref.SetAbsTopElevation(w)","ref.SetAbsTopElevation(z)",'quota testa errata'),
 ('allplan-modeling/scripts/nativo.py',"require(ids==verify(read()),\"UUID dopo riapertura\")","verify(read())",'UUID non confrontati dopo riapertura'),
 ('allplan-modeling/scripts/nativo.py',"require(record.exists() and read_json(record)==ids,","require(True,",'read accetta stato incerto'),
 ('bim-core/scripts/lotto.py',"add(\"B\"+tag,\"beam\",[a-(r if i==0 else 0),b-r,top-d,","add(\"B\"+tag,\"beam\",[a-(r if i==0 else 0),b-r,top-d-1,",'quota trave -1 mm'),
 ('bim-core/scripts/lotto.py',"and z <= b < b+height < w and (kind!=\"door\" or b==z)","and b < b+height < w and (kind!=\"door\" or b==z)",'finestra sotto il muro'),
 ('bim-core/scripts/delta.py',"if not label(row[\"id\"]) or row[\"id\"] in ids:","if not label(row[\"id\"]):",'ID riusato'),
 ('bim-core/scripts/tin.py',"if not faces or max(edges.values()) > 2:","if not faces:",'lato non-manifold'),
 ('bim-core/scripts/ifc_check.py',"if len(projects) != 1:","if len(projects) > 99:",'progetto IFC mancante'),
]

def suite(path):
    p=subprocess.run([sys.executable,"-B","-X","utf8","tests/regressione.py"],cwd=path,
                     text=True,encoding="utf-8",capture_output=True,timeout=250)
    cases=re.findall(r"^test_\w+",p.stderr,re.M)
    if "skipped" in p.stderr or "Ran " not in p.stderr or "test_ifc" not in cases:
        raise RuntimeError("Suite incompleta o IFC non eseguito\n"+p.stderr[-800:])
    return p,cases


def trial(task):
    idx,(rel,a,b,name)=task
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/"BIM"
        shutil.copytree(ROOT,folder,ignore=shutil.ignore_patterns(".git","__pycache__"))
        file=folder/"skills"/rel
        src=file.read_text("utf8")
        if src.count(a)!=1:
            raise RuntimeError((name,src.count(a)))
        candidate=src.replace(a,b)
        compile(candidate,rel,"exec")
        file.write_text(candidate,encoding="utf8")
        res,tests=suite(folder)
        fails=re.findall(r"^FAIL: (test_\w+)",res.stderr,re.M)
        errors=re.findall(r"^ERROR: (test_\w+)",res.stderr,re.M)
        # M7 trasforma un contatto esatto in interferenza sulla maglia positiva.
        if errors and idx==7 and "test_telaio" in errors and "ValueError: Interferenza parete" in res.stderr and res.stderr.count("ValueError: Interferenza parete")+res.stderr.count("subprocess.CalledProcessError:")==len(errors):
            fails.append("test_telaio")
            errors=[]
        if tests!=base or errors or res.returncode!=int(bool(fails)):
            raise RuntimeError(res.stderr[-950:])
        return dict(id=idx,name=name,detected=bool(fails),failures=fails)


if __name__=="__main__":
    result,base=suite(ROOT)
    if result.returncode:
        raise RuntimeError(result.stderr[-1200:])
    with ThreadPoolExecutor(max_workers=2) as pool:
        report=list(pool.map(trial,enumerate(M,1)))
    print(json.dumps(dict(total=len(report),detected=sum(x["detected"] for x in report),
                          baseline=len(base),results=report),ensure_ascii=False,indent=2))
    sys.exit(0 if all(i["detected"] for i in report) else 1)
