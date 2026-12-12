if __name__=="protocollo":
    from lotto import Path, re, require, read_json, digest, canonical
"""Autorizzazione esterna all'MCP e protocollo locale. Incluso anche nel PythonPart."""
import time
import math
import os
import secrets


def scope(project, version, source, target, rows):
    st = project.stat()
    require(st.st_ino!=0, "Identità cartella indisponibile")
    return dict(project=str(project),directory=str(st.st_dev)+"-"+str(st.st_ino),
                version=version,source=source,target=target,rows=rows)


def permit(conf):
    # Il responsabile registra il digest PRIMA della sessione, fuori dalla cartella del ponte.
    project = Path(conf["project"])
    require(scope(project,conf["version"],conf["source"],conf["target"],conf["rows"])=={k:v for k,v in conf.items() if k!="change"},
            "Identità della copia cambiata")
    key = digest(conf)
    grant = project.parent/(".bim32-"+key+".json")
    require(grant.is_file() and grant.resolve()==grant and not grant.is_symlink(),"Manca autorizzazione "+key)
    g = read_json(grant)
    require(set(g)=={"approved","sha256","until"} and g["approved"] is True and g["sha256"]==key
            and type(g["until"]) is int and time.time()<g["until"],"Revocato o scaduto")
    return g["until"]


def atomic(path,obj):
    tmp = path.with_suffix("."+secrets.token_hex(8)+".tmp")
    with tmp.open("x",encoding="utf8") as file:
        file.write(canonical(obj))
        file.flush()
        os.fsync(file.fileno())
    tmp.replace(path)


def nonce_ok(n):
    return type(n) is str and bool(re.fullmatch("[0-9a-f]{32}",n))


def validate(home,conf,msg):
    n = msg["nonce"]
    require(nonce_ok(n) and set(msg)=={"nonce","hash","mode","created","expiry","ticket"} and
            msg["hash"]==digest(conf) and msg["mode"] in ("apply","read"),"Richiesta")
    require((home/"busy").read_text("ascii")==n and
            read_json(home/(n+".job"))==msg,"Coda o richiesta incoerente")
    require(all(type(msg[k]) in (int,float) and math.isfinite(msg[k]) for k in ("created","expiry"))
            and msg["created"]<=time.time()<msg["expiry"]<=min(msg["created"]+600,permit(conf)),
            "Scaduto")
    if msg["mode"]=="apply":
        require(nonce_ok(msg["ticket"]),"Anteprima")
        receipt = read_json(home/(msg["ticket"]+".preview"))
        require(receipt==dict(hash=msg["hash"],nonce=n,expiry=msg["expiry"]),"Ricevuta anteprima")
    else:
        require(msg["ticket"] is None,"Lettura")
