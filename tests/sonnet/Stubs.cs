// Stub minimi scritti dal revisore: NON sono la Revit API, servono solo a eseguire la logica degli script.
using System; using System.Collections; using System.Collections.Generic; using System.Linq;
namespace RvtMcp.Plugin { public class SafeFailuresPreprocessor {} }
namespace Autodesk.Revit.UI {
 public class UIApplication { public App Application=new App(); public UIDoc ActiveUIDocument=new UIDoc(); }
 public class App { public string VersionNumber="2025"; public string VersionBuild="stub"; }
 public class UIDoc { public Autodesk.Revit.DB.Document Document=new Autodesk.Revit.DB.Document(); } }
namespace Autodesk.Revit.DB.Structure { public enum StructuralType { NonStructural, Column, Beam, Footing } }
namespace Autodesk.Revit.DB {
 public enum BuiltInCategory { OST_StructuralColumns=1, OST_StructuralFraming, OST_Floors, OST_StructuralFoundation, OST_Walls, OST_Doors, OST_Windows,OST_Columns,OST_Roofs,OST_GenericModel,OST_Ceilings,OST_Stairs }
 public enum BuiltInParameter { ALL_MODEL_INSTANCE_COMMENTS, FLOOR_HEIGHTABOVELEVEL_PARAM, FLOOR_PARAM_IS_STRUCTURAL, FAMILY_TOP_LEVEL_PARAM, FAMILY_BASE_LEVEL_PARAM, FAMILY_BASE_LEVEL_OFFSET_PARAM, FAMILY_TOP_LEVEL_OFFSET_PARAM, DOOR_WIDTH, DOOR_HEIGHT, INSTANCE_SILL_HEIGHT_PARAM, WALL_USER_HEIGHT_PARAM, INSTANCE_REFERENCE_LEVEL_PARAM }
 public class ElementId { public long Value; public ElementId(long v){Value=v;} public static ElementId InvalidElementId=new ElementId(-1); }
 public class Category { public ElementId Id; public string Name="c"; }
 public enum StorageType { Double, ElementId, Integer, String }
 public class Parameter { public bool HasValue=true; public StorageType StorageType; public double D; public string S; public ElementId E; public bool IsReadOnly; public double AsDouble()=>D; public string AsString()=>S; public ElementId AsElementId()=>E;
   public bool Set(double v){D=v;return true;} public bool Set(string v){S=v;return true;} public bool Set(int v){D=v;return true;} public bool Set(ElementId v){E=v;return true;} }
 public class Location {} public class LocationCurve:Location { public Curve Curve; } public class LocationPoint:Location { public double Rotation; public XYZ Point; }
 public class Element { public Guid VersionGuid=Guid.NewGuid(); public HashSet<BuiltInParameter> Missing=new(); public string Name;
   public object GetGeometryObjectFromReference(Reference r)=>r.Face; public string UniqueId=Guid.NewGuid().ToString(); public ElementId Id=new ElementId(0), LevelId=new ElementId(0), GroupId=ElementId.InvalidElementId, TypeId=new ElementId(0); public Category Category; public bool Pinned; public Location Location; public XYZ Min, Max;
   public Dictionary<BuiltInParameter,Parameter> P=new(); public Parameter get_Parameter(BuiltInParameter p){ if(Missing.Contains(p))return null; if(!P.ContainsKey(p))P[p]=new Parameter(); return P[p]; }
   public ElementId GetTypeId()=>TypeId; public virtual BoundingBoxXYZ get_BoundingBox(object v)=>new BoundingBoxXYZ{Min=Min,Max=Max}; public virtual GeometryElement get_Geometry(Options o)=>new(); }
 public class ElementType:Element { public Document Doc; public ElementType Duplicate(string n){ if(Doc.TypeNames.Contains(n)) throw new ArgumentException("name already in use: "+n); Doc.TypeNames.Add(n); var f=new FloorType{Doc=Doc,Name=n,Category=Category,IsFoundationSlab=((FloorType)this).IsFoundationSlab,Width=((FloorType)this).Width}; Doc.Add(f); return f; } }
 public class CompoundStructure { public int VariableLayerIndex=-1; public ElementId GetMaterialId(int i)=>ElementId.InvalidElementId; public int GetLayerFunction(int i)=>1; public double W; public int LayerCount=1; public double GetWidth()=>W; public void SetLayerWidth(int i,double w){W=w;} }
 public class FloorType:ElementType { public double Width; public bool IsFoundationSlab; public CompoundStructure GetCompoundStructure()=>new CompoundStructure{W=Width}; public void SetCompoundStructure(CompoundStructure c){Width=c.W;} }
 public enum WallKind {Basic} public class WallType:ElementType { public WallKind Kind=WallKind.Basic; public double Width; }
 public enum FamilyPlacementType {OneLevelBasedHosted}
 public class Family { public string Name="Test family"; public FamilyPlacementType FamilyPlacementType=FamilyPlacementType.OneLevelBasedHosted; }
 public class FamilySymbol:ElementType { public Family Family=new Family(); public List<Parameter> GetParameters(string n)=>new(){new Parameter{D=(n=="d"?500:300)/304.8}}; public bool IsActive=true; public void Activate(){IsActive=true;} }
 public class Level:Element { public double ProjectElevation; }
 public class XYZ { public bool IsAlmostEqualTo(XYZ p)=>(this-p).DotProduct(this-p)<1e-14; public double X,Y,Z; public XYZ(double x,double y,double z){X=x;Y=y;Z=z;} public static XYZ BasisZ=new XYZ(0,0,1);
   public static XYZ operator+(XYZ a,XYZ b)=>new(a.X+b.X,a.Y+b.Y,a.Z+b.Z); public static XYZ operator-(XYZ a,XYZ b)=>new(a.X-b.X,a.Y-b.Y,a.Z-b.Z); public static XYZ operator*(XYZ a,double k)=>new(a.X*k,a.Y*k,a.Z*k);
   public double DotProduct(XYZ b)=>X*b.X+Y*b.Y+Z*b.Z; public XYZ CrossProduct(XYZ b)=>new(Y*b.Z-Z*b.Y,Z*b.X-X*b.Z,X*b.Y-Y*b.X); }
 public class Curve { public XYZ A,B; public XYZ GetEndPoint(int i)=>i==0?A:B; }
 public class Line:Curve { public static Line CreateBound(XYZ a,XYZ b)=>new Line{A=a,B=b}; public double Length=>Math.Sqrt((B-A).DotProduct(B-A)); public XYZ Direction=>(B-A)*(1/Length); }
 public class CurveLoop { public List<Curve> C=new(); public void Append(Curve c)=>C.Add(c); }
 public class Floor:Element { public static Floor Create(Document d,IList<CurveLoop> l,ElementId type,ElementId level){ var t=(FloorType)d.ById(type.Value); var lv=(Level)d.ById(level.Value); var pts=l[0].C.Select(c=>c.A).ToList();
     var e=new Floor{TypeId=type,LevelId=level,Category=t.Category}; e.Min=new XYZ(pts.Min(p=>p.X),pts.Min(p=>p.Y),0); e.Max=new XYZ(pts.Max(p=>p.X),pts.Max(p=>p.Y),0); e.Level=lv; e.Th=t.Width; d.Add(e); return e; } public Level Level; public double Th; public override BoundingBoxXYZ get_BoundingBox(object v){var top=Level.ProjectElevation+get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).D; return new BoundingBoxXYZ{Min=new XYZ(Min.X,Min.Y,top-Th),Max=new XYZ(Max.X,Max.Y,top)};} }
 public class Wall:Element { public static Wall Create(Document d,Curve c,ElementId type,ElementId level,double h,double off,bool f,bool s){ var t=(WallType)d.ById(type.Value); var lv=(Level)d.ById(level.Value); var e=new Wall{TypeId=type,LevelId=level,Category=t.Category,Location=new LocationCurve{Curve=c}};
     var z=lv.ProjectElevation+off; e.Min=new XYZ(c.A.X,c.A.Y-t.Width/2,z); e.Max=new XYZ(c.B.X,c.A.Y+t.Width/2,z+h); d.Add(e); return e; } }
 public class FamilyInstance:Element { public Element Host; public FamilySymbol Symbol; public double Cut;
   public override GeometryElement get_Geometry(Options o){var b=get_BoundingBox(null);return new(){new GeometryInstance{Nested=new(){new Solid{Edges=new(){new Edge{Points=new(){b.Min,b.Max}}}}}}};}
   public override BoundingBoxXYZ get_BoundingBox(object v){
     double r=150/304.8;
     if(Location is LocationPoint lp && Host==null){
        var b=(Level)Symbol.Doc.GetElement(get_Parameter(BuiltInParameter.FAMILY_BASE_LEVEL_PARAM).E);
        var t=(Level)Symbol.Doc.GetElement(get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM).E);
        return new BoundingBoxXYZ{Min=new XYZ(lp.Point.X-r,lp.Point.Y-r,b.ProjectElevation+get_Parameter(BuiltInParameter.FAMILY_BASE_LEVEL_OFFSET_PARAM).D),
        Max=new XYZ(lp.Point.X+r,lp.Point.Y+r,t.ProjectElevation+get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM).D-Cut)};
     }
     if(Location is LocationCurve)return new BoundingBoxXYZ{Min=new XYZ(Min.X,Min.Y-r,Min.Z-500/304.8),Max=new XYZ(Max.X,Max.Y+r,Max.Z)};
     return base.get_BoundingBox(v);
   }
 }
 public class Creator { public Document D;
   FamilyInstance Make(FamilySymbol s,Location l,Level lv,Element host){ var e=new FamilyInstance{Symbol=s,TypeId=s.Id,Category=s.Category,Location=l,LevelId=lv.Id,Host=host}; D.Add(e); return e; }
   public FamilyInstance NewFamilyInstance(XYZ p,FamilySymbol s,Level lv,Autodesk.Revit.DB.Structure.StructuralType t){ var e=Make(s,new LocationPoint{Point=p},lv,null); e.get_Parameter(BuiltInParameter.FAMILY_BASE_LEVEL_PARAM).StorageType=StorageType.ElementId;e.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM).StorageType=StorageType.ElementId;e.get_Parameter(BuiltInParameter.FAMILY_BASE_LEVEL_PARAM).E=lv.Id; e.Min=p; e.Max=p; return e; }
   public FamilyInstance NewFamilyInstance(Curve c,FamilySymbol s,Level lv,Autodesk.Revit.DB.Structure.StructuralType t){ var e=Make(s,new LocationCurve{Curve=c},lv,null); e.get_Parameter(BuiltInParameter.INSTANCE_REFERENCE_LEVEL_PARAM).StorageType=StorageType.ElementId;e.get_Parameter(BuiltInParameter.INSTANCE_REFERENCE_LEVEL_PARAM).E=lv.Id;e.Min=c.A; e.Max=c.B; return e; }
   public FamilyInstance NewFamilyInstance(XYZ p,FamilySymbol s,Element host,Level lv,Autodesk.Revit.DB.Structure.StructuralType t){ var e=Make(s,new LocationPoint{Point=p},lv,host); e.Min=new XYZ(p.X,p.Y-.3,p.Z); e.Max=new XYZ(p.X,p.Y+.3,p.Z+7); return e; }
   public Dimension NewDimension(ViewSection v,Line l,ReferenceArray r)=>new Dimension(); }
 public class FailureDefinitionId {public Guid Guid;}
 public class FailureMessage {
  public Guid Key=Guid.NewGuid(); public List<ElementId> Ids=new();
  public FailureDefinitionId GetFailureDefinitionId()=>new(){Guid=Key};
  public ICollection<ElementId> GetFailingElements()=>Ids;
  public ICollection<ElementId> GetAdditionalElements()=>new List<ElementId>();
 }
 public class Document { public string PathName=System.IO.Path.GetFullPath("a.rvt"); public Element ProjectInformation=new Element{UniqueId="PRJ"}; public bool IsWorkshared,IsFamilyDocument,IsModifiable,IsReadOnly; public List<Element> All=new(); public HashSet<string> TypeNames=new(); long next=100; public Creator Create; public int Commits;
   public Document(){Create=new Creator{D=this};} public T Add<T>(T e) where T:Element { e.Id=new ElementId(next++); All.Add(e); return e; }
   public Element ById(long v)=>All.FirstOrDefault(e=>e.Id.Value==v); public Element GetElement(string u)=>All.FirstOrDefault(e=>e.UniqueId==u); public Element GetElement(ElementId i)=>ById(i.Value); public void Regenerate(){OnRegenerate?.Invoke();} public List<FailureMessage> Warnings=new(); public IList<FailureMessage> GetWarnings()=>Warnings; public Action OnRegenerate; }
 public class Outline { public XYZ A,B; public Outline(XYZ a,XYZ b){A=a;B=b;} }
 public class ElementFilter { public Func<Element,bool> F; }
 public class ElementMulticategoryFilter:ElementFilter { public ElementMulticategoryFilter(IList<BuiltInCategory> c){F=e=>e.Category!=null&&c.Any(x=>(long)x==e.Category.Id.Value);} }
 // Semantica assunta: intersezione dei bounding box (inclusiva), come documentata per BoundingBoxIntersectsFilter.
 public class BoundingBoxIntersectsFilter:ElementFilter { public BoundingBoxIntersectsFilter(Outline o){F=e=>{ if(e.Min==null)return false; var mn=e.Min; var mx=e.Max; if(e is Floor fl){var top=fl.Level.ProjectElevation+fl.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).D; mn=new XYZ(mn.X,mn.Y,top-fl.Th); mx=new XYZ(mx.X,mx.Y,top);} if(e is FamilyInstance fi && fi.Location is LocationPoint lp && fi.Host==null){ mx=new XYZ(mx.X,mx.Y,mx.Z); } return mn.X<=o.B.X&&mx.X>=o.A.X&&mn.Y<=o.B.Y&&mx.Y>=o.A.Y&&mn.Z<=o.B.Z&&mx.Z>=o.A.Z;};} }
 public class FilteredElementCollector:IEnumerable<Element> { IEnumerable<Element> s; public FilteredElementCollector(Document d){s=d.All.Where(e=>true);} public FilteredElementCollector OfCategory(BuiltInCategory c){s=s.Where(e=>e.Category!=null&&e.Category.Id.Value==(long)c);return this;}
   public FilteredElementCollector OfClass(Type t){s=s.Where(t.IsInstanceOfType);return this;} public FilteredElementCollector WhereElementIsNotElementType(){s=s.Where(e=>!(e is ElementType)&&!(e is Level));return this;} public FilteredElementCollector WherePasses(ElementFilter f){s=s.Where(f.F);return this;} public int GetElementCount()=>s.Count();
   public IEnumerator<Element> GetEnumerator()=>s.ToList().GetEnumerator(); IEnumerator IEnumerable.GetEnumerator()=>GetEnumerator(); }
 public enum TransactionStatus { Started, Committed, RolledBack, Pending }
 public class FailureHandlingOptions { public void SetFailuresPreprocessor(object o){} public void SetClearAfterRollback(bool b){} }
 public class Transaction:IDisposable { Document d; TransactionStatus s; List<Element> snap; public Transaction(Document d,string n){this.d=d;} public TransactionStatus Start(){snap=d.All.ToList();return s=TransactionStatus.Started;} public FailureHandlingOptions GetFailureHandlingOptions()=>new(); public void SetFailureHandlingOptions(FailureHandlingOptions o){}
   public TransactionStatus Commit(){d.Commits++;return s=TransactionStatus.Committed;} public TransactionStatus RollBack(){d.All=snap;return s=TransactionStatus.RolledBack;} public TransactionStatus GetStatus()=>s; public void Dispose(){} }
 public class BoundingBoxXYZ { public bool Enabled=true; public XYZ Min,Max; public Transform Transform; }
 public class Transform { public Transform Inverse=>this; public XYZ BasisX,BasisY,BasisZ,Origin; public static Transform Identity=>new(); public XYZ OfPoint(XYZ p)=>p; }
 public class ViewFamilyType:Element { public ViewFamily ViewFamily; } public enum ViewFamily { Section }
 public enum ViewType {Section}
 public class ViewSection:Element { public bool IsTemplate,CropBoxActive; public ViewType ViewType; public BoundingBoxXYZ CropBox=new(){Transform=new()}; public XYZ UpDirection; public int Scale; public XYZ Origin=new(0,0,0), ViewDirection=new(0,0,1); public static ViewSection CreateSection(Document d,ElementId t,BoundingBoxXYZ b)=>d.Add(new ViewSection()); }
 public enum ViewDetailLevel{Fine}
 public class GeometryObject {}
 public class GeometryElement:List<GeometryObject> {}
 public class GeometryInstance:GeometryObject {public GeometryElement Nested; public GeometryElement GetInstanceGeometry()=>Nested;}
 public class Edge { public List<XYZ> Points;public IList<XYZ> Tessellate()=>Points;}
 public class Options {public ViewDetailLevel DetailLevel; public bool ComputeReferences; } public class Reference { public ElementId ElementId; public PlanarFace Face; public string Stable; public string ConvertToStableRepresentation(Document d)=>Stable; } public class ReferenceArray { public void Append(Reference r){} }
 public class Solid:GeometryObject {public double Volume=1;public List<Edge> Edges=new(); public IEnumerable<Face> Faces=new Face[0]; } public class Face {} public class PlanarFace:Face { public XYZ FaceNormal,Origin; public Reference Reference; }
 public class Dimension:Element { public ElementId OwnerViewId; public string ValueOverride; public double? Value=0; public ReferenceArr References=new(); } public class ReferenceArr:List<Reference> { public int Size=>Count; }
}
