"""Offline LandXML 1.2 TIN check. Python 3.10+ stdlib, read-only."""
import argparse
import csv
import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


from decimal import Decimal
from fractions import Fraction


def exact(token):
    if len(token)>128 or "_" in token:
        raise ValueError("precisione")
    v = Decimal(token)
    if not v.is_finite() or abs(v.as_tuple().exponent)>100 or abs(v)>=10**12:
        raise ValueError("coordinate non valide")
    return Fraction(v)


def triple(fields):
    x, y, z = map(exact, fields)
    return x, y, z


def read_tin(path, name, unit):
    root = ET.parse(path).getroot()
    ns = "{http://www.landxml.org/schema/LandXML-1.2}"
    if root.tag != ns + "LandXML" or root.get("version") != "1.2":
        raise ValueError("richiesto LandXML 1.2")
    for e in root.iter():
        e.tag = e.tag.removeprefix(ns)
    units = root.findall("Units/*")
    if len(units) != 1 or units[0].get("linearUnit") != unit:
        raise ValueError("linearUnit discordante")
    surfaces = [s for s in root.findall("Surfaces/Surface") if name is None or s.get("name") == name]
    if len(surfaces) != 1:
        raise ValueError("specificare una sola superficie con --surface")
    defs = surfaces[0].findall("Definition")
    if len(defs) != 1 or defs[0].get("surfType") != "TIN":
        raise ValueError("richiesta una Definition TIN")
    tin = defs[0]
    points, seen_xy = {}, set()
    for p in tin.findall("Pnts/P"):
        key = p.get("id")
        y, x, z = triple((p.text or "").split())
        if not key or key in points or (x, y) in seen_xy:
            raise ValueError("id mancante/duplicato o XY ripetuto")
        points[key] = (x, y, z)
        seen_xy.add((x, y))
    faces, edges, visited = [], Counter(), set()
    for f in tin.findall("Faces/F"):
        if f.get("i", "0") not in ("0", "false"):
            raise ValueError("facce invisibili o flag i non supportato: isolare il dominio")
        a, b, c = ids = (f.text or "").split()
        key = tuple(sorted(ids))
        if key in visited or not all(i in points for i in ids):
            raise ValueError("faccia doppia o riferimento inesistente")
        visited.add(key)
        for edge in ((a,b), (b,c), (c,a)):
            edges[tuple(sorted(edge))] += 1
        (x,y,z), (xb,yb,zb), (xc,yc,zc) = [points[i] for i in ids]
        u,v,w,t = xb-x, yb-y, xc-x, yc-y
        det = u*t-v*w
        if not det:
            raise ValueError("triangolo degenere in XY")
        # Il filtro monotono in double può solo aggiungere candidati.
        box = tuple(map(float,(min(x,xb,xc),min(y,yb,yc),max(x,xb,xc),max(y,yb,yc))))
        faces.append((box,x,y,z,u,v,w,t,zb-z,zc-z,det))
    if not faces or max(edges.values()) > 2:
        raise ValueError("TIN vuoto o lato con più di due facce")
    return points, faces, sum(n == 1 for n in edges.values())


def height(faces, px, py):
    values = []
    fx,fy = float(px),float(py)
    for (x0,y0,x1,y1),x,y,z,u,v,w,t,dz1,dz2,det in faces:
        if not (x0 <= fx <= x1 and y0 <= fy <= y1):
            continue
        a = ((px-x)*t - (py-y)*w)/det
        b = ((py-y)*u - (px-x)*v)/det
        if min(a,b,1-a-b) >= 0:
            values.append(z + a*dz1 + b*dz2)
    if not values:
        return None
    if max(values) != min(values):
        raise ValueError("quota multivalore sul campione")
    return values[0]


def run(args):
    pts, faces, border = read_tin(args.landxml, args.surface, args.unit)
    tol = exact(args.tol)
    if tol < 0:
        raise ValueError("tolleranza Z non valida")
    sample, gaps, count, outside, failed = [], [], 0, 0, 0
    with Path(args.csv).open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, []) != ["x","y","z"]:
            raise ValueError("richiesta intestazione x,y,z")
        for values in rows:
            if not values:
                continue
            x,y,z = triple(values)
            count += 1
            computed = height(faces, x, y)
            if computed is None:
                outside += 1
                gap = None
            else:
                gap = z-computed
                gaps.append(float(abs(gap)))
                if abs(gap) <= tol:
                    continue
                failed += 1
            if len(sample) < 8:
                sample.append(dict(line=rows.line_num, dz=None if gap is None else float(gap)))
    if not count:
        raise ValueError("nessun caposaldo")
    print(json.dumps(dict(unit=args.unit, vertices=len(pts), triangles=len(faces),
                          boundary_edges=border, checks=count, outside=outside, failed=failed,
                          max_abs=max(gaps,default=None), mae=math.fsum(gaps)/len(gaps) if gaps else None,
                          sample=sample), allow_nan=False))
    return int(bool(failed or outside))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("landxml")
    p.add_argument("csv")
    p.add_argument("--surface")
    p.add_argument("--unit", required=True, choices=["meter","millimeter","centimeter","foot","USSurveyFoot"])
    p.add_argument("--tol", required=True)
    try:
        sys.exit(run(p.parse_args()))
    except (ValueError, ArithmeticError, csv.Error, ET.ParseError, OSError) as exc:
        print(json.dumps({"error": str(exc)[:240]}))
        sys.exit(2)
