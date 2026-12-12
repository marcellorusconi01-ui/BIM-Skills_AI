"""Read-only IFC STEP checks. Python 3.15 + ifcopenshell 0.9.0.post1 tested offline."""
import json
import re
import sys
from pathlib import Path


def check(path, schema, *args):
    import ifcopenshell
    import ifcopenshell.util.unit as units
    import math
    if Path(path).suffix.lower() != ".ifc" or not re.fullmatch("IFC[A-Z0-9_]+", schema):
        raise ValueError("file.ifc schema")
    model = ifcopenshell.open(path)
    errors = []
    counts = {}
    if model.schema_identifier != schema:
        errors.append("schema")
    projects = model.by_type("IfcProject")
    if len(projects) != 1:
        errors.append("project")
    elif not projects[0].UnitsInContext or sum(
        getattr(u, "UnitType", None) == "LENGTHUNIT" for u in projects[0].UnitsInContext.Units
    ) != 1:
        errors.append("length unit")
    scale = None
    if not errors or errors == ["schema"]:
        scale = units.calculate_unit_scale(model)
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError("fattore di scala non valido")
    storeys = model.by_type("IfcBuildingStorey")
    levels = [None if s.Elevation is None or scale is None else round(s.Elevation * scale, 9)
              for s in storeys]
    seen = set()
    bad = []
    for obj in model.by_type("IfcRoot"):
        guid = obj.GlobalId
        if not re.fullmatch(r"[0-3][a-zA-Z0-9_$]{21}", guid or "") or guid in seen:
            bad.append(obj.id())
        seen.add(guid)
    expected_scale = None
    for arg in args:
        cls, value = arg.split("=")
        if cls == "metres_per_unit":
            if expected_scale is not None:
                raise ValueError("metres_per_unit ripetuto")
            expected_scale = float(value)
            if not math.isfinite(expected_scale) or expected_scale <= 0:
                raise ValueError(arg)
            if scale is None or not math.isclose(scale, expected_scale, rel_tol=1e-10):
                errors.append(cls)
            continue
        if not re.fullmatch("Ifc[A-Z][A-Za-z0-9]*", cls) or cls in counts or not value.isdecimal():
            raise ValueError(arg)
        counts[cls] = len(model.by_type(cls))
        if counts[cls] != int(value):
            errors.append(cls)
    print(json.dumps(dict(schema=model.schema_identifier, errors=errors, counts=counts,
                          bad_guid=len(bad), sample=bad[:8], metres_per_unit=scale,
                          storey_count=len(levels), storey_elevations_m=levels[:12])))
    return int(bool(errors or bad))


if __name__ == "__main__":
    try:
        sys.exit(check(*sys.argv[1:]))
    except Exception as exc:
        print(json.dumps({"error": str(exc)[:240]}))
        sys.exit(2)
