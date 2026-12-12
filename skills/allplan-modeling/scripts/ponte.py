"""MCP stdio per UNA copia locale, un quadro vuoto e un lotto autorizzato."""
import argparse
import secrets
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parents[1]/"bim-core"/"scripts"
sys.dont_write_bytecode = True
sys.path.insert(0,str(CORE))
from lotto import read_json, require, digest, canonical, expand, Counter, json, parse, re
from protocollo import scope, permit, atomic, validate, nonce_ok

WRAP24 = r'''
import NemAll_Python_IFW_Input as I
def check_allplan_version(build_ele,version):return True
def create_element(build_ele,doc):return ([],None,None)
def create_interactor(coord_input,pyp_path,show_pal_close_btn,str_table_service,build_ele_list,build_ele_composite,control_props_list,modify_uuid_list):
    return Interactor(coord_input)
class Interactor:
    def __init__(self,ci):
        self.ci=ci
        self.last=0
        self.busy=False
        self.poll()
        ci.InitFirstElementInput(I.InputStringConvert("BIM pronto. Muovere il mouse per interrogare la coda. ESC termina."))
    def poll(self):
        if self.busy or time.monotonic()-self.last<0.25:return
        self.busy=True
        try:probe(self.ci)
        finally:self.busy=False;self.last=time.monotonic()

    def on_cancel_function(self):return True
    def on_preview_draw(self):pass
    def on_mouse_leave(self):pass
    def process_mouse_msg(self,*args):
        self.poll()
        return True
    def on_control_event(self,event_id):pass
    def on_value_input_control_enter(self):pass
'''
WRAP27 = '''
from BaseScriptObject import BaseScriptObject, OnCancelFunctionResult
from CreateElementResult import CreateElementResult
class Batch(BaseScriptObject):
    def execute(self):return CreateElementResult()
    def start_input(self):
        try:probe(self.coord_input)
        finally:self.coord_input.CancelInput()
    def on_cancel_function(self):return OnCancelFunctionResult.CANCEL_INPUT
def check_allplan_version(build_ele,version):return True
def create_script_object(build_ele,script_object_data):return Batch(script_object_data)
'''


def prepare(a):
    prj = a.project.resolve(strict=True)
    require(prj.suffix.lower()==".prj" and not str(prj).startswith("\\\\")
            and prj.is_dir() and a.copy,"Richiesta copia locale")
    require(1<=a.source<=9999 and 1<=a.target<=9999 and a.target!=a.source,"Quadri")
    require((prj/("tb%06d.ndw"%a.source)).is_file() and
            (prj/("tb%06d.ndw"%a.target)).exists()==bool(a.rename),"Origine salvata e destinazione coerente")
    rows = expand(read_json(a.plan),"allplan")
    if a.version==2024:
        require(not any(r["kind"] in ("door","window","footing") for r in rows),
                "2024 non supporta plinti o vani nel ponte")
    conf = scope(prj,a.version,a.source,a.target,rows)
    if a.rename:
        path,component,before,after = a.rename
        old = read_json(Path(path)/"config.json")
        ids = read_json(Path(path)/"ids.json")
        require(old==conf and set(ids)=={r["id"] for r in rows} and len(set(ids.values()))==len(rows)
                and any(r["id"]==component and r["kind"]=="column" for r in rows)
                and all(re.fullmatch(r"[a-zA-Z0-9_-]{1,28}",s) for s in (before,after))
                and before!=after,"Registro, pilastro o nome")
        conf["change"] = dict(id=component,ids=ids,before=before,after=after,attribute=507)
    key = digest(conf)
    if a.inspect:
        print(canonical(dict(conf,sha256=key)))
        return
    permit(conf)
    name = "A0Bim"+str(a.target)+"x"+secrets.token_hex(3)
    v24 = a.version==2024
    meta = ("<Interactor>True</Interactor>" if v24 else "<Uuid>"+str(uuid.uuid4())+"</Uuid>")
    suffix = (r"<Page><Name>QA</Name><Text>Verifica</Text><Parameter><Name>Note</Name>"
              "<Text>QA</Text><Value>Lotto</Value><ValueType>String</ValueType></Parameter></Page>")
    module = (".\\" if v24 else "")+name+".py"
    pyp = ('<?xml version="1.0" encoding="utf-8"?>\n<Element><Script><Name>'+module+
           "</Name><Title>"+name+"</Title>"+meta+"<Version>1.0</Version>"+
           "<ReadLastInput>False</ReadLastInput></Script>"+(suffix if v24 else "")+"</Element>")
    a.dir.mkdir(parents=True,exist_ok=False)
    code = ((CORE/"lotto.py").read_text("utf8")+"\n"+(HERE/"protocollo.py").read_text("utf8")+"\n"+(HERE/"nativo.py").read_text("utf8")+
            "\nHOME=Path("+repr(str(a.dir.resolve()))+")\nCONF="+repr(conf)+"\nKEY="+repr(key)+
            "\nROWS=CONF['rows']\n"+(WRAP24 if v24 else WRAP27))
    compile(code,name,"exec")
    for path,s in [(name+".py",code),(name+".pyp",pyp),("config.json",canonical(conf))]:
        (a.dir/path).write_text(s,encoding="utf8")
    print(name,key)


