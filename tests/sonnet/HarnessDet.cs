using System; using System.IO; using Newtonsoft.Json.Linq; using Autodesk.Revit.UI; using Autodesk.Revit.DB;
class H {
 static int Main(){
   var a=new UIApplication();var d=a.ActiveUIDocument.Document;
   var wall=d.Add(new Wall{UniqueId="U",Min=new XYZ(0,0,0),Max=new XYZ(4,1,10),
        Location=new LocationCurve{Curve=Line.CreateBound(new XYZ(0,0,0),new XYZ(4,0,0))}});
   var level=d.Add(new Level());
   var type=d.Add(new FamilySymbol());
   type.get_Parameter(BuiltInParameter.DOOR_HEIGHT).D=1200/304.8;
   var e=d.Add(new FamilyInstance{UniqueId="W",Host=wall,Symbol=type,LevelId=level.Id,
        Category=new Category{Id=new ElementId((long)BuiltInCategory.OST_Windows)}});
   var sill=e.get_Parameter(BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM);sill.D=900/304.8;
   var data=new JObject{["path"]=d.PathName,["project"]="PRJ",["uid"]="W",["op"]="sill",["from"]=900,["to"]=1000};
   var side=d.PathName+".bim32.json";
   File.WriteAllText(side,JObject.FromObject(new{approved=true,until=DateTimeOffset.UtcNow.ToUnixTimeSeconds()+300,jobs=new[]{data}}).ToString());
   int errors=0;
   foreach(var mode in new JToken[]{null,JValue.CreateNull(),false,"apply"}){
     if(mode!=null)data["mode"]=mode;
     try{McpDynamicScript.Run(a,data);errors++;}
     catch(InvalidOperationException ex){
         if(ex.Message!=(mode?.Type==JTokenType.String?"Schema":"Testo richiesto"))throw;
     }
   }
   Console.WriteLine($"R3 commit={d.Commits}, davanzale={Math.Round(sill.D*304.8)}");
   if(d.Commits!=0||Math.Abs(sill.D*304.8-900)>.0001)errors++;
   File.Delete(side);
   var v=d.Add(new ViewSection{Name="S",Scale=50,ViewType=ViewType.Section,CropBoxActive=true,
        UpDirection=XYZ.BasisZ,ViewDirection=new XYZ(0,1,0)});
   v.CropBox.Min=new XYZ(-5,-9.5,2);v.CropBox.Max=new XYZ(9,10.5,8);
   var sec=new JObject{["path"]=d.PathName,["project"]="PRJ",["uid"]=wall.UniqueId,["mode"]="read",["op"]="section",["name"]="S"};
   try{McpDynamicScript.Run(a,sec);errors++;}catch(InvalidOperationException ex){Console.WriteLine("R10 rifiutata sezione senza quota: "+ex.Message);}
   var dim=d.Add(new Dimension{OwnerViewId=v.Id,Value=4});
   foreach(int sign in new[]{-1,1})dim.References.Add(new Reference{ElementId=wall.Id,Stable="f"+sign,Face=new PlanarFace{FaceNormal=new XYZ(sign,0,0)}});
   var valid=JObject.FromObject(McpDynamicScript.Run(a,sec));
   if((string)valid["status"]!="Existing")errors++;
   var other=d.Add(new Wall());
   foreach(var r in dim.References)r.ElementId=other.Id;
   try{McpDynamicScript.Run(a,sec);errors++;}catch(InvalidOperationException ex){
       if(ex.Message!="Elaborato divergente")throw;
       Console.WriteLine("R10 quota corretta accettata, altro muro rifiutato");
   }
   return errors;
 }
}
