using System; using System.IO; using System.Linq; using Newtonsoft.Json; using Newtonsoft.Json.Linq; using Autodesk.Revit.UI; using Autodesk.Revit.DB;
class H {
 const double F=304.8;
 static UIApplication App(double doorW=900){ var app=new UIApplication(); var d=app.ActiveUIDocument.Document;
  Level L(string u,double mm)=>d.Add(new Level{UniqueId=u,ProjectElevation=mm/F});
  L("L1",0); L("L2",3000); L("L3",6000);
  Category C(BuiltInCategory c)=>new Category{Id=new ElementId((long)c)};
  void T(ElementType t,string u,BuiltInCategory c){t.UniqueId=u;t.Doc=d;t.Category=C(c);d.Add(t);}
  T(new FamilySymbol(),"col",BuiltInCategory.OST_StructuralColumns); T(new FamilySymbol(),"beam",BuiltInCategory.OST_StructuralFraming);
  T(new FloorType{Width=200/F},"slab",BuiltInCategory.OST_Floors); T(new FloorType{Width=300/F,IsFoundationSlab=true},"foot",BuiltInCategory.OST_StructuralFoundation);
  T(new WallType{Width=200/F},"wall",BuiltInCategory.OST_Walls); var door=new FamilySymbol(); T(door,"door",BuiltInCategory.OST_Doors);
  door.get_Parameter(BuiltInParameter.DOOR_WIDTH).D=doorW/F; door.get_Parameter(BuiltInParameter.DOOR_HEIGHT).D=2100/F; return app; }
 static JObject Data(JToken rows,string mode,string batch="A",string b="L1",string t="L2") => JObject.FromObject(new{path=Path.GetFullPath("a.rvt"),project="PRJ",mode,batch,rows,
   types=new JObject{["base"]=b,["top"]=t,["column"]="col",["beam"]="beam",["slab"]="slab",["footing"]="foot",["wall"]="wall",["door"]="door"}});

