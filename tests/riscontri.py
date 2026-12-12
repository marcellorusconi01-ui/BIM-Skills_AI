"""Rivaluta esportazioni di collaudo native, senza avviare le applicazioni."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
FIELDS=("x","y","z","u","v","w")


def compare(expected,reading):
    plan={"unit":"mm","frame":reading["frame"],"tol":dict.fromkeys(FIELDS,0.1),"rows":[]}
    for r in expected:
        plan["rows"].append({"key":r["id"],"class":r["kind"],**dict(zip(FIELDS,r["box"]))})
    with tempfile.TemporaryDirectory() as tmp:
        a,b=Path(tmp)/"expected.json",Path(tmp)/"observed.json"
        a.write_text(json.dumps(plan))
        b.write_text(json.dumps(reading))
        p=subprocess.run([sys.executable,"-B",str(ROOT/"skills/bim-core/scripts/delta.py"),str(a),str(b)],
                         text=True,capture_output=True,timeout=10)
        if p.returncode or json.loads(p.stdout)["counts"]!={"equal":len(expected)}:
            raise ValueError(p.stdout+p.stderr)
    return len(expected)


def check(folder):
    def load(name):
        return json.loads((folder/name).read_text(encoding="utf-8-sig"))
    a=load("allplan.json")
    rv=load("revit.json")
    log={}
    for key,session in a.items():
        events=session["events"]
        assert events and all(e.get("restored") and not e.get("error") for e in events)
        ids=events[0]["ids"]
        assert all(e["ids"]==ids and e["release"]==str(e["version"]) and
                   e["hash"]==e["delta"]["frame"] and len(set(ids.values()))==len(ids) and
                   {r["key"]:r["id"] for r in e["delta"]["rows"]}==ids for e in events)
        assert events[0]["action"]==("rename" if key.startswith("edit") else "create")
        assert all(e["action"]=="inspect" for e in events[1:]) and any(e["mode"]=="read" for e in events[1:])
        if key.startswith("edit"):
            assert all(e["name"]==session["after"] for e in events)
            assert ids==a[key.replace("edit","ap")]["events"][0]["ids"]
        for event in events:
            log[key]=compare(session["rows"],event["delta"])
    for version,expected in (("A",20),("B",31)):
        trial=load("revit-"+version+".json")
        survey=trial["survey"]
        assert len({r["tag"] for r in survey})==len({r["uid"] for r in survey})==len(survey)==expected
        assert all(r["unlocked"] and r["native"] and r["editable"] for r in survey)
        arch={i:next(r for r in survey if r["tag"].endswith(i)) for i in ("Ingresso","Luce","Parete")}
        assert arch["Ingresso"]["host"]==arch["Luce"]["host"]==arch["Parete"]["uid"]
        for job,lot in zip(trial["plans"],trial["results"],strict=True):
            if version=="A" and lot["batch"]=="Upper":
                assert "Zona occupata" in lot["preview"]["error"] and "apply" not in lot
                continue
            assert lot["apply"]["status"]=="Committed" and lot["read"]["status"]=="Read"
            assert lot["apply"]["observed"]==lot["read"]["observed"]
            assert all(o["mm"]<=.1 and not o["pinned"] for o in lot["read"]["observed"])
            if version=="B":
                assert lot["read"]["delta"]["frame"]==job["batch"]
                log[job["batch"]]=compare(job["rows"],lot["read"]["delta"])
    for key,original in [("persist0","floor1"),("persist1","floor2"),("persist7","arch")]:
        def uid(which):
            return [r["uid"] for r in rv[which]["observed"]]
        assert uid(key)==uid(original)
    assert uid("incRead")[:3]==uid("arch") and len(uid("incRead"))==4
    assert rv["incReplay"]["status"]=="Read" and uid("incReplay")==uid("incRead")
    assert rv["detail4"]["dimension"]==rv["persist4"]["dimension"]==rv["secFinal"]["dimension"]
    assert abs(rv["detail4"]["actual"]-5000)<.1
    assert all(rv[k]["status"]=="Unchanged" for k in ("editRead11","editRead12"))
    assert all(rv[k]["error"] for k in ("collision","extra","badSection","noGrant","noMode","noTicket","replayFinal","dread2"))
    print(json.dumps({"export_verified":True,"rows_per_delta":log,"native_run":False}))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Eseguire senza -O")
    check(Path(sys.argv[1]))
