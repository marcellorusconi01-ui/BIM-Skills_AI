"""Independent offline checks. Run under Python 3.13+ with -B. No native apps."""
from __future__ import annotations
import argparse, contextlib, hashlib, io, itertools, json, os, platform, runpy, sys, tempfile
from pathlib import Path
from collections import Counter

sys.dont_write_bytecode=True
SOURCE=Path(__file__).resolve().parents[1]
temp=tempfile.TemporaryDirectory()
HERE=Path(temp.name)
S=SOURCE/'skills'
C=S/'bim-core'/'scripts'
A=S/'allplan-modeling'/'scripts'
sys.path[:0]=[str(C),str(A),str(SOURCE)]
import installa,lotto
assert Path(installa.__file__).resolve().is_relative_to(SOURCE)
assert Path(lotto.__file__).resolve().is_relative_to(SOURCE)
INPUT=HERE/("inputs-"+SOURCE.name)
INPUT.mkdir(exist_ok=True)
results=[]
def record(group,case,goal,expected,actual,evidence=None,contract="v3.2"):
    results.append(dict(group=group,case=case,goal=goal,acceptance=contract,
                        expected=expected,observed=actual,evidence=evidence,
                        status="pass" if expected==actual else "fail"))
def cli(path,*args):
    out,err=io.StringIO(),io.StringIO()
    original=sys.argv[:]
    sys.argv=[str(path),*map(str,args)]
    try:
        try:
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
                runpy.run_path(str(path),run_name="__main__")
            code=0
        except SystemExit as exc:code=exc.code
        except Exception as exc:return {"code":"unhandled","detail":str(exc)[:155]}
        try:value=json.loads(out.getvalue())
        except ValueError:value={"unparsable":out.getvalue()[:125]+" "+err.getvalue()[:125]}
        return {"code":code,"detail":value}
    finally:sys.argv=original
def put(name,data):
    p=INPUT/name
    p.write_text(data if isinstance(data,str) else json.dumps(data,ensure_ascii=False),encoding='utf8')
    return p
def hash_tree(folder):
    return {f.relative_to(folder).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in folder.rglob("*") if f.is_file()}

def topo():
    regular="0,0,1\n1,0,1\n0,1,1"
    tests=[
      ("clean",regular,0,{}),
      ("locale_separator","0;0;1\n1;0;1\n0;1;1",2,None),
      ("missing_z",regular+"\n1,2,",2,None),
      ("four_fields",regular+"\n1,2,3,4",2,None),
      ("underscore_ignored","0,0,1\n1_0,0,1\n0,1,1",2,None),
      ("garbage_numeric","0,0,1\n1___,0,1\n0,1,1",2,None),
      ("blank_skipped",regular+"\n\n1,2,0",0,{}),
      ("blank_only_row",regular+"\n,,",2,None),
      ("invalid_nan",regular+"\n1,2,NaN",2,None),
      ("duplicates3",regular+"\n0,0,1\n-0,0,1",1,dict(near=3)),
      ("duplicate_z",regular+"\n0,0,1.05",1,dict(conflict=1)),
      ("exact_threshold",regular+"\n0.006,0.008,1.02",1,dict(near=1)),
      ("negative_bins","-0.002,-0.002,0\n0.002,0.002,1\n1,1,1\n1,0,1",1,dict(conflict=1)),
      ("first_line_header_only","",1,{}),
    ]
    for name,data,code,pairs in tests:
        f=put("point_"+name+".csv","x,y,z\n"+data)
        res=cli(A/"punti.py",f,"--unit","m","--xy","0.01","--z","0.02")
        obs=[res["code"]]
        exp=[code]
        if pairs is not None:
            obs.append(res["detail"].get("pairs"))
            exp.append(pairs)
        record("punti",name,"Codice e conteggi su CSV",exp,obs,res,
               "formato decimale rigido proposto" if name in ("underscore_ignored","garbage_numeric") else "v3.2" if name=="blank_skipped" else "v3.1")
    for h,valid in [("0.009",False),("0.01",False),("0.010001",True)]:
        actual=[]
        for i,perm in enumerate(itertools.permutations(["0,0,0","0.1,0,0",f"0.05,{h},0"])):
            f=put(f"perm_{h}_{i}.csv","x,y,z\n"+"\n".join(perm))
            r=cli(A/"punti.py",f,"--unit","m","--xy","0.01","--z","0.02")
            actual.append((r["code"],r["detail"].get("spread")))
        record("punti","width_"+h,"Sei permutazioni","6/6",f"{actual.count((int(not valid),valid))}/6",actual,"v3.1")

