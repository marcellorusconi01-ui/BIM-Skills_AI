"""Allplan PythonPart helper. Run inside a supported host, never from system Python."""
from collections import Counter
from pathlib import Path


def inventario(coord_input, project, active, backgrounds=()):
    """Read counts only if the expected drawing set and states match exactly."""
    import NemAll_Python_BaseElements as base
    if not isinstance(project, (str, Path)) or not Path(project).is_absolute():
        raise ValueError("Percorso assoluto di progetto richiesto")
    if not isinstance(backgrounds,(tuple,list,set)):
        raise ValueError("Elenco quadri richiesto")
    ids = [active, *backgrounds]
    if any(type(n) is not int or n <= 0 for n in ids) or len(ids) != len(set(ids)):
        raise ValueError("Numeri di quadro non validi o ripetuti")
    files = base.DrawingFileService()
    def check():
        current = base.DrawingFileService.GetActiveFileNumber()
        if current != active:
            raise RuntimeError("Quadro corrente diverso da quello atteso")
        if hasattr(base.DrawingFileService, "GetFullDrawingFileName"):
            actual = Path(base.DrawingFileService.GetFullDrawingFileName(current)).resolve().parent
        else:
            # 2024-2-3. Accept only numbered, saved project drawings.
            import NemAll_Python_AllplanSettings as settings
            actual = Path(settings.AllplanPaths.GetCurPrjPath())
            if not actual.is_absolute() or not (actual / f"tb{current:06d}.ndw").is_file():
                raise RuntimeError("Quadro di progetto salvato non verificabile")
            actual = actual.resolve()
        if actual != Path(project).resolve():
            raise RuntimeError("Progetto inatteso")
        expected = {n:base.DrawingFileLoadState.ActiveBackground for n in backgrounds}
        expected[active] = base.DrawingFileLoadState.ActiveForeground
        state = dict(files.GetFileState())
        if state != expected:
            raise RuntimeError("Stati discordanti: " + str([(n,str(s)) for n,s in state.items()][:20]))
    check()
    document = coord_input.GetInputViewDocument()
    elements = base.ElementsSelectService.SelectAllElements(document)
    counts = Counter(e.GetElementAdapterType().GetTypeName() for e in elements)
    check()
    return dict(active=active, backgrounds=sorted(backgrounds), counts=dict(sorted(counts.items())))
