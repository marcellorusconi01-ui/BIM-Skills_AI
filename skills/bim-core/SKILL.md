---
name: bim-core
description: Coordina consegne e rilievi BIM, livelli, assi, tolleranze, controlli geometrici, dati ed esportazioni IFC tra applicazioni. Per operazioni native integra la skill del software interessato.
---
# Procedura comune

## 1. Definisci l'accettazione
- Identifica revisione, ambito, uso del modello, formati, unità, fasi e controlli richiesti. Per operazioni native integra solo la skill del software interessato. Se il formato è neutro resta qui.
- Compila una tabella essenziale con chiave stabile, parametro, valore, unità, stato (verificato, ipotesi, provvisorio), fonte con pagina/asse e prova prevista. Non promuovere una stima a quota esecutiva.
- Per disegni o sistemi diversi leggi [rilievo](references/rilievo.md). Risolvi conflitti con fonti indipendenti. Chiedi solo decisioni che bloccano un risultato corretto, prosegui sugli ambiti indipendenti.
- Fissa per grandezza e operazione la tolleranza motivata da capitolato, precisione della fonte e limiti del kernel. Se irrealizzabile segnala il conflitto. Non allentarla per far passare il test.

## 2. Delimita e pianifica
- Rileva prodotto, build, documento, revisione, permessi, strumenti e firme effettive. Se manca l'host, prepara e verifica dati offline, dichiara il limite.
- Seleziona per documento, fase, area, classe e livello. Acquisisci solo ID, tipi, vincoli e misure utili, più dipendenze in ingresso e uscita. Conserva una lettura per revisione, invalida le parti modificate e i loro dipendenti. Riusa lo schema MCP finché non cambia la sessione o il server.
- Ordina riferimenti → supporti → involucri → inserti → finiture → elaborati. Per telai e pareti ortogonali usa [lotto.py](scripts/lotto.py). Definisci prerequisiti, chiavi, differenze attese e ripristino.
- Associa chiave funzionale a ID persistente e documento. Zero corrispondenze richiede controllo di possibili duplicati prima della creazione, una consente aggiornamento mirato, più di una richiede disambiguazione. Non cancellare gli extra automaticamente.
- Usa elementi nativi, vincolati a livelli, assi e host. Per geometrie sostitutive documenta motivo, perdita di comportamento, categoria, proprietà, quantità e alternativa modificabile.

## 3. Esegui e recupera
- Test e prove distruttive solo su copia isolata o documento temporaneo. Prima di scrivere conferma identità, stato non cambiato e recuperabilità. Non sincronizzare copie di prova con originali.
- Riusa script verificati per la build. Preferisci batch parametrizzati se supportati, separa lotti con esiti indipendenti. Prova prima il caso minimo. Rileggi gli esiti per chiave anche dopo un timeout.
- Su errore interrompi i dipendenti, registra codice, input minimo e stato persistito. Correggi la causa prima di riprovare. Dopo due fallimenti equivalenti cambia metodo o isola il blocco. Riparti dai soli mancanti verificati. Se lo stato è ignoto sospendi le scritture.
- Salva checkpoint prima di passaggi rischiosi e dopo lotti validati costosi da ripetere. Evita salvataggi, riaperture, esportazioni e screenshot ridondanti. Preferisci verifiche numeriche, integra con una vista mirata per leggibilità o ambiguità visive.
- Solo a contesto basso, limite rilevabile vicino o rischio concreto di interruzione aggiorna RIPRESA.md nel progetto con revisione, copia, unità, ID lotti, esiti, ipotesi, errori, prossimo controllo e ripristino. Ometti segreti. Alla ripresa riconcilia la revisione.

## 4. Accetta o correggi
- Segui [controlli](references/controlli.md) sul delta e vicini. Per confronti tabellari usa [delta.py](scripts/delta.py). Per consegne leggi [scambio](references/scambio.md).
- Riporta verificati, scarti, mancanti, effetti collaterali, file e prove residue. Una simulazione non certifica l'host.
- Per verificare le quote su una superficie LandXML o il contatto col terreno usa [controllo TIN](references/tin.md).
- Carica unicamente le sezioni pertinenti, evita riletture salvo modifiche. Restituisci totali e pochi casi diagnostici, conserva il dettaglio localmente se necessario. Mantieni tutti i controlli essenziali.
- Quando emerge un miglioramento applica [aggiornamento](references/aggiornamento.md).
