"""Read-only BIM comparison. Python 3.10+ stdlib. See references/controlli.md."""
import json
import sys
from decimal import Decimal, localcontext
from collections import Counter
from pathlib import Path


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("campo ripetuto")
    return data


def label(x):
    return isinstance(x, str) and x.strip() == x and bool(x)


def number(x):
    return isinstance(x, Decimal) and x.is_finite() and -100 <= x.adjusted() < 20 and len(x.as_tuple().digits) <= 40


def read(path, expected):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                      parse_int=Decimal, parse_float=Decimal)
    fields = {"unit", "frame", "rows"} | ({"tol"} if expected else set())
    if not isinstance(data, dict) or set(data) != fields or data["unit"] not in ("mm", "cm", "m", "ft"):
        raise ValueError("schema/unit")
    if not label(data["frame"]) or not isinstance(data["rows"], list):
        raise ValueError("frame/rows")
    tol = data.get("tol", {})
    if not isinstance(tol, dict) or any(not label(k) or not number(v) or v < 0 for k,v in tol.items()):
        raise ValueError("tol")
    rows = {}
    measures = set()
    ids = set()
    for row in data["rows"]:
        if not isinstance(row, dict) or not label(row.get("key")) or len(row) < 2:
            raise ValueError("riga senza chiave o dati")
        key = row["key"]
        if key in rows:
            raise ValueError("chiave duplicata " + key)
        if "id" in row:
            if not label(row["id"]) or row["id"] in ids:
                raise ValueError("ID non valido o riutilizzato: " + key)
            ids.add(row["id"])
        for k, v in row.items():
            if not label(k) or not (label(v) or number(v) or v is None or type(v) is bool or v==""):
                raise ValueError("campo invalido " + k)
            if k in ("class", "id") and not label(v) or k == "angle" and not number(v):
                raise ValueError(k)
            if number(v):
                measures.add(k)
        rows[key] = row
    if expected and (not rows or measures != set(tol)):
        raise ValueError("atteso vuoto o soglie incoerenti")
    if expected and any(not number(row[k]) for row in rows.values() for k in row.keys() & tol.keys()):
        raise ValueError("misura non numerica")
    return (data["unit"], data["frame"]), rows, tol


def main(a, b):
    frame, planned, tol = read(a, True)
    other, found, _ = read(b, False)
    if frame != other:
        raise ValueError("unit/frame discordanti")
    if any(not number(row[k]) for row in found.values() for k in row.keys() & tol.keys()):
        raise ValueError("misura non numerica")
    counts = Counter()
    sample = []
    for key in sorted(planned.keys() | found.keys()):
        issues = {}
        if key not in planned:
            status = "extra"
        elif key not in found:
            status = "missing"
        else:
            for field, value in planned[key].items():
                actual = found[key].get(field)
                if number(value) and number(actual):
                    with localcontext() as ctx:
                        ctx.prec = 165
                        gap = abs(actual - value)
                        if field == "angle":
                            gap %= 360
                            gap = min(gap, 360-gap)
                    if gap <= tol[field]:
                        continue
                elif field in found[key] and type(actual) is type(value) and actual == value:
                    continue
                issues[field] = [value, actual if field in found[key] else {"missing":True}]
            status = "changed" if issues else "equal"
        counts[status] += 1
        if status != "equal" and len(sample) < 8:
            sample.append([key, status, issues])
    print(json.dumps(dict(counts=counts, sample=sample), default=str))
    return int(counts["equal"] != len(planned) or len(found) != len(planned))


if __name__ == "__main__":
    try:
        if len(sys.argv) != 3:
            raise ValueError("atteso.json letto.json")
        sys.exit(main(*sys.argv[1:]))
    except (OSError, ValueError, ArithmeticError, RecursionError) as err:
        print(json.dumps({"error": str(err)[:240]}))
        sys.exit(2)