def tin():
    def case(name,pts,tri,probes,code,goal,tol="0.001",unit="meter",contract="v3.1"):
        body='<LandXML xmlns="http://www.landxml.org/schema/LandXML-1.2" version="1.2"><Units><Metric linearUnit="'+unit+'"/></Units><Surfaces><Surface name="T"><Definition surfType="TIN"><Pnts>'
        body+="".join(f'<P id="{i}">{y} {x} {z}</P>' for i,(x,y,z) in enumerate(pts,1))
        body+='</Pnts><Faces>'+"".join(f"<F>{i} {j} {k}</F>" for i,j,k in tri)
        body+='</Faces></Definition></Surface></Surfaces></LandXML>'
        xml=put("tin_"+name+".xml",body)
        csv=put("tin_"+name+".csv","x,y,z\n"+"\n".join(",".join(map(str,p)) for p in probes))
        r=cli(C/"tin.py",xml,csv,"--unit",unit,"--tol",tol)
        record("tin",name,goal,code,r["code"],r,contract)
    # Midpoint is exactly on edge AB in base-ten coordinates. Do not generate fixtures via floats.
    for prefix,X,Y in (("relative",0,0),("UTM",500000,4500000)):
        pts=[(X,Y,0),(f"{X}.2",f"{Y}.2",2),(X,f"{Y}.2",0)]
        p=(f"{X}.1",f"{Y}.1",1)
        for t in [(1,2,3),(3,2,1)]:
            case(f"{prefix}_edge_{t[0]}",pts,[t],[p],0,"Inclusione del punto medio sul lato AB")
    # Exactly one valid Z at a shared edge even when a triangle is ill-conditioned.
    pts=[(500000,4500000,100),(500010,4500010,110),(500020,"4500020.00001",120)]
    case("skinny_edge",pts,[(1,2,3)],[("500012.5","4500012.500005",112.5)],0,
         "Punto interno esatto a pesi 1/4, 1/4, 1/2 su triangolo sottile")
    case("skinny_external",pts,[(1,2,3)],[("500012.5","4500012.5",112.5)],1,
         "Punto oltre lo spigolo AB, esterno di pochi micrometri")
    case("degenerate",[(0,0,0),(1,1,1),(2,2,2)],[(1,2,3)],[(1,1,1)],2,"Triangolo collineare")
    case("true_multi",[(0,0,1),(4,0,1),(0,4,1),(1,1,3),(3,1,3),(1,3,3)],
         [(1,2,3),(4,5,6)],[(1.25,1.25,1)],2,"Due quote reali sullo stesso campione",tol="4")
    case("sliver_overlap",[(0,0,0),(1000,0,0),(0,1000,0),(0,-100,100)],
         [(1,2,3),(2,1,4)],[(1,"0.000000005",0)],0,
         "Un punto 5 nm sopra il bordo non appartiene alla faccia sottostante",contract="v3.2")
    case("just_outside",[(0,0,0),(1000,0,0),(0,1000,0)],[(1,2,3)],[(1,"-0.00000005",0)],1,
         "Un punto esattamente all'esterno di 50 nm non è sul lato",contract="v3.2")
    case("tol_decimal",[(0,0,"100.1"),(2,0,"100.1"),(0,2,"100.1")],[(1,2,3)],[(1,1,"100.11")],0,
         "Scarto esatto di un centimetro pari alla soglia",tol="0.01")
    case("numeric_underscore",[(0,0,0),(2,0,0),(0,2,0)],[(1,2,3)],[("1___",1,0)],2,
         "Dato non decimale in CSV",contract="formato decimale rigido proposto")


    case("UTM_collinear",[(500000,4500000,100),("500000.1","4500000.1",101),("500000.2","4500000.2",102)],
         [(1,2,3)],[(500000,4500000,100)],2,"Tre vertici esattamente allineati in coordinate proiettate")
    case("shared_edge_UTM",[(500000,4500000,0),("500000.2","4500000.2",2),(500000,"4500000.2",0),("500000.2",4500000,2)],
         [(1,2,3),(2,1,4)],[("500000.1","4500000.1",1)],0,"Due facce esattamente adiacenti con diagonale UTM",tol="0")
    case("on_edge_skinny",pts,[(1,2,3)],[(500010,"4500010.000005",110)],0,
         "Punto medio del lato maggiore di una faccia sottile")
    simple=[(0,0,100),(30,0,130),(0,60,220)]
    case("north_east",simple,[(1,2,3)],[(6,12,130)],0,"x+2y+100 per coordinate Nord,Est in LandXML")
    case("missing_vertex",simple,[(1,2,4)],[(6,12,130)],2,"Vertice inesistente")
    case("repeated_face",simple,[(1,2,3),(3,2,1)],[(6,12,130)],2,"Rifiuta facce ripetute con sequenza opposta")
    case("third_face",simple+[(0,-60,30),(10,32,1)],[(1,2,3),(1,2,4),(1,2,5)],[(6,12,130)],2,"Tre facce su un lato")
    case("repeated_xy",simple+[(0,0,130)],[(1,2,3)],[(6,12,130)],2,"Doppia Z dichiarata nel TIN")
    case("mixed",simple,[(1,2,3)],[(6,12,131),(6,12,128),(40,50,1000)],1,"Controlli misti dentro/fuori dominio")
    metrics=results[-1]["evidence"]["detail"]
    kept=["outside","failed","checks","max_abs","mae"]
    record("tin","mixed_metrics","Esterni esclusi da media e massimo, segno rilevato meno interpolato",
           [1,2,3,2,1.5,1,-2,None],[metrics.get(k) for k in kept]+[p.get("dz") for p in metrics.get("sample",[])],metrics,"v3.1")

