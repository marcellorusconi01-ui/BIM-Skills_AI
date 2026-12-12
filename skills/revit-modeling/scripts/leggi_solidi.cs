// rvt-mcp send_code_v2. Revit 2025+, RevitAPI/UI, Newtonsoft.Json. Read only.
using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json.Linq;

public static class McpDynamicScript
{
    static IEnumerable<Solid> Solids(GeometryElement g)
    {
        if (g == null) yield break;
        foreach (GeometryObject obj in g)
        {
            var s = obj as Solid;
            if (s != null && s.Faces.Size > 0 && Math.Abs(s.Volume) > 0)
                yield return s;
            var instance = obj as GeometryInstance;
            if (instance != null)
                foreach (var nested in Solids(instance.GetInstanceGeometry()))
                    yield return nested;
        }
    }

    static double Mm(double ft) { return UnitUtils.ConvertFromInternalUnits(ft, UnitTypeId.Millimeters); }
    static double M3(double ft3) { return UnitUtils.ConvertFromInternalUnits(ft3, UnitTypeId.CubicMeters); }

    public static object Run(UIApplication app, JObject data)
    {
        var doc = app.ActiveUIDocument.Document;
        if (String.IsNullOrWhiteSpace(doc.PathName) || data == null ||
            !String.Equals(doc.PathName, (string)data["path"], StringComparison.OrdinalIgnoreCase) ||
            app.Application.VersionNumber != (string)data["year"] || doc.IsFamilyDocument)
            throw new ArgumentException("Verificare path e year del progetto attivo");
        var keys = data["uids"] as JArray;
        if (keys == null || keys.Count < 1 || keys.Count > 64 ||
            keys.Any(k => k.Type != JTokenType.String || String.IsNullOrWhiteSpace((string)k)) ||
            keys.Values<string>().Distinct(StringComparer.OrdinalIgnoreCase).Count() != keys.Count)
            throw new ArgumentException("Richieste 1..64 chiavi UniqueId distinte");
        var elements = keys.Values<string>().Select(k => doc.GetElement(k)).ToList();
        if (elements.Any(e => e == null || e is ElementType || e is RevitLinkInstance))
            throw new ArgumentException("Istanza mancante, tipo o link");
        var options = new Options { DetailLevel = ViewDetailLevel.Fine };
        var rows = new List<object>();
        var overlaps = new List<object>();
        List<Solid> first = null;
        foreach (var e in elements)
        {
            var solids = Solids(e.get_Geometry(options)).ToList();
            var box = e.get_BoundingBox(null);
            var level = e.LevelId;
            if (level == ElementId.InvalidElementId)
            {
                var param = e.get_Parameter(BuiltInParameter.INSTANCE_REFERENCE_LEVEL_PARAM);
                if (param != null && param.StorageType == StorageType.ElementId) level = param.AsElementId();
            }
            rows.Add(new { uid=e.UniqueId, id=e.Id.Value, category=e.Category == null ? null : e.Category.Name,
                typeId=e.GetTypeId().Value, levelId=level.Value, solidCount=solids.Count,
                boxMinMm=box == null ? (double?)null : Mm(box.Min.Z),
                boxMaxMm=box == null ? (double?)null : Mm(box.Max.Z),
                sumM3=solids.Count == 0 ? (double?)null : M3(solids.Sum(s => Math.Abs(s.Volume))) });
            if (first == null) { first = solids; continue; }
            if ((bool?)data["intersect"] != true) continue;
            var status = first.Count == 0 || solids.Count == 0 ? "no_solid" : "computed";
            double volume = 0;
            try
            {
                foreach (var a in first)
                    foreach (var b in solids)
                        using (var common = BooleanOperationsUtils.ExecuteBooleanOperation(a,b,BooleanOperationsType.Intersect))
                            volume += Math.Abs(common.Volume);
            }
            catch (Autodesk.Revit.Exceptions.InvalidOperationException) { status = "kernel_error"; }
            overlaps.Add(new { uid=e.UniqueId, status, sumM3=status == "computed" ? (double?)M3(volume) : null });
        }
        var ids = new HashSet<ElementId>(elements.Select(e=>e.Id));
        var warnings = doc.GetWarnings().Where(w=>w.GetFailingElements().Any(ids.Contains))
            .Select(w=>w.GetFailureDefinitionId().Guid.ToString()).ToList();
        return new { build=app.Application.VersionBuild, rows, overlaps,
                     warningCount=warnings.Count, warningIds=warnings.Distinct().Take(8).ToList() };
    }
}
