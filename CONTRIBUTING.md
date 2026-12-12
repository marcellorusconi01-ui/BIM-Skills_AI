# Contributi e rilasci

## Proporre una modifica

1. Parti da `main` aggiornato e crea un branch.

   ```powershell
   git switch main
   git pull --ff-only origin main
   git switch -c modifica/descrizione
   ```

2. Usa esempi sintetici. Prima del commit controlla `git status --short` e `git diff --cached`. Tieni fuori dal repository credenziali, configurazioni MCP, cronologie, percorsi personali, deleghe di scrittura, risultati di progetto e modelli BIM.
3. Esegui i test pertinenti. Includi nella pull request i comandi eseguiti e gli eventuali test da ripetere su Revit o Allplan.
4. Pubblica il branch con `git push -u origin HEAD` e apri una pull request verso `main`. Il responsabile approva e integra dopo la revisione.

## Test su Windows

Per eseguire tutte le regressioni Python, usa Python 3.13 con IfcOpenShell in un ambiente virtuale. Imposta i percorsi a partire dalla radice del repository.

```powershell
py -3.13 -m venv .venv
$qa = '.\.venv\Scripts\python.exe'
& $qa -m pip install ifcopenshell
& $qa -B -X utf8 tests/regressione.py
& $qa -B -X utf8 tests/indipendente.py
& $qa -B -X utf8 tests/mutazioni.py
& $qa -B -X utf8 tests/mutazioni_sonnet.py
pwsh -NoProfile -File ./tests/sonnet/collaudo.ps1
```

Il collaudo C# usa stub Revit, PowerShell 7, .NET 8 e Newtonsoft.Json. La [prova Allplan in sola lettura](tests/mcp-allplan/README.md) richiede una copia temporanea aperta nell'host. `tests/riscontri.py` accetta una cartella locale di esportazioni di prova, da conservare fuori dal repository. La [procedura BIM di aggiornamento](skills/bim-core/references/aggiornamento.md) descrive i controlli tecnici per modifiche alle Skill.

## Pubblicare una versione stabile

1. Il responsabile aggiorna versione e tag nel README tramite pull request. Dopo il merge, esegue le regressioni sul commit da rilasciare e verifica che tutti i commit e i file in pubblicazione siano adatti a un repository pubblico.
2. Crea un nuovo tag annotato sul commit approvato di `main` e pubblica il singolo tag. Esempio per v3.2.2.

   ```powershell
   git fetch origin main
   git tag -a bim-windows-v3.2.2 origin/main -m "BIM Skills v3.2.2"
   git push origin refs/tags/bim-windows-v3.2.2
   ```

3. Comunica il nuovo tag al team. Per correggere una versione già distribuita, crea un nuovo tag con un numero di versione superiore.

Nelle impostazioni GitHub, proteggi `main` con pull request e almeno una revisione, impedendo force push e cancellazione. Proteggi i tag `bim-windows-v*` da modifica e cancellazione.
