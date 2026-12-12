# Prova locale MCP in sola lettura

Questo test opzionale permette di chiedere un inventario a una **copia locale salvata**, con un unico quadro attivo. Non apre porte di rete, non gestisce identità e non abilita automaticamente un servizio. Non manipola il modello. Richiede il lancio del PythonPart nell’interfaccia durante la richiesta.

Il percorso di prova usa Codex → MCP su stdio → richiesta JSON locale con identificativo e scadenza → PythonPart → risposta JSON. Il processo di prova espone solo `read_test_inventory` senza parametri. Un processo e una directory privata per volta. In una directory condivisa altri processi potrebbero leggere o falsificare le risposte.

## Riproduzione

1. Dalla directory di questo file usa Python 3.10+ per generare i file in una cartella nuova. Esempio adattabile a una copia con quadro 1 esistente.

   ```powershell
   py -3 -B prepara.py 2024 "C:\Prove\Copia.prj" 1 "C:\Prove\Test24"
   ```

2. Apri **solo la copia prevista nel test** nella stessa release. Mantieni il solo quadro scelto in primo piano e nessuno sfondo. Verifica prima che i nomi delle risorse di prova siano liberi. Conserva gli originali.
   - 2024-2-3 Student. Affianca `QaRead24.pyp` e `QaRead24C.py` nella Library della copia. Il percorso relativo nel file di palette è essenziale.
   - 2027-0-1 Student. Metti `A00Check.pyp` nella Library della copia e `A00CheckV2.py` nella cartella utente PythonPartsScripts della release.
3. In un client MCP temporaneo avvia l’interprete Python esterno con gli argomenti `-B`, percorso completo di `readonly_stdio.py` **nella cartella generata** e anno della versione. Richiedi il catalogo e chiama `read_test_inventory` con `{}`. Usa un timeout del client superiore a 93 s. In questa verifica ho usato un processo Codex app-server con configurazione limitata al processo.
4. Durante l’attesa apri il PythonPart dalla libreria di progetto. In 2024 esci con Esc dopo la lettura. Controlla la risposta MCP. Occorrono `repeat`, `wrong_project_rejected` e `wrong_scope_rejected` veri, conteggi attesi e assenza di errori. In 2024 controlla anche `matches_skill` e `intersect`. La prova geometrica lavora esclusivamente in memoria.
5. Ferma il client e rimuovi solo gli ausili di prova creati in questo passaggio. Le directory di risposta possono contenere dati di progetto, da conservare solo localmente.

I moduli usati nelle due prove native sono stati parametrizzati per il riuso e confrontati a livello di sintassi con le versioni eseguite. Il generatore è stato provato offline. Il test copre una sola operazione a richiesta. Non certifica scritture, connessione remota, ascolto continuo o uso simultaneo di due progetti.
