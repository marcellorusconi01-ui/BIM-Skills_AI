---
name: revit-modeling
description: Usa per creare, correggere e collaudare modelli Autodesk Revit, RVT e RFA, automatizzare Revit API o MCP, aggiornare famiglie e vincoli, produrre abachi, tavole ed export, inclusi i collegamenti Twinmotion da Revit 2025 o 2027.
---
# Revit
Apri esplicitamente [bim-core](../bim-core/SKILL.md) e applica le fasi 1–2. Se il percorso è diverso risolvi bim-core dal catalogo. Non esiste ereditarietà implicita.
Per l'esecuzione identifica il documento e il canale con [runtime](references/runtime.md). Se è un puro quesito tecnico apri solo la scheda richiesta.
Scegli per operazione, senza leggere preventivamente tutta la raccolta.

- [Datum e unità](references/datum.md) per coordinate, livelli, griglie.
- [Famiglie](references/famiglie.md) per caricamento, tipi e parametri.
- [Ossatura e involucro](references/struttura.md) per script parametrico, struttura, muri, serramenti, solai e tetti.
- [Inserti e scale](references/inserti.md) per vani, facciate, porte e finestre.
- [Quantità](references/quantita.md) per locali, abachi e materiali.
- [Elaborati](references/tavole.md) per viste, quote e impaginazione.
- [Modifica](references/modifica.md) per parametri, sezione quotata e modifiche mirate.
- [Transazioni](references/transazioni.md) prima di ogni scrittura via API.
- [Esportazione](references/export.md) per IFC, DWG, FBX e Twinmotion.
- [Lettura di solidi](references/solidi.md) per verifiche mirate di volume e interferenza via rvt-mcp.

Per un telaio procedi da datum a struttura, selezionando prima i tipi. Per un multipiano valida un piano campione completo di host e inserti prima di ripetere la sequenza per quota. Non copiare ID fra documenti.
Applica le fasi 3–4 di bim-core. Riporta build, stato della transazione, elementi riletti, warning residui e controlli indipendenti. Nessuna procedura è certificata in una build senza prova diretta.
