"""Mutazioni locali indipendenti. Nessuna origine Sonnet attribuita."""
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import shutil

ROOT=Path(__file__).resolve().parents[1]
C="skills/bim-core/scripts/"
A="skills/allplan-modeling/scripts/"
MUTANTS=[
    ("bordo TIN",C+"tin.py","min(a,b,1-a-b) >= 0","min(a,b,1-a-b) > 0","test_tin_utm"),
    ("quota multipla",C+"tin.py","max(values) != min(values)","False","test_tin_utm"),
    ("soglia Z",C+"tin.py","if abs(gap) <= tol:","if True:","test_tin"),
    ("coppia alla soglia",A+"punti.py","(y-py)**2 <= xy**2","(y-py)**2 < xy**2","test_rilievo"),
    ("larghezza nulla",A+"punti.py","if n < 3:\n        return False","if n < 3:\n        return True","test_rilievo"),
    ("chiave posizionale",C+"lotto.py",'tag = f"{a}_{b}"','tag = f"{i}_{j}"',"test_chiavi"),
    ("punti XY duplicati",C+"lotto.py",'tuple(pt[:2]) not in pts','True',"test_chiavi",('f"T{pt[0]}_{pt[1]}"','f"T{pt[0]}_{pt[1]}_{pt[2]}"')),
    ("booleano",C+"lotto.py","type(i) is int","isinstance(i,int)","test_chiavi"),
    ("soglia di altezza",C+"lotto.py",'50 <= d <= top-z-100','50 <= d <= top-z',"test_rifiuti"),
    ("tolleranza angolare",C+"delta.py","gap = min(gap, 360-gap)","gap = 0","test_soglie"),
    ("risposta estranea",A+"ponte.py",'r.get("nonce")==n','True',"test_stato_incerto"),
    ("ripristino parziale",A+"nativo.py","            restore()","            pass","test_ripresa_pythonpart"),
    ("host non verificato",A+"nativo.py",'year in (str(CONF["version"]),str(CONF["version"])[2:])','True',"test_ripresa_pythonpart"),
    ("scadenza della coda",A+"ponte.py",'time.time()>=job["expiry"]','False',"test_stdio")
]
def run(folder,tests):
    return subprocess.run([sys.executable,"-B","-X","utf8",str(folder/"tests/regressione.py"),
                           *["Suite."+name for name in sorted(set(tests))]],
                          encoding="utf8",capture_output=True,timeout=60)

if __name__=="__main__":
    baseline=run(ROOT,[x[4] for x in MUTANTS])
    if baseline.returncode:
        raise SystemExit(baseline.stderr[-1700:])
    result=[]
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/"candidate"
        shutil.copytree(ROOT/"skills",target/"skills")
        shutil.copyfile(ROOT/"installa.py",target/"installa.py")
        (target/"tests").mkdir()
        shutil.copyfile(ROOT/"tests/regressione.py",target/"tests/regressione.py")
        for label,path,a,b,test,*other in MUTANTS:
            f=target/path
            s=f.read_text("utf8")
            mutant=s
            for old,new in [(a,b),*other]:
                assert mutant.count(old)==1,(label,old)
                mutant=mutant.replace(old,new)
            compile(mutant,path,"exec")
            f.write_text(mutant,encoding="utf8")
            p=run(target,[test])
            f.write_text(s,encoding="utf8")
            detected=p.returncode==1 and "FAIL: "+test in p.stderr
            result.append(dict(name=label,file=path,test=test,detected=detected,code=p.returncode,
                               reason=p.stderr.split("----------------------------------------------------------------------")[-2][-240:] if p.returncode else ""))
    print(json.dumps(dict(source="local",detected=sum(x["detected"] for x in result),
                          total=len(result),results=result),ensure_ascii=False,indent=2))
    sys.exit(0 if all(x["detected"] for x in result) else 1)