def status(home,conf,n,details=False,kind=None):
    require(nonce_ok(n),"Nonce")
    job = read_json(home/(n+".job"))
    key = digest(conf)
    require(job["nonce"]==n and job["hash"]==key,"Identità")
    lock,ans = home/"busy",home/(n+".json")
    state = "uncertain"
    result = {}
    if ans.exists():
        r = read_json(ans)
        require(r.get("nonce")==n and r.get("hash")==key and r.get("target")==conf["target"] and
                r.get("version")==conf["version"] and r.get("job")==digest(job) and
                r.get("mode")==job["mode"],"Risposta estranea")
        if "error" in r:
            state = "failed"
        else:
            require(r.get("action") in ("create","inspect","rename") and
                    set(r["ids"])=={i["id"] for i in conf["rows"]} and
                    len(set(r["ids"].values()))==len(conf["rows"]) and
                    read_json(home/"ids.json")==r["ids"],"Risposta incompleta")
            state = "completed"
        result = {k:v for k,v in r.items() if k not in ("ids","observed","delta")}
        result.update(late=r["finished"]>=job["expiry"],checksum=digest(r))
        rows = r.get("delta",{}).get("rows",[])
        if kind is not None:
            require(kind in {i["kind"] for i in conf["rows"]},"Filtro")
            rows = [x for x in rows if x["class"]==kind]
        result.update(count=len(rows),sample=rows[:2])
        if details:
            result["delta"] = dict(unit="mm",frame=key,rows=rows)
            result["observed"] = r.get("observed",[])
    elif (home/(n+".expired")).exists():
        state = "expired"
    elif (home/(n+".claimed")).exists():
        if time.time()<job["expiry"]:
            state = "running"
    elif (home/"request.json").exists() and read_json(home/"request.json")==job:
        state = "queued"
        if time.time()>=job["expiry"]:
            try:
                (home/"request.json").rename(home/(n+".expired"))
                state = "expired"
            except OSError:
                state = "uncertain"
    if state in ("completed","failed","expired") and lock.is_file() and lock.read_text("ascii")==n:
        lock.unlink()
    return dict(result,state=state,nonce=n,hash=key)


def request(home,conf,mode,timeout,ticket=None):
    require(mode in ("apply","read") and type(timeout) is int and 1<=timeout<=600,"Richiesta")
    now = time.time()
    key = digest(conf)
    expiry = min(now+timeout,permit(conf))
    if mode=="apply":
        require(nonce_ok(ticket),"Anteprima obbligatoria")
        pre = read_json(home/(ticket+".ready"))
        require(pre["hash"]==key and now<pre["expiry"],"Anteprima scaduta")
    lock = home/"busy"
    n = secrets.token_hex(16)
    msg = dict(mode=mode,hash=key,nonce=n,expiry=expiry,created=now,ticket=ticket)
    try:
        with lock.open("x") as fh:
            fh.write(n)
    except FileExistsError:
        pending = lock.read_text("ascii")
        require(nonce_ok(pending),"Blocco busy senza nonce valido. Non reinviare")
        if not (home/(pending+".job")).is_file():
            raise ValueError(f"Stato incerto per {pending}. Verificare {pending}.json senza reinviare") from None
        previous = status(home,conf,pending)
        raise ValueError(f"Richiesta precedente {pending} ({previous['state']}). "
                         f"Consultare status con nonce o {pending}.json. Nessun nuovo invio") from None
    try:
        require(not (home/"request.json").exists(),"Coda occupata")
        if mode=="apply":
            (home/(ticket+".ready")).rename(home/(ticket+".used"))
            atomic(home/(ticket+".preview"),dict(hash=key,nonce=n,expiry=expiry))
        atomic(home/(n+".job"),msg)
        validate(home,conf,msg)
        atomic(home/"request.json",msg)
    except Exception:
        if not (home/"request.json").exists():
            lock.unlink()
        raise
    return dict(nonce=n,hash=key,state="queued",expiry=expiry)


