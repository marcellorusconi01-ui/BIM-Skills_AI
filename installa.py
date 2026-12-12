"""Python 3.10+ standard library. Install only the three adjacent skill folders."""
import argparse
import stat
import shutil
import tempfile
from pathlib import Path

NAMES = ("bim-core","revit-modeling","allplan-modeling")


def identical(a, b):
    if b.is_symlink() or not b.is_dir():
        return False
    def inventory(root):
        return {p.relative_to(root) for p in root.rglob("*")
                if "__pycache__" not in p.relative_to(root).parts}
    left,right = inventory(a),inventory(b)
    return left == right and all(not (b/p).is_symlink() and (
        (a/p).is_dir() and (b/p).is_dir() or
        (a/p).is_file() and (b/p).is_file() and (a/p).read_bytes()==(b/p).read_bytes()
    ) for p in left)


def install(home, dry):
    source = Path(__file__).resolve().parent / "skills"
    dest = home / ".agents" / "skills"
    def safe(p):
        try:
            info = p.lstat()
        except FileNotFoundError:
            return
        if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0) & 1024:
            raise ValueError("Link o reparse point: "+str(p))
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(p)
        for child in p.iterdir():
            if child.is_symlink() or getattr(child.lstat(),"st_file_attributes",0) & 1024:
                raise ValueError(child)
            if child.is_dir():
                safe(child)
            elif not child.is_file():
                raise ValueError(child)

    for parent in (dest.parent,dest,source):
        if parent.is_symlink() or (parent.exists() and
                (not parent.is_dir() or getattr(parent.lstat(),"st_file_attributes",0) & 1024)):
            raise ValueError(parent)
    change = []
    for name in NAMES:
        src, target = source/name, dest/name
        safe(src)
        safe(target)
        if not (src/"SKILL.md").is_file() or src.resolve()==target.resolve():
            raise ValueError(src)
        if not identical(src,target):
            change.append(name)
            print("Backup e installazione" if target.exists() else "Nuova",target)
    if not change or dry:
        return
    dest.mkdir(parents=True,exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="bim-stage-",dir=dest.parent))
    backup = None
    moved,placed = [],[]
    try:
        for name in change:
            shutil.copytree(source/name,stage/name,ignore=shutil.ignore_patterns('__pycache__'))
            if not identical(source/name,stage/name):
                raise ValueError(name)
        for name in change:
            if (dest/name).exists():
                if backup is None:
                    backup = Path(tempfile.mkdtemp(prefix="bim-backup-",dir=dest.parent))
                    print("Backup",backup)
                (dest/name).rename(backup/name)
                moved.append(name)
        for name in change:
            (stage/name).rename(dest/name)
            placed.append(name)
        if not all(identical(source/n,dest/n) for n in NAMES):
            raise ValueError("Verifica finale")
    except BaseException as exc:
        errors = []
        for names,start,end in ((placed,dest,stage),(moved,backup,dest)):
            for name in reversed(names):
                try:
                    (start/name).rename(end/name)
                except OSError as err:
                    errors.append(str(err))
        if errors:
            raise RuntimeError(f"Ripristino incompleto da {backup}: {errors}") from exc
        raise
    finally:
        shutil.rmtree(stage,ignore_errors=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dry-run", action="store_true")
    install(Path.home(), p.parse_args().dry_run)
