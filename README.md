# Skill BIM per Codex su Windows

Versione stabile **v3.2.1** · tag Git **`bim-windows-v3.2.1`**

[bim-core](skills/bim-core/SKILL.md) contiene i controlli comuni. [revit-modeling](skills/revit-modeling/SKILL.md) e [allplan-modeling](skills/allplan-modeling/SKILL.md) aggiungono le procedure per i rispettivi host.

## Installazione

Servono Codex, Git per Windows e Python 3.10 o successivo. Il repository è pubblico. Per contribuire da un branch del repository serve un account GitHub con accesso in scrittura.

```powershell
git clone https://github.com/marcellorusconi01-ui/BIM-Skills_AI.git
cd BIM-Skills_AI
git switch --detach bim-windows-v3.2.1
py -3 -B -X utf8 installa.py --dry-run
py -3 -B -X utf8 installa.py
```

L'installatore aggiorna le tre cartelle in `%USERPROFILE%\.agents\skills` e conserva le copie sostituite in `%USERPROFILE%\.agents\bim-backup-*`. Il file di configurazione di Codex e i server MCP restano quelli della postazione. Per usare i comandi nativi servono i collegamenti Revit o Allplan già configurati localmente.

Riapri Codex e verifica che le tre Skill appaiano digitando `$`. Con la CLI Codex nel PATH puoi anche eseguire `py -3 -B -X utf8 catalogo.py`.

## Aggiornamento e ripristino

Nel clone dedicato all'installazione, recupera i tag e seleziona il tag stabile comunicato dal responsabile. L'esempio reinstalla v3.2.1 e vale anche per un ripristino da una versione più recente.

```powershell
git fetch origin --tags
git switch --detach bim-windows-v3.2.1
py -3 -B -X utf8 installa.py --dry-run
py -3 -B -X utf8 installa.py
```

Le personalizzazioni delle tre Skill sono disponibili nel backup mostrato dall'installatore. Per conservarle in futuro, integra quelle condivisibili tramite pull request.

## Contributi e rilasci

Usa un clone di lavoro e segui le [istruzioni per branch, pull request, test e nuovi tag](CONTRIBUTING.md).
