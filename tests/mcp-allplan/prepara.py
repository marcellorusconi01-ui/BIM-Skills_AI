"""Generate an isolated inventory test. Never install a PythonPart or change Codex settings."""
import argparse
import ast
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent


def prepare(year, project, active, target):
    project, target = project.resolve(), target.resolve()
    if project.suffix.lower() != '.prj' or project.name.lower() == 'bim_qa_negative.prj':
        raise ValueError('Indicare una copia locale .prj')
    if not 1 <= active <= 999999 or not (project / f'tb{active:06d}.ndw').is_file():
        raise ValueError('Quadro salvato non trovato')
    if target.exists() or project in target.parents:
        raise ValueError('Scegliere una cartella nuova, separata dal progetto')
    pyp, module = {'2024': ('QaRead24.pyp','QaRead24C.py'), '2027': ('A00Check.pyp','A00CheckV2.py')}[year]
    src = (HERE / (module+'.in')).read_text('utf8')
    other = 3 if year == '2024' else 31
    if other == active:
        other = 2
    src = src.replace('@@ACTIVE@@',str(active)).replace('@@OTHER@@',str(other))
    src = src.replace('@@WORK@@',repr(str(target))).replace('@@PROJECT@@',repr(str(project)))
    src += (HERE.parents[1] / 'skills/allplan-modeling/scripts/inventario.py').read_text('utf8')
    ast.parse(src)
    if ET.parse(HERE/pyp).findtext('Script/Name').split(chr(92))[-1] != module:
        raise ValueError('Abbinamento PythonPart errato')
    target.mkdir(parents=True)
    (target/module).write_text(src,'utf8')
    for f in (pyp,'readonly_stdio.py'):
        shutil.copyfile(HERE/f,target/f)
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('versione',choices=['2024','2027'])
    parser.add_argument('copia',type=Path)
    parser.add_argument('quadro',type=int)
    parser.add_argument('destinazione',type=Path)
    args = parser.parse_args()
    print(prepare(args.versione,args.copia,args.quadro,args.destinazione))
