using System;
using System.Linq;
using System.Collections.Generic;
using Autodesk.Revit.UI;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Structure;
using Newtonsoft.Json.Linq;

// rvt-mcp, Revit 2025. Copia locale e tipi scelti tramite UniqueId.
public static class McpDynamicScript {
    static void Check(bool ok,string msg) {
        if (!ok) throw new InvalidOperationException(msg);
    }
    static double Mm(double v) => v/304.8;
    static double Val(Element e,BuiltInParameter name) {
        var p=Vincolo.Param(e,name,StorageType.Double);
        Check(p.HasValue,Vincolo.Describe(e)+" valore assente "+name);
        return p.AsDouble();
    }
    static IEnumerable<XYZ> SolidPoints(GeometryElement geometry) {
        foreach(GeometryObject obj in geometry){
            if(obj is GeometryInstance nested){
                foreach(var p in SolidPoints(nested.GetInstanceGeometry()))yield return p;
            }else if(obj is Solid solid && solid.Volume>0){
                foreach(Edge edge in solid.Edges)
                    foreach(var p in edge.Tessellate())yield return p;
            }
        }
    }
    static double[] ColumnBounds(Element column) {
        var pts=SolidPoints(column.get_Geometry(new Options{DetailLevel=ViewDetailLevel.Fine})).ToList();
        Check(pts.Count>0,"Solido pilastro assente "+column.UniqueId);
        return new[]{pts.Min(p=>p.X),pts.Min(p=>p.Y),pts.Min(p=>p.Z),
                     pts.Max(p=>p.X),pts.Max(p=>p.Y),pts.Max(p=>p.Z)};
    }
    static void Set(Element e,BuiltInParameter p,double v) {
        var a=Vincolo.Param(e,p,StorageType.Double);
        Check(a!=null && !a.IsReadOnly && (Math.Abs(a.AsDouble()-v)<1e-8 || a.Set(v)),Vincolo.Describe(e)+" "+p);
    }
    static CurveLoop Rect(double[] b) {
        var loop=new CurveLoop();
        var c=new[]{new XYZ(b[0],b[1],0),new XYZ(b[3],b[1],0),
                    new XYZ(b[3],b[4],0),new XYZ(b[0],b[4],0)};
        for(int i=0;i<4;i++)loop.Append(Line.CreateBound(c[i],c[(i+1)%4]));
        return loop;
    }
    static BuiltInCategory Category(string k) => k switch {
        "column"=>BuiltInCategory.OST_StructuralColumns, "beam"=>BuiltInCategory.OST_StructuralFraming,
        "slab"=>BuiltInCategory.OST_Floors, "footing"=>BuiltInCategory.OST_StructuralFoundation,
        "wall"=>BuiltInCategory.OST_Walls, "door"=>BuiltInCategory.OST_Doors,
        "window"=>BuiltInCategory.OST_Windows, _=>throw new ArgumentException(k)
    };
    public static object Run(UIApplication app,JObject data) {
        var d=app.ActiveUIDocument.Document;
        var permit=new Vincolo(app,data,"batch","types","rows");
        string mode=permit.Mode,batch=Vincolo.Text(data["batch"]);
        Check(System.Text.RegularExpressions.Regex.IsMatch(batch,@"\A[A-Za-z0-9_-]{1,28}\z")
              && data["rows"] is JArray && data["types"] is JObject,"Lotto");
        var rows=data["rows"].Cast<JObject>().ToList();
        string prefix="BIM32|"+batch+"|";
        var types=(JObject)data["types"];
        var bottom=(Level)d.GetElement(Vincolo.Text(types["base"]));
        var top=(Level)d.GetElement(Vincolo.Text(types["top"]));
        Check(rows.Count>0 && rows.Count<=400 && top.ProjectElevation>bottom.ProjectElevation,"Lotto");
        var keys=new HashSet<string>();
        var byKey=new Dictionary<string,Element>();
        var symbols=new Dictionary<string,ElementType>();
        var physical=new Dictionary<string,double[]>();
        var classes=new Dictionary<string,string>();
        bool Y(JObject r)=>(string)r["axis"]=="Y";
        bool Near(double a,double b)=>Math.Abs(a-b)<Mm(.1);
        bool Over(double[] a,double[] b)=>Enumerable.Range(0,3).All(i=>Math.Min(a[i+3],b[i+3])-Math.Max(a[i],b[i])>Mm(.1));
        double[] Box(Element obj){
            var bb=obj.get_BoundingBox(null);
            Check(bb!=null && bb.Enabled,"Ingombro assente");
            return new[]{bb.Min.X,bb.Min.Y,bb.Min.Z,bb.Max.X,bb.Max.Y,bb.Max.Z};
        }
        var boxes=new Dictionary<string,double[]>();
        foreach(var row in rows) {
            var id=Vincolo.Text(row["id"]);
            string k=Vincolo.Text(row["kind"]);
            Check(System.Text.RegularExpressions.Regex.IsMatch(id,@"\A[A-Za-z][A-Za-z0-9_-]{0,30}\z")
                && row["box"] is JArray && row["box"].All(v=>v.Type==JTokenType.Integer),"Schema riga");
            var b=row["box"].Select(v=>Mm(Vincolo.Number(v))).ToArray();
            Check(keys.Add(id) && b.Length==6 && b.All(v=>double.IsFinite(v)&&Math.Abs(v)<33000)
                && b[3]>=b[0] && b[4]>=b[1] && b[5]>=b[2],"Coordinate");

            boxes.Add(id,b);
            var t=(ElementType)d.GetElement(Vincolo.Text(types[k]));
            Check(t?.Category?.Id.Value==(long)Category(k),"Categoria "+k);
            var a=(double[])b.Clone();
            var span=b[3]-b[0];var depth=b[4]-b[1];var height=b[5]-b[2];
            bool y=Y(row);
            bool oriented=k=="beam"||k=="wall"||k=="door"||k=="window";
            Check(!oriented || (string)row["axis"]=="X" || y,"Direzione");
            var fields=new HashSet<string>{"id","kind","box"};
            if(oriented)fields.Add("axis");
            if(k=="door"||k=="window")fields.Add("parent");
            if(k=="beam"||k=="column")fields.Add("physical");
            Check(fields.SetEquals(row.Properties().Select(p=>p.Name)),"Campi "+id);
            if(k=="column"||k=="beam"){
                var sym=(FamilySymbol)t;
                bool c=k=="column";
                double Dim(string name) {
                    var matches=sym.GetParameters(name);
                    Check(matches.Count==1,Vincolo.Describe(sym)+" parametro "+name);
                    var p=matches[0];
                    Check(p.StorageType==StorageType.Double && p.HasValue && p.AsDouble()>0,Vincolo.Describe(sym)+" sezione "+name);
                    return p.AsDouble();
                }
                double width=Dim(c?"b":"bf"),h=Dim(c?"h":"d");
                if(c){
                    Check(span==0 && depth==0 && height>=Mm(100) && b[2]>=bottom.ProjectElevation-1e-6
                        && b[2]<top.ProjectElevation && Near(b[5],top.ProjectElevation),"Vincoli pilastro");
                    a[0]-=width/2;a[3]+=width/2;a[1]-=h/2;a[4]+=h/2;
                }else{
                    Check((y?span:depth)==0 && (y?depth:span)>Mm(100) && height==0
                         && Near(b[2],top.ProjectElevation),"Asse trave");
                    a[y?0:1]-=width/2;a[y?3:4]+=width/2;a[2]-=h;
                }
                Check(row["physical"] is JArray && row["physical"].Count()==6 &&
                       row["physical"].Select((v,i)=>Near(Mm(Vincolo.Number(v)),a[i])).All(z=>z),"Sezione "+id);
            }else{
                Check(span>0 && depth>0 && height>0,"Estensione");
                if(k=="wall"){
                    Check(t is WallType wall && wall.Kind==WallKind.Basic && Near(wall.Width,y?span:depth)
                          && height>=Mm(100) && (y?depth:span)>(y?span:depth),"Parete");
                }else if(k=="slab"||k=="footing"){
                    var ft=(FloorType)t;
                    var cs=ft.GetCompoundStructure();
                    Check(cs!=null && ft.IsFoundationSlab==(k=="footing") &&
                        (k=="footing"?Near(b[5],bottom.ProjectElevation):Near(b[2],top.ProjectElevation)),"Solaio");
                    if(!Near(cs.GetWidth(),height)){
                        Check(cs.LayerCount==1 && cs.VariableLayerIndex<0,"Strati");
                        string label="BIM32-"+t.Id.Value+"-"+k+"-"+Math.Round(height*304.8);
                        var other=new FilteredElementCollector(d).OfClass(typeof(FloorType)).Cast<FloorType>()
                            .SingleOrDefault(v=>v.Name==label);
                        if(other!=null){
                            var oc=other.GetCompoundStructure();
                            Check(other.IsFoundationSlab==ft.IsFoundationSlab && oc.LayerCount==1 && Near(oc.GetWidth(),height)
                                && oc.GetMaterialId(0)==cs.GetMaterialId(0) && oc.GetLayerFunction(0)==cs.GetLayerFunction(0),
                                "Tipo divergente");
                            t=other;
                        }
                    }
                }else{
                    var sym=(FamilySymbol)t;
                    Check(sym.Family.FamilyPlacementType==FamilyPlacementType.OneLevelBasedHosted &&
                        Near(Val(sym,BuiltInParameter.DOOR_WIDTH),y?depth:span)
                        && Near(Val(sym,BuiltInParameter.DOOR_HEIGHT),height),"Famiglia");
                    string parent=Vincolo.Text(row["parent"]);
                    Check(classes.ContainsKey(parent) && classes[parent]=="wall","Ordine host");
                    var host=boxes[parent];
                    Check(Y(rows.Single(r=>(string)r["id"]==parent))==y &&
                        b[y?1:0]>host[y?1:0] && b[y?4:3]<host[y?4:3] && b[y?0:1]==host[y?0:1] &&
                        b[y?3:4]==host[y?3:4] && b[2]>=host[2] && b[5]<host[5] &&
                        (k!="door"||b[2]==host[2]),"Vano fuori host");
                }
            }
            foreach(var pair in physical){
                string old=classes[pair.Key];
                bool joint=(k=="beam" && old=="column")||(k=="column" && old=="beam");
                if(joint){
                    var line=k=="beam"?b:boxes[pair.Key];var p=k=="column"?b:boxes[pair.Key];
                    joint=Near(line[2],p[5]) && (Near(line[0],p[0])&&Near(line[1],p[1])||
                                                   Near(line[3],p[0])&&Near(line[4],p[1]));
                }
                if(k=="beam" && old=="beam")joint=Enumerable.Range(0,2).Any(i=>Enumerable.Range(0,2).Any(j=>
                    Enumerable.Range(0,3).All(h=>Near(b[h+3*i],boxes[pair.Key][h+3*j]))));
                Check(joint || (string)row["parent"]==pair.Key || !Over(a,pair.Value),"Interferenza "+id+" "+pair.Key);
            }
            classes[id]=k;
            physical[id]=a;
            symbols[id]=t;
        }
        {
            var col=new FilteredElementCollector(d).WhereElementIsNotElementType();
            foreach(var e in col) {
                var tag=e.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)?.AsString();
                if(tag!=null && tag.StartsWith(prefix,StringComparison.Ordinal)) {
                    string key=tag.Substring(prefix.Length);
                    Check(keys.Contains(key) && byKey.TryAdd(key,e),"Extra o duplicato "+key);
                }
            }
        }
        var observed=new List<object>();
        var measured=new List<object>();
        void Verify(){
            observed.Clear();measured.Clear();
            foreach(var row in rows) {
                string id=row.Value<string>("id"),k=row.Value<string>("kind");
                if(!byKey.ContainsKey(id))continue;
                var e=d.GetElement(byKey[id].UniqueId);
                Check(e.GetTypeId()==symbols[id].Id && !e.Pinned && e.GroupId==ElementId.InvalidElementId,
                    "Tipo o vincoli "+id);
                if(k=="slab"||k=="footing"||k=="wall")
                    Check(e.LevelId==(k=="slab"?top.Id:bottom.Id),"Livello "+id);
                Check(e.Category.Id.Value==(long)Category(k),id);
                var bb=e.get_BoundingBox(null);
                var a=bb.Min;
                var z=bb.Max;
                if(k=="beam") {
                    Check(Vincolo.Param(e,BuiltInParameter.INSTANCE_REFERENCE_LEVEL_PARAM,StorageType.ElementId).AsElementId()==top.Id,"Livello trave");
                    var curve=((LocationCurve)e.Location).Curve;
                    a=curve.GetEndPoint(0);
                    z=curve.GetEndPoint(1);
                } else if(k=="column") {
                    var loc=(LocationPoint)e.Location;
                    Check(Math.Abs(Math.IEEERemainder(loc.Rotation,2*Math.PI))<1e-7,"Rotazione "+id);
                    var p=loc.Point;
                    var l=(Level)d.GetElement(Vincolo.Param(e,BuiltInParameter.FAMILY_BASE_LEVEL_PARAM,StorageType.ElementId).AsElementId());
                    var h=(Level)d.GetElement(Vincolo.Param(e,BuiltInParameter.FAMILY_TOP_LEVEL_PARAM,StorageType.ElementId).AsElementId());
                    Check(l.Id==bottom.Id && h.Id==top.Id,"Livelli");
                    a=new XYZ(p.X,p.Y,l.ProjectElevation+Val(e,BuiltInParameter.FAMILY_BASE_LEVEL_OFFSET_PARAM));
                    z=new XYZ(p.X,p.Y,h.ProjectElevation+Val(e,BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM));
                } else if(k=="door"||k=="window") {
                    var fi=(FamilyInstance)e;
                    var p=((LocationPoint)e.Location).Point;
                    double w=Val(fi.Symbol,BuiltInParameter.DOOR_WIDTH), h=Val(fi.Symbol,BuiltInParameter.DOOR_HEIGHT);
                    Check(fi.Host.Id==byKey[row.Value<string>("parent")].Id,"Vano");
                    Check(fi.LevelId==bottom.Id,"Livello vano");
                    var hostBox=Box(fi.Host);
                    a=Y(row)?new XYZ(hostBox[0],p.Y-w/2,p.Z):new XYZ(p.X-w/2,hostBox[1],p.Z);
                    z=Y(row)?new XYZ(hostBox[3],p.Y+w/2,p.Z+h):new XYZ(p.X+w/2,hostBox[4],p.Z+h);
                }
                var box=new[]{a.X,a.Y,a.Z,z.X,z.Y,z.Z};
                var err=Enumerable.Range(0,6)
                    .Max(i=>Math.Abs(box[i]-boxes[id][i]))*304.8;
                Check(err<=0.1,"Geometria "+id+" scarto mm "+err);
                if(k=="column" || k=="beam"){
                    var real=k=="column"?ColumnBounds(e):Box(e);
                    var axes=k=="column"?new[]{0,1,2,3,4,5}:Y(row)?new[]{0,3,2,5}:new[]{1,4,2,5};
                    Check(axes.All(i=>Near(real[i],physical[id][i])),"Ingombro "+id+" "+string.Join(",",real.Select(v=>Math.Round(v*304.8,2))));
                }
                measured.Add(new {key=id,id=e.UniqueId,@class=k,x=a.X*304.8,y=a.Y*304.8,z=a.Z*304.8,
                            u=z.X*304.8,v=z.Y*304.8,w=z.Z*304.8});
                observed.Add(new {id,k,uid=e.UniqueId,mm=Math.Round(err,4),pinned=e.Pinned,
                                  type=e.GetTypeId().Value,level=e.LevelId.Value});
            }
        }
        Verify();
        string status="Read";
        int warnings=0;
        var missing=keys.Except(byKey.Keys).ToArray();
        if(mode!="read"){
            var categories=new[]{BuiltInCategory.OST_Walls,BuiltInCategory.OST_StructuralColumns,
                BuiltInCategory.OST_StructuralFraming,BuiltInCategory.OST_StructuralFoundation,
                BuiltInCategory.OST_Floors,BuiltInCategory.OST_Columns,BuiltInCategory.OST_Roofs,
                BuiltInCategory.OST_GenericModel,BuiltInCategory.OST_Ceilings,BuiltInCategory.OST_Stairs,
                BuiltInCategory.OST_Doors,BuiltInCategory.OST_Windows};
            var own=byKey.Values.Select(el=>el.Id).ToHashSet();
            foreach(var id in missing){
                var b=physical[id];
                if(classes[id]=="door"||classes[id]=="window")continue;
                var region=new Outline(new XYZ(b[0],b[1],b[2]),new XYZ(b[3],b[4],b[5]));
                foreach(var e in new FilteredElementCollector(d).WhereElementIsNotElementType()
                       .WherePasses(new ElementMulticategoryFilter(categories))
                       .WherePasses(new BoundingBoxIntersectsFilter(region))){
                    if(!own.Contains(e.Id))Check(!Over(b,Box(e)),"Zona occupata "+id+" da "+e.Id.Value);
                }
            }
            permit.State(string.Join(";",byKey.OrderBy(kv=>kv.Key).Select(kv=>kv.Key+"="+kv.Value.UniqueId)));
            if(mode=="preview")return permit.Preview(new {missing,existing=byKey.Count,batch,types});
        }
        if(missing.Length>0 && mode=="apply"){
            permit.Fresh();
            var previous=Vincolo.Warnings(d);
            using(var tx=new Transaction(d,"BIM3 "+batch)) {
                Check(tx.Start()==TransactionStatus.Started,"Avvio");
                var opt=tx.GetFailureHandlingOptions();
                opt.SetFailuresPreprocessor(new RvtMcp.Plugin.SafeFailuresPreprocessor());
                opt.SetClearAfterRollback(true);
                tx.SetFailureHandlingOptions(opt);
                try {
                    var patches=new Dictionary<string,FloorType>();
                    foreach(var row in rows) {
                        string id=row.Value<string>("id"),k=row.Value<string>("kind");
                        if(byKey.ContainsKey(id))continue;
                        var b=boxes[id];
                        Element e;
                        Level level=k=="slab"||k=="beam"?top:bottom;
                        var y=(b[1]+b[4])/2;
                        if(k=="slab"||k=="footing") {
                            var ft=(FloorType)symbols[id];
                            double width=b[5]-b[2];
                            var cs=ft.GetCompoundStructure();
                            Check(cs!=null && width>0 && ft.IsFoundationSlab==(k=="footing"),"Tipo solaio");
                            if(Math.Abs(cs.GetWidth()-width)>1e-6) {
                                string label="BIM32-"+ft.Id.Value+"-"+k+"-"+Math.Round(width*304.8);
                                if(!patches.TryGetValue(label,out ft)) {
                                    Check(cs.LayerCount==1,"Spessore multistrato");
                                    ft=(FloorType)symbols[id].Duplicate(label);
                                    cs.SetLayerWidth(0,width);
                                    ft.SetCompoundStructure(cs);
                                    patches.Add(label,ft);
                                }
                            }
                            symbols[id]=ft;
                            e=Floor.Create(d,new List<CurveLoop>{Rect(b)},ft.Id,level.Id);
                            Set(e,BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM,b[5]-level.ProjectElevation);
                            var structural=e.get_Parameter(BuiltInParameter.FLOOR_PARAM_IS_STRUCTURAL);
                            if(structural!=null && !structural.IsReadOnly) structural.Set(1);
                        } else if(k=="wall") {
                            var wall=(WallType)symbols[id];

                            var line=Y(row)?Line.CreateBound(new XYZ((b[0]+b[3])/2,b[1],b[2]),
                                new XYZ((b[0]+b[3])/2,b[4],b[2])):Line.CreateBound(new XYZ(b[0],y,b[2]),new XYZ(b[3],y,b[2]));
                            e=Wall.Create(d,line,wall.Id,bottom.Id,b[5]-b[2],b[2]-bottom.ProjectElevation,false,false);
                        } else {
                            var sym=(FamilySymbol)symbols[id];
                            if(!sym.IsActive) {sym.Activate();d.Regenerate();}
                            if(k=="column") {
                                e=d.Create.NewFamilyInstance(new XYZ(b[0],y,b[2]),sym,bottom,StructuralType.Column);
                                Vincolo.Param(e,BuiltInParameter.FAMILY_TOP_LEVEL_PARAM,StorageType.ElementId).Set(top.Id);
                                Set(e,BuiltInParameter.FAMILY_BASE_LEVEL_OFFSET_PARAM,b[2]-bottom.ProjectElevation);
                                Set(e,BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM,b[5]-top.ProjectElevation);
                            } else if(k=="beam") {
                                var line=Y(row)?Line.CreateBound(new XYZ((b[0]+b[3])/2,b[1],b[2]),
                                new XYZ((b[0]+b[3])/2,b[4],b[2])):Line.CreateBound(new XYZ(b[0],y,b[2]),new XYZ(b[3],y,b[5]));
                                e=d.Create.NewFamilyInstance(line,sym,top,StructuralType.Beam);
                            } else {
                                var host=(Wall)byKey[row.Value<string>("parent")];
                                var pos=new XYZ((b[0]+b[3])/2,y,b[2]);
                                e=d.Create.NewFamilyInstance(pos,sym,host,bottom,StructuralType.NonStructural);
                                if(k=="window") Set(e,BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM,b[2]-bottom.ProjectElevation);
                            }
                        }
                        Check(Vincolo.Param(e,BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set(prefix+id),"Chiave");
                        byKey.Add(id,e);
                    }
                    d.Regenerate();
                    Verify();
                    permit.Fresh();
                    status=tx.Commit().ToString();
                    Check(status=="Committed","Commit "+status);
                } catch {
                    if(tx.GetStatus()==TransactionStatus.Started)tx.RollBack();
                    throw;
                }
            }
            Verify();
            warnings=Vincolo.NewWarnings(d,previous,missing.Select(id=>byKey[id]));
        }
        Check(byKey.Count==keys.Count,"Lotto incompleto "+string.Join(",",missing));
        return new {status,observed,delta=new {frame=batch,unit="mm",rows=measured},warnings};
    }
}