 static bool ok=true;
 static void Check(string id,bool pass,string detail) {
   Console.WriteLine((pass?"PASS ":"FAIL ")+id+" "+detail);
   ok&=pass;
 }
 static JObject Run(UIApplication a,JObject payload,bool allow=true){
    var doc=a.ActiveUIDocument.Document;
    var job=(JObject)payload.DeepClone();job.Remove("mode");
    var side=doc.PathName+".bim32.json";
    if(allow)File.WriteAllText(side,JObject.FromObject(new{approved=true,until=DateTimeOffset.UtcNow.ToUnixTimeSeconds()+300,jobs=new[]{job}}).ToString());
    else if(File.Exists(side))File.Delete(side);
    try{
       if((string)payload["mode"]=="apply"){
           var p=(JObject)payload.DeepClone();p["mode"]="preview";
           var before=JObject.FromObject(McpDynamicScript.Run(a,p));
           if((string)before["status"]!="Ready")throw new Exception("Preview non valida");
           payload["ticket"]=before["ticket"];
       }
       return JObject.FromObject(McpDynamicScript.Run(a,payload));
    }catch(Exception ex){return new JObject{["error"]=ex.GetType().Name+" "+ex.Message};}
    finally{if(File.Exists(side))File.Delete(side);}
 }
 static string Result(JObject r)=>(string)(r["status"]??r["error"]);
 static void Main(){
   var j=JObject.Parse(File.ReadAllText("rows.json"));var rows=(JArray)j["rows"];var rows2=(JArray)j["rows2"];
   var a=App(800);
   var r=Run(a,Data(rows,"preview"));
   Check("R2",Result(r).Contains("Famiglia")&&a.ActiveUIDocument.Document.Commits==0,Result(r));
   a=App();
   var q=Data(rows,"preview");
   var x=Run(a,q,false);
   Check("X1",x.ContainsKey("error")&&a.ActiveUIDocument.Document.Commits==0,Result(x));
   r=Run(a,Data(rows,"apply","P1"));
   Check("R1-piano1",Result(r)=="Committed"&&r["observed"].Count()==13,Result(r));
   r=Run(a,Data(rows2,"preview","P2","L2","L3"));
   Check("R1-originale-200mm",Result(r).Contains("Zona occupata"),Result(r));
   var flush=(JArray)rows2.DeepClone();
   foreach(var row in flush.Where(z=>(string)z["kind"]=="column")){row["box"][2]=3200;row["physical"][2]=3200;}
   r=Run(a,Data(flush,"apply","P2","L2","L3"));
   Check("R1-contatto",Result(r)=="Committed" && r["observed"].Count()==7,Result(r));
   a=App();
   var prior=Run(a,Data(rows,"apply","A-1"));
   r=Run(a,Data(rows,"read","A"));
   Check("R6",Result(prior)=="Committed"&&Result(r).Contains("incompleto")&&!Result(r).Contains("duplicato"),Result(r));
   a=App();
   prior=Run(a,Data(rows,"apply"));
   var changed=(JArray)rows.DeepClone();
   changed.First(z=>(string)z["id"]=="W")["box"][5]=2800;
   r=Run(a,Data(changed,"apply"));
   Check("R5-quota",Result(prior)=="Committed"&&Result(r).Contains("Geometria W")&&a.ActiveUIDocument.Document.Commits==1,Result(r));
   var noWalls=new JArray(rows.Where(z=>(string)z["kind"]!="wall"&&(string)z["kind"]!="door"));
   r=Run(a,Data(noWalls,"apply"));
   Check("R5-extra",Result(r).Contains("Extra"),Result(r));
   var doc=a.ActiveUIDocument.Document;
   var door=doc.All.OfType<FamilyInstance>().Single(z=>z.Host!=null);
   doc.All.Remove(door);r=Run(a,Data(rows,"read"));
   Check("R5-mancante",Result(r).Contains("incompleto")&&Result(r).Contains("D"),Result(r));
   r=Run(a,Data(rows,"apply"));
   Check("R5-ripresa",Result(r)=="Committed"&&r["observed"].Count()==13,Result(r));
   doc.All.RemoveAll(e=>e.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).S?.StartsWith("BIM32|")==true);
   r=Run(a,Data(rows,"apply"));Check("R7",Result(r)=="Committed"&&doc.TypeNames.Count==1,Result(r));
   var column=doc.All.OfType<FamilyInstance>().First(z=>z.Host==null&&z.Location is LocationPoint);
   var lp=(LocationPoint)column.Location;
   lp.Rotation=Math.PI/2;
   r=Run(a,Data(rows,"read"));Check("R8-rotazione",Result(r).Contains("Rotazione"),Result(r));
   lp.Rotation=0;column.Cut=10/F;
   r=Run(a,Data(rows,"read"));Check("R8-z",Result(r).Contains("Ingombro"),Result(r));
   column.Cut=0;
   var tid=column.TypeId;column.TypeId=new ElementId(10101);
   r=Run(a,Data(rows,"read"));Check("R8-tipo",Result(r).Contains("Tipo"),Result(r));column.TypeId=tid;
   a=App();doc=a.ActiveUIDocument.Document;
   var al=new JArray(((JArray)j["al"]).Where(z=>(string)z["kind"]=="column"));
   r=Run(a,Data(al,"apply"));Check("R4-originale",r.ContainsKey("error")&&doc.Commits==0,Result(r));
   foreach(var item in al)item["physical"]=item["box"].DeepClone();
   r=Run(a,Data(al,"apply"));Check("R4-assi",Result(r).Contains("Vincoli")&&doc.Commits==0,Result(r));
   doc.OnRegenerate=()=>{foreach(var wall in doc.All.OfType<Wall>())wall.Max.Z+=300/F;};
   r=Run(a,Data(rows,"apply"));
   Check("R4-rollback",Result(r).Contains("Geometria W")&&doc.Commits==0&&!doc.All.OfType<Wall>().Any(),Result(r));
   a=App();doc=a.ActiveUIDocument.Document;
   doc.Warnings.Add(new FailureMessage{Ids=new(){new ElementId(1)}});
   doc.OnRegenerate=()=>{
      if(doc.Warnings.Count>1)return;
      doc.Warnings.Add(new FailureMessage{Ids=new(){new ElementId(2)}});
      doc.Warnings.Add(new FailureMessage{Ids=new(){doc.All.OfType<Wall>().Single().Id}});
   };
   r=Run(a,Data(rows,"apply"));
   Check("R9",Result(r)=="Committed"&&(int)r["warnings"]==1,Result(r)+" "+r["warnings"]);
   a=App();doc=a.ActiveUIDocument.Document;
   doc.GetElement("door").Missing.Add(BuiltInParameter.DOOR_WIDTH);
   r=Run(a,Data(rows,"preview"));Check("R11",Result(r).Contains("DOOR_WIDTH")&&Result(r).Contains("Test family"),Result(r));
   if(!ok)Environment.ExitCode=1;
 }
}
