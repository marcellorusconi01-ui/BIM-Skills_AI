using System;
using System.Linq;
using System.Collections.Generic;
using Autodesk.Revit.UI;
using Autodesk.Revit.DB;
using Newtonsoft.Json.Linq;

public static class McpDynamicScript {
    static void Check(bool ok,string msg) {
        if(!ok) throw new InvalidOperationException(msg);
    }
    public static object Run(UIApplication app,JObject data) {
        var d=app.ActiveUIDocument.Document;
        string op=Vincolo.Text(data["op"]);
        var permit=new Vincolo(app,data,op=="section"?new[]{"op","uid","name"}:new[]{"op","uid","from","to"});
        var e=d.GetElement(Vincolo.Text(data["uid"]));
        Check(e!=null && !e.Pinned && e.GroupId==ElementId.InvalidElementId,"Oggetto");
        permit.State(e.UniqueId+"|"+e.GetTypeId().Value+"|"+e.VersionGuid);
        bool section=op=="section";
        bool preview=permit.Mode=="preview";
        string name=data.Value<string>("name");
        Parameter p=null;
        double before=0,after=0;
        if(!section) {
            var allowed=new Dictionary<string,BuiltInParameter>{
                {"sill",BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM},
                {"wallHeight",BuiltInParameter.WALL_USER_HEIGHT_PARAM},
                {"columnOffset",BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM}
            };
            Check((op=="wallHeight" && e is Wall) || (op=="sill" && e is FamilyInstance fi && fi.Host is Wall &&
                e.Category.Id.Value==(long)BuiltInCategory.OST_Windows) ||
                (op=="columnOffset" && e.Category.Id.Value==(long)BuiltInCategory.OST_StructuralColumns),"Operazione");
            p=Vincolo.Param(e,allowed[op],StorageType.Double);
            Check(p!=null && !p.IsReadOnly && p.StorageType==StorageType.Double,"Parametro");
            before=Vincolo.Number(data["from"]);
            after=Vincolo.Number(data["to"]);
            Check(double.IsFinite(before) && double.IsFinite(after) && Math.Abs(after)<30000,"Valore");
            Check(op=="columnOffset" || (op=="wallHeight"?after>=100:after>=0),"Quota");
            if(op=="sill"){
                var f=(FamilyInstance)e;
                var bb=f.Host.get_BoundingBox(null);
                var l=(Level)d.GetElement(f.LevelId);
                double z=l.ProjectElevation+after/304.8;
                Check(z>=bb.Min.Z-1e-6 && z+Vincolo.Param(f.Symbol,BuiltInParameter.DOOR_HEIGHT,StorageType.Double).AsDouble()<bb.Max.Z,"Fuori host");
            }
            double actual=p.AsDouble()*304.8;
            if(Math.Abs(actual-after)<0.001) return new {status="Unchanged",actual};
            Check(permit.Mode!="read" && Math.Abs(actual-before)<0.001,"Stato cambiato");
        } else {
            Check(e is Wall && !string.IsNullOrWhiteSpace(name),"Muro o nome");
            var exists=new FilteredElementCollector(d).OfClass(typeof(ViewSection)).Cast<ViewSection>()
                .SingleOrDefault(v=>v.Name==name);
            if(exists!=null){
                var l=(Line)((LocationCurve)e.Location).Curve;
                var q=new FilteredElementCollector(d).OfClass(typeof(Dimension)).Cast<Dimension>()
                    .Single(x=>x.OwnerViewId==exists.Id);
                var box=e.get_BoundingBox(null);
                var center=exists.CropBox.Transform.Inverse.OfPoint((box.Min+box.Max)*0.5);
                Check(!exists.IsTemplate && exists.ViewType==ViewType.Section && exists.Scale==50 &&
                      exists.CropBoxActive && Math.Abs(exists.ViewDirection.DotProduct(l.Direction))<1e-7 &&
                      exists.UpDirection.IsAlmostEqualTo(XYZ.BasisZ) && q.References.Size==2 &&
                      q.References.Cast<Reference>().All(r=>r.ElementId==e.Id &&
                          e.GetGeometryObjectFromReference(r) is PlanarFace face &&
                          Math.Abs(face.FaceNormal.DotProduct(l.Direction))>.99999) &&
                      q.References.Cast<Reference>().Select(r=>r.ConvertToStableRepresentation(d)).Distinct().Count()==2 &&
                      Math.Abs(exists.CropBox.Max.Z-exists.CropBox.Min.Z-6)<0.01 &&
                      Math.Abs(center.Z-(exists.CropBox.Min.Z+exists.CropBox.Max.Z)/2)<0.01 &&
                      string.IsNullOrEmpty(q.ValueOverride) && Math.Abs(q.Value.Value-l.Length)<0.1/304.8 &&
                      Math.Abs(exists.CropBox.Max.X-exists.CropBox.Min.X-l.Length-10)<0.01 &&
                      Math.Abs(exists.CropBox.Max.Y-exists.CropBox.Min.Y-box.Max.Z+box.Min.Z-10)<0.01 &&
                      Math.Abs(center.X-(exists.CropBox.Min.X+exists.CropBox.Max.X)/2)<0.01 &&
                      Math.Abs(center.Y-(exists.CropBox.Min.Y+exists.CropBox.Max.Y)/2)<0.01,"Elaborato divergente");
                return new {status="Existing",exists.UniqueId,dimension=q.UniqueId};
            }
            Check(permit.Mode!="read","Sezione mancante");
        }
        ViewSection view=null;
        Dimension dim=null;
        string status;
        double value;
        permit.Fresh();
        var previous=Vincolo.Warnings(d);
        using(var tx=new Transaction(d,"BIM3 "+op)) {
            Check(tx.Start()==TransactionStatus.Started,"Avvio");
            var options=tx.GetFailureHandlingOptions();
            options.SetFailuresPreprocessor(new RvtMcp.Plugin.SafeFailuresPreprocessor());
            options.SetClearAfterRollback(true);
            tx.SetFailureHandlingOptions(options);
            try {
                if(section) {
                    var line=(Line)((LocationCurve)e.Location).Curve;
                    XYZ dir=line.Direction;
                    Check(Math.Abs(dir.Z)<1e-8,"Direzione");
                    var tr=Transform.Identity;
                    var bb=e.get_BoundingBox(null);
                    tr.BasisX=dir;
                    tr.BasisY=XYZ.BasisZ;
                    tr.BasisZ=dir.CrossProduct(XYZ.BasisZ);
                    tr.Origin=(bb.Min+bb.Max)*0.5-tr.BasisZ*3;
                    var type=new FilteredElementCollector(d).OfClass(typeof(ViewFamilyType)).Cast<ViewFamilyType>()
                        .First(t=>t.ViewFamily==ViewFamily.Section);
                    double w=line.Length/2,h=(bb.Max.Z-bb.Min.Z)/2;
                    view=ViewSection.CreateSection(d,type.Id,new BoundingBoxXYZ{Transform=tr,
                        Min=new XYZ(-w-5,-h-5,0),Max=new XYZ(w+5,h+5,6)});
                    view.Name=name;
                    view.Scale=50;
                    d.Regenerate();
                    var faces=e.get_Geometry(new Options{ComputeReferences=true}).OfType<Solid>()
                        .SelectMany(s=>s.Faces.Cast<Face>()).OfType<PlanarFace>()
                        .Where(f=>Math.Abs(f.FaceNormal.DotProduct(dir))>0.99999)
                        .OrderBy(f=>f.Origin.DotProduct(dir)).ToArray();
                    var refs=new ReferenceArray();
                    refs.Append(faces.First().Reference);
                    refs.Append(faces.Last().Reference);
                    XYZ v=view.Origin;
                    XYZ a=tr.OfPoint(new XYZ(-w,-h-2,0));
                    a-=view.ViewDirection*((a-v).DotProduct(view.ViewDirection));
                    dim=d.Create.NewDimension(view,Line.CreateBound(a,a+dir*line.Length),refs);
                    d.Regenerate();
                    value=dim.Value.Value*304.8;
                    Check(Math.Abs(value-line.Length*304.8)<0.1 && dim.References.Size==2,"Quota");
                } else {
                    Check(p.Set(after/304.8),"Scrittura");
                    d.Regenerate();
                    value=p.AsDouble()*304.8;
                    Check(Math.Abs(value-after)<0.001,"Rilettura");
                }
                permit.Fresh();
                status=(preview?tx.RollBack():tx.Commit()).ToString();
            } catch {
                if(tx.GetStatus()==TransactionStatus.Started)tx.RollBack();
                throw;
            }
        }
        if(preview && status=="RolledBack")return permit.Preview(new {status,value,op,before,after,name});
        Check(status=="Committed","Commit "+status);
        return new {status,value,view=view?.UniqueId,dimension=dim?.UniqueId,
                    actual=section?dim.Value.Value*304.8:p.AsDouble()*304.8,warnings=Vincolo.NewWarnings(d,previous,new Element[]{e,view,dim})};
    }
}