def exhaustive_clouds():
    import random
    rng=random.Random(92052)
    mismatches=[]
    # Distances in mm, direct pair enumeration and all possible line directions between pairs.
    # Convex hull and rotating calipers play no role in this independent oracle.
    n=72
    for i in range(n):
        X,Y=(500000000,4500000000) if i%2 else (0,0)
        cloud=[(X+rng.randint(-20,20),Y+rng.randint(-12,10),rng.randint(-30,30)) for _ in range(10)]
        if i%3==0:
            cloud=[(x,Y+2*(x-X)+rng.randint(-6,6),z) for x,y,z in cloud]
        if i%4==0:cloud.append(cloud[0])
        if i%5==0:cloud.append((*cloud[-1][:2],cloud[-1][2]+21))
        pairs=Counter()
        xy=sorted(set((x,y) for x,y,_ in cloud))
        spread=len(xy)>=3
        for (x,y,z),(u,v,w) in itertools.combinations(cloud,2):
            if (u-x)**2+(v-y)**2<=100:
                pairs["near" if abs(w-z)<=20 else "conflict"]+=1
        for (x,y),(u,v) in itertools.combinations(xy,2):
            ds=[(u-x)*(b-y)-(v-y)*(a-x) for a,b in xy]
            if (max(ds)-min(ds))**2<=100*((u-x)**2+(v-y)**2):
                spread=False
                break
        f=put("check-cloud.csv","x,y,z\n"+"\n".join(",".join(map(str,p)) for p in cloud))
        r=cli(A/"punti.py",f,"--unit","mm","--xy","10","--z","20")
        actual=[r["code"],r["detail"].get("spread"),r["detail"].get("pairs")]
        exp=[int(bool(pairs) or not spread),spread,dict(pairs)]
        if actual!=exp:mismatches.append(dict(cloud=cloud,observed=actual,expected=exp))
    record("punti","oracle","Confronto esatto per 72 rilievi locali e proiettati con duplicati e quasi allineamenti",n,n-len(mismatches),mismatches[:3],"v3.1")


