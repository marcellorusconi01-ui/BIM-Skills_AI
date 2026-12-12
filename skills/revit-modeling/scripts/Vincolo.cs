
// Append this file to either script before sending it to the Revit 2025 gateway.
internal sealed class Vincolo {
    readonly UIApplication ui;
    readonly Document doc;
    readonly JObject job;
    readonly string file;
    readonly string approval;
    readonly string proof;
    readonly long deadline;
    readonly string slot;
    string state;
    public readonly string Mode;
    static long Now() => DateTimeOffset.UtcNow.ToUnixTimeSeconds();
    static void Check(bool ok,string msg) {
        if(!ok) throw new InvalidOperationException(msg);
    }
    public static string Describe(Element e) {
        var family=e as FamilySymbol ?? (e as FamilyInstance)?.Symbol;
        return family!=null ? family.Family.Name+" / "+family.Name+" ["+e.UniqueId+"]" : e?.UniqueId;
    }
    public static Parameter Param(Element e,BuiltInParameter name,StorageType? type=null) {
        var p=e?.get_Parameter(name);
        Check(p!=null && (!type.HasValue || type.Value==p.StorageType),Describe(e)+" parametro "+name);
        return p;
    }
    public static Dictionary<string,long[]> Warnings(Document d) {
        var result=new Dictionary<string,long[]>();
        foreach(var w in d.GetWarnings()){
            var affected=w.GetFailingElements().Select(i=>i.Value).OrderBy(i=>i).ToArray();
            var other=w.GetAdditionalElements().Select(i=>i.Value).OrderBy(i=>i).ToArray();
            var key=w.GetFailureDefinitionId().Guid+"|"+string.Join(",",affected)+"|"+string.Join(",",other);
            result[key]=affected.Concat(other).ToArray();
        }
        return result;
    }
    public static int NewWarnings(Document d,Dictionary<string,long[]> before,IEnumerable<Element> elements) {
        var ids=elements.Where(x=>x!=null).Select(x=>x.Id.Value).ToHashSet();
        return Warnings(d).Count(x=>!before.ContainsKey(x.Key) && x.Value.Any(ids.Contains));
    }
    public static double Number(JToken t) {
        Check(t!=null && (t.Type==JTokenType.Integer||t.Type==JTokenType.Float)
              && double.IsFinite((double)t),"Numero richiesto");
        return (double)t;
    }
    public static string Text(JToken t) {
        Check(t!=null && t.Type==JTokenType.String && !string.IsNullOrWhiteSpace((string)t),"Testo richiesto");
        return (string)t;
    }
    public Vincolo(UIApplication app,JObject data,params string[] fields) {
        ui=app;
        doc=app.ActiveUIDocument.Document;
        Mode=Text(data["mode"]);
        Check(new[]{"preview","apply","read"}.Contains(Mode),"Modalità esplicita");
        job=(JObject)data.DeepClone();
        job.Remove("mode");
        job.Remove("ticket");
        Check(new HashSet<string>(fields.Concat(new[]{"path","project"})).SetEquals(job.Properties().Select(p=>p.Name))
             && (Mode=="apply")==data.ContainsKey("ticket"),"Schema");
        Check(ui.Application.VersionNumber=="2025" && !doc.IsWorkshared && !doc.IsFamilyDocument
             && !doc.IsModifiable && !doc.IsReadOnly && doc.PathName.Length>0
             && System.IO.Path.IsPathFullyQualified(doc.PathName) && !doc.PathName.StartsWith(@"\\")
             && doc.PathName==Text(job["path"]) && doc.ProjectInformation.UniqueId==Text(job["project"]),"Documento");
        file=doc.PathName+".bim32.json";
        if(Mode=="read")return;
        approval=System.IO.File.ReadAllText(file);
        var grant=JObject.Parse(approval,new JsonLoadSettings{DuplicatePropertyNameHandling=DuplicatePropertyNameHandling.Error});
        Check(grant["approved"]?.Type==JTokenType.Boolean && (bool)grant["approved"]
             && grant["until"]?.Type==JTokenType.Integer && grant["jobs"] is JArray
             && grant["jobs"].Any(x=>JToken.DeepEquals(x,job)),"Ambito non autorizzato");
        deadline=Math.Min((long)grant["until"],Now()+90);
        slot="BIM32:"+doc.PathName;
        proof=Guid.NewGuid().ToString("N");
        if(Mode=="apply"){
            var entry=AppDomain.CurrentDomain.GetData(slot) as string[];
            Check(entry!=null && entry[0]==Text(data["ticket"]) && entry[1]==approval &&
                JToken.DeepEquals(JObject.Parse(entry[2]),job) && entry[4]==doc.GetHashCode().ToString(),"Anteprima assente o diversa");
            deadline=Math.Min(deadline,long.Parse(entry[3]));
            state=entry[5];
            AppDomain.CurrentDomain.SetData(slot,null);
        }
        Fresh();
    }
    public void State(string value) {
        if(Mode=="apply")Check(state==value,"Stato cambiato dopo anteprima");
        state=value;
    }
    public void Fresh() {
        Check(Now()<deadline && ui.ActiveUIDocument.Document.Equals(doc) && doc.PathName==(string)job["path"]
            && doc.ProjectInformation.UniqueId==(string)job["project"] &&
            System.IO.File.ReadAllText(file)==approval,"Scadenza, revoca o cambio documento");
    }
    public object Preview(object info) {
        Check(Mode=="preview","Richiesta anteprima");
        Fresh();
        AppDomain.CurrentDomain.SetData(slot,new[]{proof,approval,job.ToString(),deadline.ToString(),doc.GetHashCode().ToString(),state});
        return new {status="Ready",ticket=proof,until=deadline,info};
    }
}
