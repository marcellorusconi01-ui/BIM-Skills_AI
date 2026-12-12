"""Offline suite. Python 3.10+ stdlib, optional IfcOpenShell. No application or MCP."""
from pathlib import Path
import tempfile
import json
import hashlib
import unittest
import subprocess
import sys
import re
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
CORE = SKILLS / "bim-core" / "scripts"
sys.path[:0]=[str(ROOT),str(CORE),str(SKILLS/"allplan-modeling/scripts")]
sys.dont_write_bytecode = True
import installa


class Suite(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)

    def put(self, name, data):
        p = self.temp / name
        p.write_text(data if isinstance(data,str) else json.dumps(data),encoding="utf-8")
        return p

    def cli(self, script, expected, *args):
        p = subprocess.run([sys.executable,"-B",str(script),*map(str,args)],
                           capture_output=True,text=True,timeout=40,cwd=self.temp)
        self.assertEqual(p.returncode,expected,p.stdout+p.stderr)
        return json.loads(p.stdout)

    def delta(self, rows, status=0, frame="A", unit="m"):
        plan = dict(frame="A",unit="m",tol={"angle":2,"z":0.002},
                    rows=[dict(key="P",angle=359,z=5,id="51",**{"class":"Beam"})])
        got = dict(frame=frame,unit=unit,rows=rows)
        return self.cli(CORE/"delta.py",status,self.put("a.json",plan),self.put("b.json",got))

    def test_delta_metadati(self):
        row={"key":"P","angle":1,"z":5.002,"id":"51","class":"Beam"}
        for k,v in (("structural",True),("comment",None),("mark","")):
            self.assertEqual(self.delta([row|{k:v}])["counts"],{"equal":1})
        for v in (None,True,""):
            self.delta([row|{"z":v}],2)
        plan={"unit":"mm","frame":"A","tol":{},"rows":[{"key":"a","b":True,"c":None,"s":""}]}
        p=self.put("m.json",plan)
        for override in ({"b":1},{"c":"x"},{"s":None},{"b":False},{}):
            actual=dict(plan["rows"][0],**override)
            if not override:
                del actual["c"]
            self.cli(CORE/"delta.py",1,p,self.put("r.json",{"frame":"A","unit":"mm","rows":[actual]}))

    def test_duplicati_esatti(self):
        path=SKILLS/"allplan-modeling/scripts/punti.py"
        def check(data):
            return self.cli(path,1,self.put("xy.csv","x,y,z\n"+data),"--unit","m","--xy",".01","--z",".02")
        same=check("1,1,1\n"*4000)
        self.assertEqual(same["pairs"],{"near":7998000})
        self.assertEqual(len(same["sample"]),8)
        mix=check("0,0,0\n0,0,1\n0,0,0\n0.01,0,0\n")
        self.assertEqual(mix["pairs"],{"near":3,"conflict":3})
        self.assertEqual(mix["sample"][-3:],[[2,5,"near"],[3,5,"conflict"],[4,5,"near"]])
        # Conta operazioni esatte invece di imporre una soglia di tempo dipendente dal PC.
        import punti,io,contextlib
        from types import SimpleNamespace
        from unittest.mock import patch
        def cost(n):
            args=SimpleNamespace(file=self.put("dup.csv","x,y,z\n"+"1,1,1\n"*n),
                                 xy=".01",z=".02",unit="m")
            sub=punti.Fraction.__sub__
            count=0
            def counted(a,b):
                nonlocal count
                count+=1
                return sub(a,b)
            with patch.object(punti.Fraction,"__sub__",counted),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(punti.run(args),1)
            return count
        self.assertLessEqual(cost(128),6*cost(32))

    def test_soglie(self):
        row={"key":"P","angle":1,"z":5.002,"id":"51","class":"Beam"}
        self.assertEqual(self.delta([row])["counts"],{"equal":1})
        for change in ({"class":"Column"},{"z":5.00201},{"angle":1.0001}):
            self.assertEqual(self.delta([row|change],1)["counts"],{"changed":1})
        self.assertEqual(self.delta([{"key":"B","id":"52"}],1)["counts"],{"extra":1,"missing":1})
        self.delta([row,row],2)
        self.delta([row,row|{"key":"Q"}],2)
        self.delta([row],2,unit="mm")
        self.delta([row],2,frame="B")
        self.delta([row|{"z":float("nan")}],2)

    def test_rilievo(self):
        path=SKILLS/"allplan-modeling/scripts/punti.py"
        def check(data,status):
            return self.cli(path,status,self.put("xy.csv","x,y,z\n"+data),"--unit","m","--xy",".01","--z",".02")
        base="-1,0,1\n0,0,2\n0,1,2\n"
        self.assertTrue(check(base,0)["spread"])
        self.assertEqual(check(base+"-0.01,0,2.02\n",1)["pairs"],{"near":1})
        self.assertEqual(check(base+"-0.001,0,3\n",1)["pairs"],{"conflict":1})
        self.assertFalse(check("0,0,1\n0,1,2\n0,2,4",1)["spread"])
        check("0,0,NaN",2)

    def test_permutazioni_xy(self):
        from itertools import permutations
        path=SKILLS/"allplan-modeling/scripts/punti.py"
        for h,valid in [("0.009",False),("0.01",False),("0.010001",True)]:
            for rows in permutations(["0,0,0","0.1,0,0",f"0.05,{h},0"]):
                result=self.cli(path,int(not valid),self.put("p.csv","x,y,z\n"+"\n".join(rows)),
                                "--unit","m","--xy",".01","--z",".02")
                self.assertEqual((result["spread"],result["pairs"]),(valid,{}))

    def test_spessore_con_oracolo(self):
        import runpy, random
        from itertools import combinations
        check=runpy.run_path(str(SKILLS/"allplan-modeling/scripts/punti.py"))["spread_xy"]
        rng=random.Random(310)
        for _ in range(400):
            pts=[(rng.randrange(-5,6),rng.randrange(-5,6)) for _ in range(rng.randrange(15))]
            tol=rng.randint(1,8)
            # Exhaust all supporting lines on small integer sets, independent of the hull.
            expected=False
            for (x,y),(a,b) in combinations(set(pts),2):
                vals=[(u-x)*(b-y)-(v-y)*(a-x) for u,v in pts]
                if min(vals)<0<max(vals):
                    continue
                if (max(vals)-min(vals))**2<=tol**2*((b-y)**2+(a-x)**2):
                    expected=False
                    break
                expected=True
            self.assertEqual(check(pts,tol),expected,(pts,tol))

    def test_tin_utm(self):
        from tin import read_tin,height,triple
        def face(a,b,c):
            xml='<LandXML xmlns="http://www.landxml.org/schema/LandXML-1.2" version="1.2">' \
                '<Units><Metric linearUnit="meter"/></Units><Surfaces><Surface><Definition surfType="TIN">' \
                f'<Pnts><P id="1">{a}</P><P id="2">{b}</P><P id="3">{c}</P></Pnts>' \
                '<Faces><F>1 2 3</F></Faces></Definition></Surface></Surfaces></LandXML>'
            return read_tin(self.put("t.xml",xml),None,"meter")[1]
        f=face("4500000 500000 0","4500000.2 500000.2 2","4500000.2 500000 0")
        a,b,z=triple("500000.1 4500000.1 1".split())
        self.assertEqual(height(f,a,b),z)
        self.assertIsNone(height(f,a,b-1/10**6))
        thin=face("0 0 0","1 1 1","2.00000000000000000001 2 2")
        a,b,z=triple("1 1 1".split())
        self.assertEqual(height(thin,a,b),z)
        with self.assertRaises(ValueError):
            height(thin+face("0 0 0","2 0 2","0 2 0.0000000000001"),a,b)

    def test_chiavi(self):
        expand,p=self.schema()
        a=expand(p,"allplan")
        b=expand(dict(p,frame=dict(p["frame"],x=[6000,1000,-4000])),"allplan")
        for r in a:
            if r["kind"]=="column":
                self.assertIn(r,b)
        plan=dict(p,frame=None,walls=[],terrain=[[1,2,3],[2,1,1]])
        self.assertEqual(expand(plan,"allplan"),expand(dict(plan,terrain=plan["terrain"][::-1]),"allplan"))
        for bad in (None,False,True):
            with self.assertRaises(ValueError):
                expand(dict(plan,terrain=[[1,bad,3]]),"allplan")
        with self.assertRaises(ValueError):
            expand(dict(plan,terrain=[[1,2,3],[1,2,4]]),"allplan")

    def test_tin(self):
        xml = '<LandXML xmlns="http://www.landxml.org/schema/LandXML-1.2" version="1.2">' \
              '<Units><Metric linearUnit="meter"/></Units><Surfaces><Surface name="T"><Definition surfType="TIN">' \
              '<Pnts><P id="1">0 0 0</P><P id="2">0 2 4</P><P id="3">2 0 2</P><P id="4">2 2 6</P></Pnts>' \
              '<Faces><F>1 2 3</F><F>2 3 4</F></Faces></Definition></Surface></Surfaces></LandXML>'
        def check(x, csv, status):
            return self.cli(CORE/"tin.py",status,self.put("tin.xml",x),self.put("p.csv","x,y,z\n"+csv),
                            "--unit","meter","--tol","0.01")
        extra=xml.replace("</Pnts>",'<P id="5">-1 0 0</P></Pnts>').replace("</Faces>","<F>2 3 5</F></Faces>")
        self.assertIn("due facce",check(extra,"1,1,3",2)["error"])
        result=check(xml,"1,0,2\n1,1,3\n1.5,1.5,4.5",0)
        self.assertEqual((result["triangles"],result["max_abs"]),(2,0))
        result=check(xml,"1,1,3.1\n10,10,0",1)
        self.assertEqual((result["outside"],result["failed"]),(1,1))
        for bad in ["2 3 8","1 2 3","1 1 4"]:
            check(xml.replace("2 3 4",bad),"1,1,3",2)
        check(xml.replace("meter","foot"),"1,1,3",2)
        check(xml.replace("2 2 6","2 2 7").replace("2 3 4","1 2 4"),"1,0.5,2.5",2)

    @unittest.skipUnless(importlib.util.find_spec("ifcopenshell"),"IfcOpenShell non disponibile")
    def test_ifc(self):
        import ifcopenshell as ifc
        m=ifc.file(schema="IFC4")
        unit=m.createIfcSIUnit(None,"LENGTHUNIT","MILLI","METRE")
        project=m.create_entity("IfcProject", GlobalId=ifc.guid.new(),UnitsInContext=m.createIfcUnitAssignment([unit]))
        slab=m.create_entity("IfcSlab", GlobalId=ifc.guid.new())
        p=self.temp/"probe.ifc"
        m.write(str(p))
        def check(rc,*args):
            return self.cli(CORE/"ifc_check.py",rc,p,"IFC4",*args)
        self.assertEqual(check(0,"IfcSlab=1","metres_per_unit=.001")["bad_guid"],0)
        self.assertIn("IfcSlab",check(1,"IfcSlab=2")["errors"])
        self.assertIn("metres_per_unit",check(1,"metres_per_unit=1")["errors"])
        check(2,"IfcSlab=1","IfcSlab=2")
        slab.GlobalId=project.GlobalId
        m.write(str(p))
        self.assertEqual(check(1)["bad_guid"],1)
        slab.GlobalId=ifc.guid.new()
        m.remove(project)
        m.write(str(p))
        self.assertIn("project",check(1)["errors"])

    def test_riferimenti(self):
        files={p.resolve() for p in SKILLS.rglob("*") if p.is_file()}
        roots=[SKILLS/n/"SKILL.md" for n in installa.NAMES]
        pending=roots[:]
        visited=set()
        while pending:
            f=pending.pop().resolve()
            self.assertIn(f,files)
            if f in visited:continue
            visited.add(f)
            if f.suffix==".md":
                for ref in re.findall(r"\]\(([^)]+)\)",f.read_text(encoding="utf-8")):
                    if not ref.startswith("https://"):
                        pending.append(f.parent/ref.split("#")[0])
        self.assertEqual({p for p in files if p.suffix in {".md",".cs",".py"}},visited)

    def test_inventario(self):
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        import runpy
        read = runpy.run_path(str(SKILLS/"allplan-modeling/scripts/inventario.py"))["inventario"]
        scope = {1:3}
        state = NS(ActiveForeground=3, ActiveBackground=2)
        class Files:
            @staticmethod
            def GetActiveFileNumber():
                return 1
            def GetFileState(self):
                return list(scope.items())
        current = self.temp/"test.prj"
        current.mkdir()
        ndw = current/"tb000001.ndw"
        context = NS(GetInputViewDocument=lambda:object())
        settings = NS(AllplanPaths=NS(GetCurPrjPath=lambda:str(current)))
        item = NS(GetElementAdapterType=lambda:NS(GetTypeName=lambda:"Wall"))
        service = NS(SelectAllElements=lambda doc:[item])
        base = NS(DrawingFileLoadState=state,DrawingFileService=Files,ElementsSelectService=service)
        with patch.dict(sys.modules,{"NemAll_Python_AllplanSettings":settings,
                                     "NemAll_Python_BaseElements":base}):
            with self.assertRaises(RuntimeError):
                read(context,current,1)
            ndw.touch()
            for native_path in (False,True):
                if native_path:
                    Files.GetFullDrawingFileName = staticmethod(lambda n:str(ndw))
                scope.clear()
                scope[1]=3
                self.assertEqual(read(context,current,1)["counts"],{"Wall":1})
                for args in [(self.temp,1,[]),(current,2,[]),(current,1,[2])]:
                    with self.assertRaises(RuntimeError):
                        read(context,*args)
                scope[2]=2
                self.assertEqual(read(context,current,1,[2])["backgrounds"],[2])
                with self.assertRaises(ValueError):
                    read(context,current,1,[1])
                def changed(doc):
                    scope[2]=-1
                    return [item]
                with patch.object(service,"SelectAllElements",changed):
                    with self.assertRaises(RuntimeError):
                        read(context,current,1,[2])

    def schema(self):
        sys.path.insert(0,str(CORE))
        from lotto import expand
        return expand,dict(unit="mm",frame=dict(x=[1000,6000],y=[1000,5000],
            base=0,top=3000,slab=200,side=300,depth=500),walls=[["W",1150,900,0,5850,1100,2500]],
            openings=[],terrain=[])

    def test_telaio(self):
        expand,p=self.schema()
        a=expand(p,"allplan")
        self.assertEqual(len(a),8)
        self.assertEqual(a[0]["box"],[850,850,0,1150,1150,2500])
        self.assertEqual(a[1]["box"],[850,850,2500,6150,1150,3000])
        f=dict(x=[100000,105000,109000],y=[100000,104000],
               pad=1400,thick=500,base=0,top=4000,slab=150)
        b=expand(dict(p,frame=f,walls=[]),"revit")
        self.assertEqual(len(b),17)
        self.assertEqual(len({e["id"] for e in b}),17)
        self.assertEqual(b[0]["box"][2],-500)
        self.assertEqual(b[-1]["box"][-1],4150)

    def test_vano_sotto_base(self):
        expand,p=self.schema()
        plan=dict(p,frame=None,walls=[["W",1150,900,400,5850,1100,2900]])
        for z in (400,399):
            q=dict(plan,openings=[["F","window","W",2000,z,900,1200]])
            if z==400:
                self.assertEqual(expand(q,"allplan")[-1]["box"][2],z)
            else:
                with self.assertRaises(ValueError):
                    expand(q,"allplan")

    def test_rifiuti(self):
        expand,p=self.schema()
        from lotto import read_json
        with self.assertRaises(ValueError):
            read_json(self.put("dup.json",'{"x":1,"x":2}'))
        for mod in (dict(unit="m"),dict(unit="cm"),dict(code="x"),dict(walls=p["walls"]*2),
                    dict(walls=[["B0_0",1150,900,0,5850,1100,2500]]),
                    dict(walls=[["W",900,900,0,6100,1000,2500]]),
                    dict(terrain=[[0,0,0],[0,0,20]]),dict(terrain=[[0,0,True]]),
                    dict(terrain=[[0,0,float("nan")]]),dict(terrain=[[0,0,10**9]]),
                    dict(openings=[["F","window","X",1300,900,900,1100]]),
                    dict(openings=[["F","door","W",1300,900,900,1100]]),
                    dict(openings=[["F","window","W",5500,900,900,1100]]),
                    dict(openings=[["D","door","W",1500,0,900,2100],["F","window","W",1600,900,900,1100]])):
            with self.subTest(mod=mod),self.assertRaises(ValueError):
                expand(dict(p,**mod),"allplan")
        for height in (500,599):
            with self.assertRaises(ValueError):
                expand(dict(p,walls=[],frame=dict(p["frame"],top=height)),"allplan")
        self.assertEqual(len(expand(dict(p,walls=[],frame=dict(p["frame"],top=600)),"allplan")),7)
        for mod in (dict(x=[0,0]),dict(top=500),dict(slab=-1),dict(side=501),dict(z=5)):
            with self.assertRaises(ValueError):
                expand(dict(p,frame=dict(p["frame"],**mod)),"allplan")

    def grant(self,run):
        import time
        info=json.loads(subprocess.run(run+["--inspect"],check=True,capture_output=True,
                                        encoding="utf8",timeout=10).stdout)
        key=info["sha256"]
        self.put(".bim32-"+key+".json",dict(approved=True,until=int(time.time())+600,sha256=key))

    def prepara(self):
        _,data=self.schema()
        src=self.put("plan.json",data)
        proj=self.temp/"qa.prj"
        proj.mkdir()
        (proj/"tb000001.ndw").touch()
        session=self.temp/"mcp"
        bridge=SKILLS/"allplan-modeling/scripts/ponte.py"
        cmd=[sys.executable,"-B",str(bridge)]
        run=cmd+["prepare",str(session),str(src),str(proj),"2024","1","2","--copy"]
        self.assertNotEqual(subprocess.run(run,capture_output=True,timeout=10).returncode,0)
        self.grant(run)
        subprocess.run(run,check=True,capture_output=True,timeout=10)
        compile(next(session.glob("*.py")).read_text("utf8"),"part.py","exec")
        self.assertEqual(subprocess.run(run,capture_output=True,timeout=10).returncode,1)
        return cmd+["serve",str(session),"--timeout","1"],session

    def tool(self,cmd,name,**args):
        msg=dict(id=1,jsonrpc="2.0",method="tools/call",params=dict(name=name,arguments=args))
        res=subprocess.run(cmd,input=json.dumps(msg)+"\n",capture_output=True,encoding="utf8",timeout=8,check=True)
        return json.loads(json.loads(res.stdout)["result"]["content"][0]["text"])

    def submit(self,cmd):
        pre=self.tool(cmd,"preview")
        return self.tool(cmd,"submit",sha256=pre["sha256"],ticket=pre["ticket"])

    def test_rischio_lettura(self):
        cmd,session=self.prepara()
        rpc=json.dumps(dict(id=1,jsonrpc="2.0",method="tools/list"))+"\n"
        ans=subprocess.run(cmd,input=rpc,capture_output=True,encoding="utf8",check=True)
        tools=json.loads(ans.stdout)["result"]["tools"]
        self.assertFalse(next(t for t in tools if t["name"]=="read")["annotations"]["readOnlyHint"])
        (session/"busy").write_text("b"*32)
        self.assertIn("b"*32,self.tool(cmd,"read")["error"])
        self.assertTrue((session/"busy").exists())

    def test_stdio(self):
        import time
        from lotto import read_json,digest
        cmd,session=self.prepara()
        key=digest(read_json(session/"config.json"))
        for name,args in [("submit",dict(sha256=key)),("exec",{}),("read",dict(project="X")),
                          ("preview",dict(details=1)),("status",dict(nonce="../"))]:
            self.assertIn("error",self.tool(cmd,name,**args))
        p=self.tool(cmd,"preview")
        self.assertEqual(p["sha256"],key)
        self.assertNotIn("rows",p)
        self.assertEqual(len(self.tool(cmd,"preview",details=True)["rows"]),8)
        self.assertIn("error",self.tool(cmd,"submit",sha256="0"*64,ticket=p["ticket"]))
        r=self.tool(cmd,"submit",sha256=key,ticket=p["ticket"])
        self.assertEqual(r["state"],"queued")
        time.sleep(1.05)
        self.assertEqual(self.tool(cmd,"status",nonce=r["nonce"])["state"],"expired")
        self.assertFalse((session/"request.json").exists())
        self.assertFalse((session/"started").exists())
        self.assertIn("error",self.tool(cmd,"submit",sha256=key,ticket=p["ticket"]))

    def test_stato_incerto(self):
        import time
        cmd,session=self.prepara()
        r=self.submit(cmd)
        n=r["nonce"]
        (session/"request.json").rename(session/(n+".claimed"))
        time.sleep(1.05)
        self.assertEqual(self.tool(cmd,"status")["state"],"uncertain")
        self.assertIn(n,self.submit(cmd)["error"])
        self.assertFalse((session/"request.json").exists())
        from lotto import digest,read_json
        job=read_json(session/(n+".job"))
        ans=dict(hash=r["hash"],target=2,version=2024,nonce="0"*32,job=digest(job),mode="apply",
                 error="native timeout",finished=time.time())
        f=session/(n+".json")
        f.write_text(json.dumps(ans))
        self.assertIn("error",self.tool(cmd,"status"))
        self.assertTrue((session/"busy").exists())
        f.write_text(json.dumps(dict(ans,nonce=n)))
        prior=self.tool(cmd,"read")
        self.assertIn(n,prior["error"])
        self.assertFalse((session/"request.json").exists())
        a=self.tool(cmd,"status",nonce=n)
        self.assertEqual((a["state"],a["late"]),("failed",True))
        self.assertFalse((session/"busy").exists())

    def test_ripresa_pythonpart(self):
        self.simula_ponte()

    def test_uuid_dopo_riapertura(self):
        self.simula_ponte("uuid")

    def test_errore_quadro_estraneo(self):
        self.simula_ponte("quadro")

    def simula_ponte(self,guasto=None):
        import runpy,time
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        cmd,home=self.prepara()
        cmd[-1]="120"
        self.submit(cmd)
        state={1:3}
        target=home.parent/"qa.prj"/"tb000002.ndw"
        log=[]
        class Files:
            @staticmethod
            def GetActiveFileNumber():
                return next(i for i,v in state.items() if v==3)
            def GetFileState(self):
                return list(state.items())
            def LoadFile(self,doc,k,mode):
                state[self.GetActiveFileNumber()]=2
                state[k]=mode
            def UnloadFile(self,doc,k):
                del state[k]
                if k==2 and log:
                    target.touch()
                    if guasto=="uuid":
                        objects[0].GetModelElementUUID=lambda:"nuovo-uuid"
        settings=NS(AllplanVersion=NS(MainReleaseName=lambda:"2024"),AllplanPaths=NS(GetCurPrjPath=lambda:str(target.parent)))
        objects=[]
        def create(doc,matrix,els,*unused):
            log.append(len(els))
            if guasto=="quadro":
                state[50]=2
                raise RuntimeError("ERRORE-ORIGINALE: geometria rifiutata da Allplan")
            objects.extend(els)
        api=NS(DrawingFileService=Files,DrawingFileLoadState=NS(ActiveForeground=3),
               ElementsSelectService=NS(SelectAllElements=lambda d:objects),CreateElements=create)
        modules={"BaseElements":api,"Geometry":NS(Matrix3D=lambda:0),"ArchElements":NS(),
                 "BasisElements":NS(),"IFW_ElementAdapter":NS(),"IFW_Input":NS(),"AllplanSettings":settings}
        with patch.dict(sys.modules,{"NemAll_Python_"+k:v for k,v in modules.items()}):
            host=runpy.run_path(str(next(home.glob("*.py"))))
            run=host["process"]
            def element(doc,row,parents):
                return NS(kind=host["TYPES"][row["kind"]],box=row["box"],GetModelElementUUID=lambda:row["id"])
            modules["IFW_ElementAdapter"].BaseElementAdapterParentElementService=NS(
                GetParentElement=lambda obj:NS(kind=obj.kind[:-4],GetModelElementUUID=obj.GetModelElementUUID))
            run.__globals__.update(native=element,bounds=lambda e:e.box,kind=lambda e:e.kind)
            ci=NS(GetInputViewDocument=lambda:None)
            req=host["read_json"](home/"request.json")
            with patch.object(settings.AllplanVersion,"MainReleaseName",return_value="2027"):
                with self.assertRaises(ValueError):
                    run(ci,req,{})
            with patch.object(Files,"UnloadFile",side_effect=[RuntimeError("primo"),RuntimeError("secondo")]):
                badout={}
                with self.assertRaisesRegex(RuntimeError,"primo"):
                    run(ci,req,badout)
                self.assertEqual(badout.get("restore_error"),"secondo")
                state.clear()
                state[1]=3
            def partial(self,doc,k,mode):
                state[1]=2
                state[2]=3
                if k==1:
                    state[1]=3
                    state[2]=2
                else:
                    raise RuntimeError("parziale")
            with patch.object(Files,"LoadFile",partial):
                with self.assertRaisesRegex(RuntimeError,"parziale"):
                    run(ci,req,{})
                self.assertEqual(state,{1:3})
            for bad in (dict(req,ticket=None),dict(req,hash="bad"),dict(req,expiry=0),dict(req,mode="eval")):
                with self.assertRaises(ValueError):
                    run(ci,bad,{})
            with patch.object(settings.AllplanPaths,"GetCurPrjPath",return_value=str(self.temp)):
                with self.assertRaises(ValueError):
                    run(ci,req,{})
            state[50]=2
            with self.assertRaises(ValueError):
                run(ci,req,{})
            del state[50]
            objects.append(None)
            with self.assertRaises(ValueError):
                run(ci,req,{})
            objects.clear()
            self.assertFalse(log)
            host["probe"](ci)
            out=self.tool(cmd,"status",details=True)
            if guasto:
                self.assertEqual(out.get("state"),"failed",out)
                self.assertFalse((home/"ids.json").exists())
                if guasto=="quadro":
                    self.assertIn("ERRORE-ORIGINALE",out["message"])
                    self.assertEqual(out["error_type"],"RuntimeError")
                    self.assertIn("estranei",out["restore_error"])
                    self.assertEqual((state,out["active"],out["final"]),({1:3,50:2},1,{"1":3,"50":2}))
                else:
                    self.assertIn("UUID dopo riapertura",out["error"])
                    self.assertEqual(state,{1:3})
                return
            self.assertEqual(out.get("state"),"completed",out)
            self.assertEqual(len(out["delta"]["rows"]),8)
            out=host["read_json"](home/(req["nonce"]+".json"))
            self.assertEqual(len(out["ids"]),8)
            # Lost response. The second apply and separate read only reconcile.
            for mode in ("apply","read"):
                job=self.submit(cmd) if mode=="apply" else self.tool(cmd,"read")
                req=host["read_json"](home/"request.json")
                host["probe"](ci)
                filtered=self.tool(cmd,"status",nonce=job["nonce"],kind="column")
                self.assertEqual(filtered["count"],4)
                self.assertNotIn("delta",filtered)
                r=host["read_json"](home/(job["nonce"]+".json"))
                self.assertEqual(r["ids"],out["ids"])
                self.assertEqual(r["action"],"inspect")
            record=home/"ids.json"
            record.rename(home/"missing")
            self.tool(cmd,"read")
            req=host["read_json"](home/"request.json")
            with self.assertRaisesRegex(ValueError,"Stato incerto"):
                run(ci,req,{})
            host["probe"](ci)
            self.assertEqual(self.tool(cmd,"status")["state"],"failed")
            (home/"missing").rename(record)
            # A revoke after preview or after enqueue must stop the host.
            job=self.submit(cmd)
            grant=next(self.temp.glob(".bim32-*.json"))
            approved=grant.read_text("utf8")
            grant.write_text(json.dumps(dict(json.loads(approved),approved=False)))
            host["probe"](ci)
            self.assertEqual(self.tool(cmd,"status",nonce=job["nonce"])["state"],"failed")
            grant.write_text(approved)
            objects.pop()
            self.submit(cmd)
            req=host["read_json"](home/"request.json")
            with self.assertRaises(ValueError):
                run(ci,req,{})
            self.assertEqual(log,[8])
            self.assertEqual(state,{1:3})

    def test_nome_vincolato(self):
        cmd,home=self.prepara()
        base=home.parent
        target=base/"qa.prj"/"tb000002.ndw"
        target.touch()
        from lotto import read_json
        rows=read_json(home/"config.json")["rows"]
        ids={r["id"]:str(i) for i,r in enumerate(rows)}
        (home/"ids.json").write_text(json.dumps(ids))
        raw=cmd[:3]+["prepare",str(base/"edit"),str(base/"plan.json"),str(base/"qa.prj"),
                    "2024","1","2","--copy","--rename",str(home)]
        for params in [["W","W","C"],[rows[0]["id"],"old","old"],[rows[0]["id"],"old","../x"]]:
            p=subprocess.run(raw+params+["--inspect"],capture_output=True,timeout=10)
            self.assertNotEqual(p.returncode,0)
        run=raw+[rows[0]["id"],rows[0]["id"],"P1"]
        self.assertNotEqual(subprocess.run(run,capture_output=True,timeout=10).returncode,0)
        self.grant(run)
        subprocess.run(run,capture_output=True,timeout=10,check=True)
        edit=read_json(base/"edit/config.json")["change"]
        self.assertEqual((edit["attribute"],edit["ids"],edit["after"]),(507,ids,"P1"))

    def test_geometria_pythonpart(self):
        # Controllare le chiamate ai costruttori API, senza sostituire native, planes, bounds o match.
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        import runpy
        _,home=self.prepara()
        class Props:
            PlaneReferenceDependency=NS(eAbsElevation=1)
            def __init__(self,*args):
                self.geom=NS()
            def GetGeometryProperties(self):return self.geom
            def GetWallTierProperties(self,i):return self
            def SetAbsBottomElevation(self,z):self.bottom=z
            def SetAbsTopElevation(self,z):self.top=z
            def SetPlaneReferences(self,v):self.PlaneReferences=v
            def SetThickness(self,x):self.thickness=x
            def __getattr__(self,key):
                if key.startswith("Set"):return lambda x:None
                raise AttributeError(key)
        class Point:
            def __init__(self,x,y,z=0):self.X,self.Y,self.Z=x,y,z
        arch=NS(PlaneReferences=Props,WallProperties=Props,AxisProperties=Props,
                DoorOpeningProperties=Props,WindowOpeningProperties=Props,VerticalOpeningShapeType=NS(eRectangle=0),
                WallElement=lambda p,l:p,DoorOpeningElement=lambda p,h,a,b,r:p,WindowOpeningElement=lambda p,h,a,b,r:p)
        mods={"ArchElements":arch,"BaseElements":NS(CommonProperties=object),
              "Geometry":NS(Point2D=Point,Point3D=Point,Line2D=lambda a,b:(a,b)),
              "BasisElements":NS(),"IFW_ElementAdapter":NS(BaseElementAdapter=object),"IFW_Input":NS()}
        with patch.dict(sys.modules,{"NemAll_Python_"+k:v for k,v in mods.items()}):
            host=runpy.run_path(str(next(home.glob("*.py"))))
            for axis,box,opening in [("X",[0,0,500,5000,200,3500],[1000,0,500,1900,200,2600]),
                                     ("Y",[0,0,500,200,5000,3500],[0,1000,500,200,1900,2600])]:
                wall=host["native"](None,dict(id="W",kind="wall",axis=axis,box=box),{})
                self.assertEqual((wall.thickness,wall.PlaneReferences.bottom,wall.PlaneReferences.top),(200,500,3500))
                host["CONF"]["version"]=2027
                for kind in ("door","window"):
                    p=host["native"](None,dict(kind=kind,axis=axis,box=opening,parent="W"),{"W":wall})
                    self.assertEqual((p.geom.Width,p.PlaneReferences.top),(900,2600))
            obj=NS(GetModelGeometry=lambda:Point(2,3,4),GetElementAdapterType=lambda:NS(GetTypeName=lambda:"PointSymbol3D_TypeUUID"))
            for dz in (0.09,0.11):
                row=dict(id="T",kind="point",box=[2,3,4+dz]*2)
                if dz<.1:
                    self.assertEqual(host["match"]([obj],[row])[1]["T"],[2,3,4]*2)
                else:
                    with self.assertRaises(ValueError):
                        host["match"]([obj],[row])

    def test_ponti_per_versione(self):
        _,data=self.schema()
        data["frame"].update(pad=1200,thick=500)
        data["openings"]=[["D","door","W",1550,0,900,2100],["F","window","W",3900,900,1200,1300]]
        data["terrain"]=[[x,y,-200+x//50+y//100] for y in (0,3000,6000) for x in (0,4000,8000)]
        plan=self.put("test27.json",data)
        proj=self.temp/"qa27.prj"
        proj.mkdir()
        (proj/"tb000314.ndw").touch()
        session=self.temp/"part"
        cmd=[sys.executable,"-B",str(SKILLS/"allplan-modeling/scripts/ponte.py"),"prepare",
             str(session),str(plan),str(proj)]
        for year in ("2024","2027"):
            if year=="2027":self.grant(cmd+[year,"314","8122","--copy"])
            proc=subprocess.run(cmd+[year,"314","8122","--copy"],capture_output=True,timeout=10)
            if year=="2024":
                self.assertNotEqual(proc.returncode,0)
                self.assertFalse(session.exists())
            else:
                self.assertEqual(proc.returncode,0,proc.stderr)
        code=next(session.glob("*.py")).read_text("utf8")
        compile(code,"part27.py","exec")
        self.assertIn("create_script_object",code)
        rows=json.loads((session/"config.json").read_text("utf8"))["rows"]
        self.assertEqual(len(rows),23)
        self.assertEqual([r["parent"] for r in rows if "parent" in r],["W","W"])
        self.assertEqual({r["kind"] for r in rows},{"wall","column","beam","footing","point","door","window","slab"})

    def test_installazione(self):
        def digest(folder):
            return {p.relative_to(folder):hashlib.sha256(p.read_bytes()).digest()
                    for p in folder.rglob("*") if p.is_file()}
        dest=self.temp/".agents"/"skills"
        old=dest/"bim-core"/"SKILL.md"
        old.parent.mkdir(parents=True)
        old.write_text("versione locale",encoding="utf-8")
        installa.install(self.temp,True)
        self.assertEqual(old.read_text(),"versione locale")
        installa.install(self.temp,False)
        backups=list(dest.parent.glob("bim-backup-*/bim-core/SKILL.md"))
        self.assertEqual(len(backups),1)
        self.assertEqual(backups[0].read_text(),"versione locale")
        self.assertEqual(digest(dest),digest(SKILLS))
        cache=dest/"bim-core"/"scripts"/"__pycache__"
        cache.mkdir()
        (cache/"lotto.cpython-313.pyc").write_bytes(b"cache")
        before=digest(self.temp)
        installa.install(self.temp,False)
        self.assertEqual(before,digest(self.temp))


if __name__=="__main__":
    unittest.main(verbosity=2)
