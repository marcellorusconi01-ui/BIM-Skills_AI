"""Read-only XY/Z preflight. Python 3.10+ stdlib. See references/terreno.md."""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction


def value(s):
    if len(s)>128 or "_" in s or "\n" in s or "\r" in s:
        raise ValueError("valore invalido")
    v = Decimal(s)
    if not v.is_finite() or abs(v.adjusted()) > 100 or abs(v.as_tuple().exponent)>150 or len(v.as_tuple().digits) > 40:
        raise ValueError("precisione o valore non supportato")
    return Fraction(v)


def spread_xy(points, tolerance):
    """True iff no closed strip of width tolerance contains every XY point."""
    def cross(a, b, p):
        return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])

    def chain(seq):
        out = []
        for p in seq:
            while len(out) > 1 and cross(out[-2], out[-1], p) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    xy = sorted(set(points))
    hull = chain(xy) + chain(reversed(xy))
    n = len(hull)
    if n < 3:
        return False
    # A minimum-width strip touches a hull edge. The opposing vertex
    # advances monotonically around the CCW hull (rotating calipers).
    j = 1
    for i, a in enumerate(hull):
        b = hull[(i+1) % n]
        while cross(a,b,hull[(j+1) % n]) > cross(a,b,hull[j]):
            j = (j+1) % n
        if cross(a,b,hull[j])**2 <= tolerance**2 * (
                (b[0]-a[0])**2 + (b[1]-a[1])**2):
            return False
    return True


def run(args):
    xy, z = value(args.xy), value(args.z)
    if xy <= 0 or z < 0:
        raise ValueError("xy > 0, z >= 0")
    bins = defaultdict(dict)
    counts, sample = Counter(), []
    total = 0
    with open(args.file, encoding="utf-8-sig", newline="") as src:
        reader = csv.reader(src, strict=True)
        if next(reader, None) != ["x","y","z"]:
            raise ValueError("intestazione x,y,z")
        for row in reader:
            if not row:
                continue
            try:
                x, y, h = map(value, row)
            except (ArithmeticError, ValueError):
                raise ValueError(f"riga {reader.line_num} invalida") from None
            total += 1
            i, j = x//xy, y//xy
            for a in range(i-1, i+2):
                for b in range(j-1, j+2):
                    candidates = []
                    for (px,py,ph),(count,lines) in bins.get((a,b), {}).items():
                        if (x-px)**2+(y-py)**2 <= xy**2:
                            issue = "conflict" if abs(h-ph) > z else "near"
                            counts[issue] += count
                            if len(sample)<8:
                                candidates.extend((line,issue) for line in lines)
                    for line,issue in sorted(candidates)[:8-len(sample)]:
                        sample.append([line,reader.line_num,issue])
            # Una voce per terna esatta. Conserva molteplicità e prime righe per il campione.
            group = bins[i,j].setdefault((x,y,h),[0,[]])
            group[0] += 1
            if len(group[1])<8:
                group[1].append(reader.line_num)
    spread = spread_xy(((x,y) for cell in bins.values() for x,y,_ in cell), xy)
    print(json.dumps(dict(points=total, unit=args.unit, pairs=counts, sample=sample, spread=spread)))
    return int(bool(counts) or not spread)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--unit", required=True, choices=["m","mm","cm","ft"])
    parser.add_argument("--xy", required=True)
    parser.add_argument("--z", required=True)
    try:
        sys.exit(run(parser.parse_args()))
    except (OSError, ValueError, ArithmeticError, csv.Error) as exc:
        print(json.dumps({"error": str(exc)[:240]}))
        sys.exit(2)