def lots():
    wall=["W",1150,900,0,5850,1100,2500]
    door=["D","door","W",1250,0,900,2100]
    frame=dict(x=[1000,6000],y=[1000,5000],base=0,top=3000,slab=200)
    empty=dict(unit="mm",frame=None,walls=[],openings=[],terrain=[])
    for host in ["allplan","revit"]:
        def execute(key,plan):
            f=put("lotto_"+host+"_"+key+".json",plan)
            try:return lotto.expand(lotto.read_json(f),host),None
            except Exception as e:return [],type(e).__name__+": "+str(e)[:90]
        def case(name,plan,goal,valid=False,contract="v3.1"):
            rows,exc=execute(name,plan)
            outcome="ok" if exc is None else "rejected" if exc.startswith("ValueError:") else "exception"
            record("lotto",host+"_"+name,goal,"ok" if valid else "rejected",outcome,exc,contract)
            return rows
        ap=host=="allplan"
        f=frame | (dict(side=300,depth=500) if ap else dict(pad=1200,thick=500))
        legacy_frame=dict(f)
        if not ap and SOURCE.name!="base":f=f|dict(sections=[300,300,300,500])
        complete=empty|dict(frame=f,walls=[wall],openings=[door])
        original=case("complete",complete,"Telaio 2x2 con muro a filo ed una porta",True)
        count=dict(column=4,beam=2,slab=1,wall=1,door=1)
        if not ap:count["footing"]=4
        record("lotto",host+"_counts","Conteggi indipendenti",count,dict(Counter(r["kind"] for r in original)),contract="v3.1")
        record("lotto",host+"_opening","Vano a pieno spessore",[[[1250,900,0,2150,1100,2100],"W"]],
               [[r["box"],r.get("parent")] for r in original if r["kind"]=="door"],contract="v3.1")
        case("bad_bool",complete|dict(frame=f|dict(base=False)),"Booleano al posto di un millimetro")
        case("bad_null",complete|dict(frame=f|dict(base=None)),"Nullo al posto di un millimetro")
        case("bad_wall",empty|dict(walls=[wall,["W2",2000,980,0,3000,1180,200]]),"Sovrapposizione pareti")
        case("bad_host",complete|dict(openings=[door[:2]+["W2"]+door[3:]]),"Host mancante")
        case("bad_insert",complete|dict(openings=[door,["F","window","W",1750,950,900,1200]]),"Finestra sovrapposta alla porta")
        case("bad_duplicate_id",complete|dict(openings=[["W"]+door[1:]]),"ID parete riutilizzato per porta")
        case("duplicate_grid",complete|dict(frame=f|dict(x=[1000,1000,6000])),"Assi duplicati")
        case("bad_host_type",complete|dict(openings=[door[:2]+[[]]+door[3:]]),"Host non stringa deve produrre ValueError controllato",contract="contratto errori proposto")
        case("piercing",empty|dict(frame=f,walls=[["W",500,900,0,3000,1100,2200]]),
             "L'asse del pilastro (1000,1000) attraversa il muro",contract="v3.1" if ap else "controllo asse Revit proposto, solidi ignoti")
        def column_map(rows):
            return {str(((r["box"][0]+r["box"][3])//2,(r["box"][1]+r["box"][4])//2)):r["id"]
                    for r in rows if r["kind"]=="column"}
        old=column_map(original)
        if len(old)!=4:old={'invalid':False}
        for t,axes in (("insert",[-4000,1000,6000]),("reverse",[6000,1000])):
            new,exc=execute(t,complete|dict(frame=f|dict(x=axes)))
            other=column_map(new)
            record("lotto",host+"_"+t,"Corrispondenza asse fisico e ID del pilastro su maglia trasformata",
                   old,{k:other.get(k) for k in old},exc or other,
                   "assi non crescenti, estensione proposta" if t=="reverse" else "v3.2")
        # Distinguish prerequisites from actual geometric checks in the v3.2 schema.
        if not ap:
            case("missing_sections",empty|dict(frame=legacy_frame,walls=[wall]),"Senza profili, impossibile escludere l'interferenza",False,"v3.2")
        case("reserved_wall",empty|dict(walls=[["B0_0"]+wall[1:]]),"ID riservato usato da parete",False,"v3.2")
        case("reserved_opening",empty|dict(walls=[wall],openings=[["S1"]+door[1:]]),"ID di solaio usato da un vano",False,"v3.2")
        ys=empty|dict(walls=[["WY",900,1150,0,1100,5850,2500]],openings=[["F","window","WY",1250,825,1100,1200]])
        yrows,exc=execute("Y_window",ys)
        record("lotto",host+"_Y_window","Finestra su parete Y, z davanzale e profondità",
               [[[900,1250,825,1100,2350,2025],"WY"]],
               [[r["box"],r.get("parent")] for r in yrows if r["kind"]=="window"],exc)
        v32frame=frame | (dict(side=300,depth=500) if ap else dict(sections=[300,300,300,500]))
        for direction in ("X","Y","XY"):
            geom,exc=execute("direction_"+direction,empty|dict(frame=v32frame|dict(direction=direction)))
            beams=[r for r in geom if r["kind"]=="beam"]
            cols=[r for r in geom if r["kind"]=="column"]
            pads=[r for r in geom if r["kind"]=="footing"]
            lengths=[]
            for r in beams:
                x,y,z,u,v,w=r["box"]
                lengths.append((r.get("axis"),max(u-x,v-y)))
            expected=[]
            if "X" in direction:expected+=[("X",5300 if ap else 5000)]*2
            if "Y" in direction:expected+=[("Y",3700 if ap and direction=="XY" else 4300 if ap else 4000)]*2
            record("lotto",host+"_direction_"+direction,"Telaio 2x2 privo di plinti, numero e lunghezza travi",
                   [4,0,sorted(expected)],[len(cols),len(pads),sorted(lengths)],exc)
        if not ap:
            for direction,x,y in (("X",[0,4000],[0,800]),("Y",[0,800],[0,4000])):
                near=v32frame|dict(x=x,y=y,direction=direction,sections=[300,300,1000,600])
                case("parallel_"+direction,empty|dict(frame=near),"Ingombri di due travi parallele sovrapposti di 200 mm",False,"v3.2")
            case("beam_touch",empty|dict(frame=v32frame,walls=[wall]),"Contatto con le sezioni, senza compenetrazione",True,"v3.2")
            case("beam_overlap",empty|dict(frame=v32frame,walls=[wall[:-1]+[2501]]),"Sormonto di 1 mm con l'intradosso della trave",False,"v3.2")
            case("column_overlap",empty|dict(frame=v32frame,walls=[["W",1149]+wall[2:]]),"Sormonto di 1 mm con il pilastro",False,"v3.2")


        if ap:
            terrain=[[0,0,0],[1000,0,50],[1000,1000,90],[0,1000,125]]
            def pointmap(name,pts):
                rows,e=execute(name,empty|dict(terrain=pts))
                return {str(r["box"][:2]):r["id"] for r in rows},e
            old,_=pointmap("pts",terrain)
            if len(old)!=4:old={"invalid":False}
            for key,vals in (("reverse_pts",terrain[::-1]),("move_z",[[0,0,50],*terrain[1:]])):
                ids,err=pointmap(key,vals)
                record("lotto",host+"_"+key,"Identificatori del terreno per XY",old,ids,err)
            case("duplicate_pts",empty|dict(terrain=terrain+[[0,0,200]]),"Due quote per stessa XY")

def installer():
    expected={n:hash_tree(S/n) for n in ("bim-core","revit-modeling","allplan-modeling")}
    def attempt(home,dry=False):
        with contextlib.redirect_stdout(io.StringIO()):
            try:installa.install(home,dry);return None
            except Exception as e:return dict(type=type(e).__name__,winerror=getattr(e,'winerror',None))
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        home=Path(name)
        target=home/".agents"/"skills"
        def hashes():return {n:hash_tree(target/n) for n in expected}
        def populate():
            for n in expected:
                (target/n).mkdir(parents=True,exist_ok=True)
                (target/n/"SKILL.md").write_bytes(("old:"+n).encode())
        err=attempt(home,True)
        record("install","dry_absent","Dry run senza alcun effetto",True,not err and not list(home.iterdir()),err,"v3.1")
        populate()
        before=hashes()
        err=attempt(home,True)
        record("install","dry_existing","Nessuna variazione al contenuto",True,not err and before==hashes(),err,"v3.1")
        err=attempt(home)
        record("install","all_copied","Confronto SHA256 file per file sulla copia locale",True,not err and expected==hashes(),err,"v3.1")
        tree=hash_tree(home)
        err=attempt(home)
        record("install","idempotent","Nessuna differenza a una seconda installazione",True,not err and tree==hash_tree(home),err,"v3.1")
        skill=target/"bim-core"/"SKILL.md"
        st=skill.stat()
        skill.write_bytes(b'X'+skill.read_bytes()[1:])
        assert hashes()!=expected
        os.utime(skill,ns=(st.st_atime_ns,st.st_mtime_ns))
        err=attempt(home)
        record("install","same_timestamp","Corregge il contenuto alterato con stessa lunghezza e data nella stessa sessione Python",
               True,not err and expected==hashes(),err,"robustezza nello stesso processo")
    if os.name!="nt":return
    for locked in ("revit-modeling","allplan-modeling"):
        with tempfile.TemporaryDirectory(dir=HERE) as name:
            home=Path(name)
            target=home/".agents"/"skills"
            populate()
            before=hashes()
            with (target/locked/"SKILL.md").open() as handle:
                err=attempt(home)
                changes=hashes()
            versions={n:"old" if changes[n]==before[n] else "new" if changes[n]==expected[n] else "partial" for n in expected}
            record("install","lock_"+locked,"Dopo un errore le tre skill mantengono la stessa versione",
                   True,(bool(err) and before==changes) or (not err and changes==expected),dict(exception=err,version=versions))
            err=attempt(home)
            record("install","retry_"+locked,"Dopo lo sblocco installazione ripetibile",True,not err and hashes()==expected,err,"v3.1")


def diff():
    initial={"key":"K","class":"Wall","z":1,"id":"W","angle":359}
    plan={"frame":"A","unit":"mm","tol":{"z":0,"angle":2},"rows":[initial]}
    found={"frame":"A","unit":"mm","rows":[initial]}
    tests=[
        ("same",plan,found,0),("cyclic",plan,found|dict(rows=[initial|dict(angle=1)]),0),
        ("exceeds",plan,found|dict(rows=[initial|dict(angle=2)]),1),
        ("frame",plan,found|dict(frame="B"),2),("unit",plan,found|dict(unit="m"),2),
        ("bool",plan,found|dict(rows=[initial|dict(z=True)]),2),
        ("null",plan,found|dict(rows=[initial|dict(z=None)]),2),
        ("bool_tol",plan|dict(tol=dict(z=False,angle=2)),found,2),
        ("absent",plan,found|dict(rows=[]),1),
        ("id_reuse",plan,found|dict(rows=[initial,initial|dict(key="Q")]),2),
    ]
    for name,p,q,code in tests:
        r=cli(C/"delta.py",put("expected_"+name+".json",p),put("found_"+name+".json",q))
        record("delta",name,"Codice di confronto",code,r["code"],r,"v3.1")

if __name__=="__main__":
    before=hash_tree(SOURCE/"skills")
    topo();exhaustive_clouds();tin();lots();installer();diff()
    assert before==hash_tree(SOURCE/"skills"),"snapshot non integro"
    summary={g:dict(Counter(r["status"] for r in results if r["group"]==g)) for g in sorted(set(r["group"] for r in results))}
    by_scope={g:dict(Counter(r["status"] for r in results if r["acceptance"]==g)) for g in sorted(set(r["acceptance"] for r in results))}
    meta=dict(source=SOURCE.name,tag="bim-windows-v3.1" if SOURCE.name=="base" else None,
              python=platform.python_version(),os=platform.system(),total=len(results),offline=True,
              sha256_tree=hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),
              revit_sections=None if SOURCE.name=="base" else [300,300,300,500],
              description="CLI via runpy, API pubbliche installa.install e lotto.read_json/expand. Solo cartelle temporanee locali. Nessuna prova nativa, Sonnet o di sicurezza.")
    report=dict(info=meta,results=summary,acceptance=by_scope,checks=results)
    path=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"results.json"
    path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(summary,by_scope)
    for r in results:
        if r["status"]!="pass":
            print(r["group"],r["case"],r["observed"],r["evidence"])
    sys.exit(1 if any(r["status"]!="pass" for r in results) else 0)
