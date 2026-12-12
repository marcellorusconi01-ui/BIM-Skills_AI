# Collaudo del lotto
- Ricava l'atteso dalla consegna o da un calcolo indipendente. Campiona estremi, piani intermedi e cambi tipo. Per ogni elemento modificato confronta identità, classe nativa, funzione, tipo, materiale, host, livello, fase, orientamento, offset e dimensioni effettive. Controlla stabilità dei vicini esclusi e riferimenti delle annotazioni.
- Filtra coppie per intervalli XYZ espansi della tolleranza pertinente. Un box sovrapposto è solo candidato. Verifica solidi reali, distanza minima, volume comune e tipologia di giunto. Separa contatto previsto, compenetrazione, duplicato e operazione geometrica fallita. Per duplicati confronta anche assi invertiti, tipi, fasi e link.
- Riconcilia conteggi per classe e piano, lunghezze nette, superfici e volumi distinguendo vani e giunti. Per una parete rettangolare senza giunti confronta (lunghezza × altezza − area fori passanti disgiunti) × spessore. Evita sottrazioni doppie.
- Controlla viste e tavole per scala, ritagli, quote leggibili, revisioni e concordanza degli abachi. Verifica dopo rigenerazione e persistenza se a rischio.

## Confronto ripetibile
Esegui python scripts/delta.py atteso.json letto.json dalla directory della skill. Python 3.10+ standard, test offline. Entrambi i file sono oggetti con gli stessi campi di contesto e liste rows. Esempio di atteso

    {"unit":"mm","frame":"locale","rows":[{"key":"asse:piano","class":"column","z":0,"angle":359,"id":"abc"}],"tol":{"z":0.1,"angle":2}}

Il letto omette tol. Numeri in unità dichiarata per lunghezze e potenze coerenti, angle in gradi ciclici, ID e categorie come stringhe. Ogni misura numerica richiede soglia esplicita, anche zero per quantità esatte. I valori mostrati sono solo dati di prova. Usa lo stesso perimetro di estrazione, includendo i vicini a rischio. I campi aggiuntivi del letto sono ignorati. Esito 0 conforme ai soli campi richiesti, 1 scarti, 2 dati invalidi. Nessuna scrittura o generazione di comandi.

Usa una riga per elemento, ID univoci nel perimetro documento e chiavi indipendenti dall'ID. Per riferimenti ripetibili usa campi come hostId o typeId. Per confronti tra file prefissa gli ID con il documento e confrontali solo se la conservazione è richiesta. Unità e frame devono corrispondere prima del confronto. Mantieni i valori numerici come numeri JSON, al massimo 40 cifre significative e ordine decimale da −100 a 19. Il controllo per chiave non trova due geometrie coincidenti con identificativi diversi.

## Distinta ortogonale in mm
Con la cartella scripts di bim-core sul percorso di importazione usa `lotto.expand(lotto.read_json(file), "allplan")` o `"revit"`. Esempio Allplan con assi crescenti, travi lungo X e quota top all’intradosso del solaio. Per Revit al posto di side e depth indica sections=[larghezza pilastro,profondità pilastro,larghezza trave,altezza trave] in mm, anche decimali. È obbligatorio per l'adattatore strutturale. In entrambe le versioni aggiungi pad e thick insieme solo dove servono fondazioni. Le famiglie definiscono le sezioni, box per pilastri e travi rappresenta gli assi. frame può essere null.

    {"unit":"mm","frame":{"x":[1000,6000],"y":[1000,5000],"base":0,"top":3000,"side":300,"depth":500,"slab":200},"walls":[["W",1150,900,0,5850,1100,2500]],"openings":[],"terrain":[]}

Pareti parallele a X o Y in formato [id,x,y,z,X,Y,Z] con vertici minimo e massimo. Per inserti Revit o vani Allplan 2027 usa [id,door o window,idParete,inizioSuAsse,zInferiore,larghezza,altezza]. Per Allplan punti [x,y,z] in terrain. Usa mm interi locali. La distinta non verifica i solidi effettivi delle famiglie.

direction nel frame può essere X (default), Y o XY. Usa un lotto per piano. Gli ID di nodo e dei punti derivano dalle coordinate XY. box descrive la creazione, physical l'ingombro dei profili Revit. Per i vani indica la coordinata assoluta sull'asse maggiore del muro. Usa la proprietà delta della rilettura con delta.py, medesimo frame, chiavi key e misure x,y,z,u,v,w. Per i punti topografici una modifica Z non cambia la chiave.