def serve(a):
    home = a.dir.resolve(strict=True)
    conf = read_json(home/"config.json")
    key = digest(conf)
    nonce = dict(type="string",pattern="^[a-f0-9]{32}$")
    options = dict(details={"type":"boolean"})
    defs = {
        "preview":("Riepiloga e crea ricevuta monouso.",options,[]),
        "submit":("Accoda il lotto approvato. Interrogare status.",
                  dict(sha256=dict(type="string",pattern="^[a-f0-9]{64}$"),ticket=nonce),["sha256","ticket"]),
        "read":("Accoda rilettura nativa.",{},[]),
        "status":("Interroga anche dopo riavvio. Non reinvia.",
                  dict(options,nonce=nonce,kind=dict(type="string")),[])}
    tools = [dict(name=k,description=desc,inputSchema=dict(type="object",properties=props,
             required=required,additionalProperties=False),annotations=dict(readOnlyHint=k not in ("submit","read"),
             openWorldHint=False)) for k,(desc,props,required) in defs.items()]

    def call(name,args):
        require(type(args) is dict and name in defs and set(args)<=set(defs[name][1]) and
                type(args.get("details",False)) is bool,"Argomenti")
        if name=="status":
            n = args.get("nonce") if "nonce" in args else (home/"busy").read_text("ascii")
            return status(home,conf,n,args.get("details",False),args.get("kind"))
        if name=="preview":
            t = secrets.token_hex(16)
            expiry = min(time.time()+600,permit(conf))
            atomic(home/(t+".ready"),dict(hash=key,expiry=expiry))
            return dict(conf,sha256=key,ticket=t,expiry=expiry,
                        counts=dict(Counter(x["kind"] for x in conf["rows"]))) if args.get("details") else dict(sha256=key,ticket=t,expiry=expiry,
                        project=conf["project"],source=conf["source"],target=conf["target"],
                        version=conf["version"],counts=dict(Counter(x["kind"] for x in conf["rows"])),
                        sample=conf["rows"][:2],change={k:v for k,v in conf.get("change",{}).items() if k!="ids"})
        if name=="read":
            return request(home,conf,"read",a.timeout)
        require(args.get("sha256")==key,"Hash")
        return request(home,conf,"apply",a.timeout,args.get("ticket"))

    for line in sys.stdin:
        try:
            msg = parse(line)
            if not isinstance(msg,dict) or "id" not in msg:
                continue
            r = dict(jsonrpc="2.0",id=msg["id"])
            method = msg.get("method")
            p = msg.get("params",{})
            if method=="initialize":
                proto = p.get("protocolVersion")
                r["result"] = dict(protocolVersion=proto if proto in ("2024-11-05","2025-03-26","2025-06-18","2025-11-25") else "2025-06-18",
                                   capabilities={"tools":{}},serverInfo=dict(name="bim-copy",version="3.2"))
            elif method=="ping":
                r["result"] = {}
            elif method=="tools/list":
                r["result"] = dict(tools=tools)
            elif method=="tools/call":
                name,args = p.get("name"),p.get("arguments",{})
                try:
                    data = call(name,args)
                except Exception as exc:
                    data = {"error":str(exc)}
                r["result"] = dict(content=[dict(type="text",text=canonical(data))],isError="error" in data)
            else:
                r["error"] = dict(code=-32601,message="Unsupported method")
        except (ValueError,TypeError,AttributeError):
            r = dict(jsonrpc="2.0",id=None,error=dict(code=-32600,message="Invalid request"))
        print(canonical(r),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(required=True)
    p = cmd.add_parser("prepare")
    p.add_argument("dir",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("project",type=Path)
    p.add_argument("version",type=int,choices=(2024,2027))
    p.add_argument("source",type=int)
    p.add_argument("target",type=int)
    p.add_argument("--rename",nargs=4,metavar=("SESSION","KEY","OLD","NEW"))
    p.add_argument("--inspect",action="store_true")
    p.add_argument("--copy",action="store_true",required=True)
    p.set_defaults(run=prepare)
    p = cmd.add_parser("serve")
    p.add_argument("dir",type=Path)
    p.add_argument("--timeout",type=int,default=120,choices=range(1,601),metavar="1..600")
    p.set_defaults(run=serve)
    opt = parser.parse_args()
    opt.run(opt)
