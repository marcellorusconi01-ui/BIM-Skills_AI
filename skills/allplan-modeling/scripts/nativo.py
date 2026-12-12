"""Allplan. Incluso nel PythonPart da ponte.py, nessun listener."""
import time
import traceback
import NemAll_Python_BaseElements as B
import NemAll_Python_BasisElements as E
import NemAll_Python_ArchElements as A
import NemAll_Python_Geometry as G
import NemAll_Python_IFW_ElementAdapter as D


def planes(doc,z,w):
    ref = A.PlaneReferences(doc,D.BaseElementAdapter())
    mode = A.PlaneReferences.PlaneReferenceDependency.eAbsElevation
    ref.SetBottomPlaneDependency(mode)
    ref.SetTopPlaneDependency(mode)
    if hasattr(ref,"SetAbsBottomElevation"):
        ref.SetAbsBottomElevation(z)
        ref.SetAbsTopElevation(w)
    else:
        ref.SetBottomElevation(z)
        ref.SetTopElevation(w)
    return ref


def native(doc,row,parents):
    x,y,z,u,v,w = row["box"]
    k = row["kind"]
    p = G.Point2D
    c = p((x+u)/2,(y+v)/2)
    a,b = p(x,c.Y),p(u,c.Y)
    along_y = row.get("axis")=="Y"
    width = u-x if along_y else v-y
    if along_y:
        a,b = p(c.X,y),p(c.X,v)
    if k=="point":
        prop = E.Symbol3DProperties()
        prop.SymbolID,prop.Height,prop.Width = 1,2.0,2.0
        return E.Symbol3DElement(B.CommonProperties(),prop,G.Point3D(x,y,z))
    ref = planes(doc,z,w)
    if k in ("door","window"):
        window = k=="window"
        prop = A.WindowOpeningProperties() if window else A.DoorOpeningProperties()
        prop.PlaneReferences = ref
        geom = prop.GetGeometryProperties()
        geom.Shape = A.VerticalOpeningShapeType.eRectangle
        geom.Width = v-y if along_y else u-x
        factory = A.WindowOpeningElement if window else A.DoorOpeningElement
        return factory(prop,parents[row["parent"]],a,b,False)

    def describe(prop):
        prop.SetName(row["id"])
        prop.SetMaterial("Laterizio" if k=="wall" else "Calcestruzzo armato")
        prop.SetCommonProperties(B.CommonProperties())

    if k=="slab":
        prop = A.SlabProperties()
        if CONF["version"]==2024:
            describe(prop)
        else:
            prop.SetTierCount(1)
            tier = prop.GetSlabTierProperties(0)
            describe(tier)
            tier.SetThickness(w-z)
        prop.SetPlaneReferences(ref)
        poly = G.Polygon2D()
        for pt in (p(x,y),p(u,y),p(u,v),p(x,v),p(x,y)):
            poly += pt
        return A.SlabElement(prop,poly)

    def settings(prop):
        describe(prop)
        prop.SetPlaneReferences(ref)
        prop.SetPriority(50 if k=="wall" else 100)

    if k in ("column","footing"):
        col = k=="column"
        prop = A.ColumnProperties() if col else A.BlockFoundationProperties()
        settings(prop)
        prop.SetShapeType((A.ShapeType if hasattr(A,'ShapeType') else A.ArchBaseProperties).eRectangular)
        prop.SetSize(u-x,v-y)
        return (A.ColumnElement if col else A.BlockFoundationElement)(prop,c)
    axis = A.AxisProperties()
    axis.Position,axis.Extension,axis.Distance = 1,1,width/2
    seg = G.Line2D(a,b)
    if k=="beam":
        prop = A.BeamProperties()
        settings(prop)
        prop.SetShapeType((A.ShapeType if hasattr(A,'ShapeType') else A.ArchBaseProperties).eRectangular)
        prop.SetWidth(width)
        prop.SetAxis(axis)
        return A.BeamElement(prop,seg)
    require(k=="wall","Operazione")
    prop = A.WallProperties()
    prop.SetAxis(axis)
    prop.SetTierCount(1)
    tier = prop.GetWallTierProperties(1)
    settings(tier)
    tier.SetThickness(width)
    if CONF["version"]!=2024:
        tier.SetAutoJoin(False)
    return A.WallElement(prop,seg)


TYPES = dict(column="Column",footing="IndividualFoundation",beam="Beam",wall="WallTier",
             door="DoorTier",window="WindowTier",slab="Slab",point="PointSymbol3D")


def kind(e):
    return e.GetElementAdapterType().GetTypeName().split("_TypeUUID")[0].replace("DTMPointSymbol3D","PointSymbol3D")


def bounds(e):
    geo = e.GetModelGeometry()
    if isinstance(geo,G.Point3D):
        return [geo.X,geo.Y,geo.Z]*2
    m,_ = G.CalcMinMax(geo)
    return [round(v,5) for p in m.Get() for v in (p.X,p.Y,p.Z)]


