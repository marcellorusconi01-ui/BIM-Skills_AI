"""Distinta ortogonale in mm. Gli assi delle famiglie Revit restano assi."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def parse(src):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), "Chiave ripetuta")
        return dict(pairs)
    def bad(token):
        raise ValueError("Costante JSON " + token)
    return json.loads(src, object_pairs_hook=unique, parse_constant=bad)


def read_json(path):
    p = Path(path)
    require(p.stat().st_size <= 262144, "Lotto troppo grande")
    return parse(p.read_text("utf-8-sig"))


def numbers(v):
    require(all(type(i) is int and abs(i) <= 10000000 for i in v), "Servono mm interi locali")


def expand(plan, host):
    """Genera operazioni con chiavi stabili dalla maglia e dagli inserti."""
    ap = host == "allplan"
    require(ap or host == "revit", "Applicazione")
    require(type(plan) is dict and set(plan) == {"unit","frame","walls","openings","terrain"}
            and plan["unit"] == "mm", "Schema")
    for group in ("walls","openings","terrain"):
        require(type(plan[group]) is list and len(plan[group]) <= 200, group)
    rows, walls, spans = {}, {}, {}

    def add(key, kind, box, **data):
        require(isinstance(key,str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,30}",key)
                and key not in rows, "Chiave non valida o ripetuta")
        if kind in ("wall","door","window"):
            require(not re.fullmatch(r"[PCBYST]-?\d+(?:_-?\d+)?",key),"ID riservato")
        numbers(box)
        require(len(rows) < 400, "Separare i lotti")
        rows[key] = dict(id=key,kind=kind,box=box,**data)

    f = plan["frame"]
    if f is not None:
        fields = {"x","y","base","top","slab","pad","thick"}
        require(type(f) is dict, "Telaio")
        pads = "pad" in f
        if not pads:
            fields -= {"pad","thick"}
        direction = f.get("direction","X")
        require(direction in ("X","Y","XY"),"Direzione")
        if "direction" in f:
            fields.add("direction")
        if ap:
            fields.update(("side","depth"))
        elif "sections" in f:
            fields.add("sections")
            sec = f["sections"]
            require(type(sec) is list and len(sec)==4,"Sezioni Revit")
            require(all(type(i) in (float,int) and 0<i<=3000 for i in sec),"Sezioni non valide")
            require(all(50<=a<=3000 for a in sec),"Sezioni Revit")
        require(set(f)==fields,"Telaio")
        x,y = f["x"], f["y"]
        for axes in (x,y):
            require(type(axes) is list and 2 <= len(axes) <= 10, "Maglia")
            numbers(axes)
        x,y = sorted(x),sorted(y)
        numbers(v for k,v in f.items() if k not in ("x","y","direction","sections"))
        pad,t,z,top = f.get("pad",f.get("side",100)),f.get("thick",100),f["base"],f["top"]
        require((50 if not pads else 100) <= pad <= 10000 and pad % 2 == 0 and 50 <= t <= 3000
                and 40 <= f["slab"] <= 2000 and 300 <= top-z <= 30000, "Dimensioni telaio")
        for a in (x,y):
            require(all(pad < j-i <= 40000 for i,j in zip(a,a[1:])), "Interasse o plinti")
        s, d = f.get("side",0), f.get("depth",0)
        if ap:
            require(50 <= s <= pad and s % 2 == 0 and 50 <= d <= top-z-100, "Sezioni")
        h, r = pad//2, s//2
        for j,b in enumerate(y):
            for i,a in enumerate(x):
                tag = f"{a}_{b}"
                if pads:
                    add("P"+tag,"footing",[a-h,b-h,z-t,a+h,b+h,z])
                add("C"+tag,"column",[a-r,b-r,z,a+r,b+r,top-d])
                if "X" in direction and i+1 < len(x):
                    add("B"+tag,"beam",[a-(r if i==0 else 0),b-r,top-d,
                                         x[i+1]+(r if i+2==len(x) else 0),b+r,top],axis="X")
                if "Y" in direction and j+1 < len(y):
                    # In XY arrestare le travi Y alle facce delle X.
                    y0,y1 = b+r,y[j+1]-r
                    if direction=="Y":
                        y0,y1 = b-(0 if j else r), y[j+1]+(r if j+2==len(y) else 0)
                    add("Y"+tag,"beam",[a-r,y0,top-d,a+r,y1,top],axis="Y")
        add("S1","slab",[x[0]-r,y[0]-r,top,x[-1]+r,y[-1]+r,top+f["slab"]])

        if not ap and "sections" in f:
            cx,cy,bw,bh = sec
            require(("X" not in direction or bw<=min(j-i for i,j in zip(y,y[1:]))) and
                    ("Y" not in direction or bw<=min(j-i for i,j in zip(x,x[1:]))),"Travi sovrapposte")
            require(cx<=min(j-i for i,j in zip(x,x[1:])) and
                    cy<=min(j-i for i,j in zip(y,y[1:])) and bh<top-z,"Ingombri")
            for row in rows.values():
                a,b,c,u,v,w = row["box"]
                if row["kind"]=="column":
                    row["physical"] = [a-cx/2,b-cy/2,c,u+cx/2,v+cy/2,w]
                if row["kind"]=="beam":
                    i,j = (bw/2,0) if row["axis"]=="Y" else (0,bw/2)
                    row["physical"] = [a-i,b-j,c-bh,u+i,v+j,w]

    def overlap(a,b):
        return all(max(a[k],b[k]) < min(a[k+3],b[k+3]) for k in range(3))

    for raw in plan["walls"]:
        require(type(raw) is list and len(raw)==7, "Parete")
        key, *box = raw
        numbers(box)
        x,y,z,u,v,w = box
        require(40 <= min(v-y,u-x) <= 1500 and u-x != v-y and w-z >= 100, "Muro")
        require(ap or f is None or "sections" in f,"Specificare sezioni Revit per controllare i muri")
        require(not any(overlap(row.get("physical",row["box"]),box) for row in rows.values()), "Interferenza parete")
        add(key,"wall",box,axis="X" if u-x>v-y else "Y")
        walls[key] = box
    for raw in plan["openings"]:
        require(type(raw) is list and len(raw)==7, "Vano")
        key, kind, parent, a, b, width, height = raw
        numbers([a,b,width,height])
        require(kind in ("door","window") and type(parent) is str and parent in walls, "Host")
        x,y,z,u,v,w = walls[parent]
        along = rows[parent]["axis"]
        start,end = (x,u) if along=="X" else (y,v)
        require(width >= 100 and height >= 100 and start < a < a+width < end
                and z <= b < b+height < w and (kind!="door" or b==z), "Luce")
        box = [a,y,b,a+width,v,b+height] if along=="X" else [x,a,b,u,a+width,b+height]
        require(not any(overlap(p,box) for p in spans.values()), "Vani sovrapposti")
        spans[key] = box
        add(key,kind,box,parent=parent,axis=along)
    pts = set()
    for pt in plan["terrain"]:
        require(ap and type(pt) is list and len(pt)==3, "Punto topografico Allplan")
        numbers(pt)
        require(tuple(pt[:2]) not in pts, "XY ripetuto")
        pts.add(tuple(pt[:2]))
        add(f"T{pt[0]}_{pt[1]}","point",pt+pt)
    require(rows, "Lotto vuoto")
    return [r for r in rows.values() if r["kind"]!="point"] + sorted(
        (r for r in rows.values() if r["kind"]=="point"),key=lambda r:r["id"])
