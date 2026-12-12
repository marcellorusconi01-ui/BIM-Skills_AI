# Ciclo di scrittura
Identifica chi possiede la transazione. Se il ponte la gestisce, usa il suo contratto di rollback verificato. Non annidare Transaction. Per flussi speciali come StairsEditScope rispetta l'ordine degli scope.
1. In API diretta apri eventualmente TransactionGroup fuori da transazioni per più lotti atomici. Avvia Transaction e verifica Started. SubTransaction solo dentro una transazione aperta per parti isolabili.
2. Applica delta, conserva ID e risultati parziali. Rigenera se occorre leggere dipendenze prima del commit. Se la rigenerazione fallisce interrompi subito l'accesso al documento e fai abortire la transazione proprietaria.
3. Su violazioni esegui RollBack solo nello stato appropriato. Classifica failure per ID e oggetti coinvolti, conserva warning rilevanti. Non sopprimere globalmente i messaggi.
4. Verifica stato restituito da Commit. Pending richiede completamento della gestione errori prima di altre operazioni. RolledBack invalida gli ID creati. Solo dopo Committed rileggi dal documento e confronta. Con gruppo aperto e figli chiusi, RollBack per scarti critici o Assimilate per un unico undo verificato.
5. Se manca atomicità, recupera dalla copia o riconcilia le sole operazioni persistite. Nessuna ripetizione cieca.

[Autodesk Transactions 2025](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-API/files/Revit_API_Developers_Guide/Basic_Interaction_with_Revit_Elements/Revit_API_Revit_API_Developers_Guide_Basic_Interaction_with_Revit_Elements_Transactions_html.html)

Con [Pending](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/32714010-7138-f64f-8fde-a310354448e3.htm) restituisci il controllo all'host affinché termini la gestione del fallimento. Non attendere in ciclo nel thread UI, non lanciare RollBack né un'altra Transaction. Verifica lo stato finale tramite il meccanismo previsto dal canale prima di continuare.