def match(elements,rows,observed=None):
    # Quota minima indicizzata al mm. Cercare anche nei due intervalli adiacenti.
    index = {}
    for e in elements:
        name = kind(e)
        if name not in TYPES.values():
            continue
        box = bounds(e)
        require(len(box)==6 and all(math.isfinite(x) for x in box),"Geometria")
        if observed is not None:
            observed.append([name,str(e.GetModelElementUUID()),box])
        index.setdefault((name,math.floor(box[0])),[]).append((box,e))
    result,measured = {},{}
    for row in rows:
        wanted = TYPES[row["kind"]]
        x = math.floor(row["box"][0])
        hits = [(box,e) for a in range(x-1,x+2) for box,e in index.get((wanted,a),[])
                if max(abs(i-j) for i,j in zip(box,row["box"]))<=0.1]
        require(len(hits)==1,"Corrispondenza non univoca "+row["id"])
        box,obj = hits[0]
        if wanted.endswith("Tier"):
            obj = D.BaseElementAdapterParentElementService.GetParentElement(obj)
            require(kind(obj)==wanted[:-4],"Host inatteso")
        result[row["id"]] = obj
        measured[row["id"]] = box
    return result,measured


def process(ci,msg,out):
    import NemAll_Python_AllplanSettings as S
    started = time.monotonic()
    prj,source,target = Path(CONF["project"]),CONF["source"],CONF["target"]
    files = B.DrawingFileService()
    fg = B.DrawingFileLoadState.ActiveForeground
    def doc():
        return ci.GetInputViewDocument()
    def states():
        year = str(S.AllplanVersion.MainReleaseName())
        out["release"] = year
        require(year in (str(CONF["version"]),str(CONF["version"])[2:]),"Versione host "+year)
        n = B.DrawingFileService.GetActiveFileNumber()
        require(n in (source,target),"Quadro attivo "+str(n))
        path = (Path(S.AllplanPaths.GetCurPrjPath()) if CONF["version"]==2024
                else Path(B.DrawingFileService.GetFullDrawingFileName(n)).parent)
        require(path.is_absolute() and path.resolve()==prj,"Progetto")
        result = dict(files.GetFileState())
        require(result.get(n)==fg,"Attivo")
        return result
    def check(n):
        require(states()=={n:fg},"Quadro o sfondi")
    def fresh():
        validate(HOME,CONF,msg)
        require((prj/("tb%06d.ndw"%source)).is_file(),"Origine")
    def switch(src,dst):
        check(src)
        fresh()
        files.LoadFile(doc(),dst,fg)
        st = states()
        out.setdefault("switches",[]).append({str(i):int(v) for i,v in st.items()})
        require(st.get(dst)==fg and set(st)<=set(initial)|{target},"Caricamento")
        for i in st:
            if i not in (src,dst):
                require(states().get(dst)==fg,"Sfondi automatici")
                fresh()
                files.UnloadFile(doc(),i)
        if src in st:
            fresh()
            files.UnloadFile(doc(),src)
        check(dst)
    def restore():
        st = states()
        # Non scaricare quadri estranei. Tornare all'origine anche se ne compare uno.
        if st.get(source)!=fg:
            files.LoadFile(doc(),source,fg)
        st = states()
        require(st.get(source)==fg,"Ripristino origine")
        if target in st:
            files.UnloadFile(doc(),target)
        for i,v in initial.items():
            if states().get(i)!=v:
                files.LoadFile(doc(),i,v)
        require(states()==initial,"Stati finali diversi. Eventuali quadri estranei conservati")
        out["restored"] = True
    def read():
        check(target)
        els = list(B.ElementsSelectService.SelectAllElements(doc()))
        check(target)
        return els
    def create(rows,parents):
        if rows:
            batch = [native(doc(),r,parents) for r in rows]
            check(target)
            fresh()
            B.CreateElements(doc(),G.Matrix3D(),batch,[],None)
    def verify(els):
        out["types"] = dict(Counter(kind(e) for e in els))
        main = [e for e in els if kind(e) in TYPES.values()]
        out["observed"] = []
        require(len(main)==len(ROWS),"Numero oggetti")
        found,measured = match(main,ROWS,out["observed"])
        ids = {k:str(e.GetModelElementUUID()) for k,e in found.items()}
        require(len(set(ids.values()))==len(ROWS) and all(ids.values()),"UUID")
        delta = []
        for r in ROWS:
            k = r["id"]
            delta.append({"key":k,"id":ids[k],"class":r["kind"],
                          **dict(zip(("x","y","z","u","v","w"),measured[k]))})
        out["delta"] = dict(frame=KEY,unit="mm",rows=delta)
        return ids

    fresh()
    require(digest(CONF)==KEY,"Lotto alterato")
    initial = states()
    out["initial"] = {str(i):int(v) for i,v in initial.items()}
    require(initial.get(source)==fg and target not in initial,"Partire dall'origine")
    require(CONF["version"]==2027 or len(initial)==1,"Isolare l'origine 2024")
    mark,record = HOME/"started",HOME/"ids.json"
    target_path = prj/("tb%06d.ndw"%target)
    if msg["mode"]=="read":
        require(mark.exists() or target_path.is_file(),"Quadro assente")
    elif "change" not in CONF and not mark.exists():
        require(not target_path.exists(),"Quadro già salvato")
    primary = None
    try:
        for i in initial:
            if i!=source:
                require(states().get(source)==fg,"Origine")
                fresh()
                files.UnloadFile(doc(),i)
        switch(source,target)
        existing = read()
        if "change" in CONF:
            change = CONF["change"]
            uid = change["ids"][change["id"]]
            service = B.ElementsAttributeService
            def column(els):
                require(verify(els)==change["ids"],"UUID o geometria iniziale variati")
                hits = [e for e in els if kind(e)=="Column" and str(e.GetModelElementUUID())==uid]
                require(len(hits)==1,"Pilastro")
                name = dict(service.GetAttributes(hits[0])).get(507)
                return hits[0],name
            obj,name = column(existing)
            out["name"] = name if isinstance(name,str) else None
            out["action"] = "inspect"
            if msg["mode"]=="apply" and name!=change["after"]:
                require(not mark.exists() and name==change["before"],"Nome iniziale discordante")
                selected = D.BaseElementAdapterList([obj])
                check(target)
                fresh()
                with mark.open("x") as fh:
                    fh.write(KEY)
                out["action"] = "rename"
                fresh()
                service.ChangeAttribute(507,change["after"],selected)
                require(column(read())[1]==change["after"],"Aggiornamento")
                check(target)
                fresh()
                if hasattr(B.DrawingFileService,"SaveAll"):
                    B.DrawingFileService.SaveAll(doc(),False)
                switch(target,source)
                switch(source,target)
                _,name = column(read())
            require(name==change["after"],"Nome non persistente")
            out["name"] = name
            ids = change["ids"]
            if msg["mode"]=="apply":
                atomic(record,ids)
            else:
                require(read_json(record)==ids,"Registro")
        elif msg["mode"]=="apply" and not mark.exists():
            require(not existing,"Quadro non vuoto")
            fresh()
            with mark.open("x") as fh:
                fh.write(KEY)
            out["action"] = "create"
            create([r for r in ROWS if "parent" not in r],{})
            hosted = [r for r in ROWS if "parent" in r]
            if hosted:
                walls,_ = match(read(),[r for r in ROWS if r["kind"]=="wall"])
                create(hosted,walls)
            ids = verify(read())
            check(target)
            fresh()
            if hasattr(B.DrawingFileService,"SaveAll"):
                B.DrawingFileService.SaveAll(doc(),False)
            switch(target,source)
            require(target_path.is_file(),"Salvataggio")
            switch(source,target)
            require(ids==verify(read()),"UUID dopo riapertura")
            atomic(record,ids)
        else:
            out["action"] = "inspect"
            ids = verify(existing)
            require(record.exists() and read_json(record)==ids,"Stato incerto. Confrontare UUID")
        out.update(ids=ids,seconds=round(time.monotonic()-started,4))
    except Exception as exc:
        primary = exc
        raise
    finally:
        try:
            restore()
        except Exception as exc:
            out["restored"] = False
            out["restore_error"] = str(exc)[:400]
            if primary is None:
                raise


def probe(ci):
    req = HOME/"request.json"
    if not req.exists():
        return
    try:
        msg = read_json(req)
        nonce = msg["nonce"]
        require(nonce_ok(nonce),"Nonce")
        dest = HOME/(nonce+".claimed")
        if dest.exists() or (HOME/(nonce+".json")).exists():
            return
        req.rename(dest)
    except (OSError,ValueError,TypeError,KeyError):
        return
    out = dict(hash=KEY,target=CONF["target"],version=CONF["version"],nonce=nonce,
               mode=msg.get("mode"),job=digest(msg))
    try:
        require(read_json(dest)==msg,"Richiesta sostituita")
        process(ci,msg,out)
    except Exception as exc:
        out["error_type"] = type(exc).__name__
        out["message"] = str(exc)[:600]
        out["error"] = traceback.format_exc()[-1200:]
        try:
            out["active"] = B.DrawingFileService.GetActiveFileNumber()
            out["final"] = {str(i):int(v) for i,v in B.DrawingFileService().GetFileState()}
        except Exception as state_error:
            out["state_error"] = str(state_error)[:200]
    out["finished"] = time.time()
    atomic(HOME/(nonce+".json"),out)
