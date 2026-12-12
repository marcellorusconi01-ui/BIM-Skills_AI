# Lettura mirata via rvt-mcp

Usa [leggi_solidi.cs](../scripts/leggi_solidi.cs) per controllare un insieme noto di istanze nel documento aperto. Derivato dalla verifica dei solai multipiano. Richiede RevitAPI, RevitAPIUI, Newtonsoft.Json e il contratto C# send_code_v2 con Run(UIApplication, JObject). Verificato direttamente in Revit 2025 25.0.2.419 con rvt-mcp 1.2.2 su sette istanze e sei coppie. Per altre build verifica prima la compatibilità del ponte. Invia il sorgente nel campo code e un oggetto data come questo, sostituendo i valori di esempio.

    {"year":"2025","path":"C:\\Prove\\copia.rvt","uids":["UniqueId del solaio","UniqueId della scala"],"intersect":true}

Con questa firma omettere data ha prodotto SCRIPT_ENTRYPOINT_MISMATCH prima dell'esecuzione. Verifica build, percorso completo e UniqueId letti dal documento. Richiede da 1 a 64 istanze distinte dello stesso progetto salvato. Esclude tipi e link. Nessuna transazione o scrittura. Usa unità interne e converte i limiti Z del box in mm e i volumi in m³. Per le travi verifica il parametro di livello di riferimento se LevelId è invalido. Un livello irrisolto rimane da controllare.

intersect confronta solo il primo elemento con ciascun successivo. Omettilo per ottenere soltanto le misure. Con no_solid o kernel_error il volume comune resta nullo nel senso JSON, mai zero misurato. Il valore zero calcolato non distingue contatto da distacco. Le somme dei solidi possono contare due volte porzioni sovrapposte interne alla stessa istanza. Non sostituiscono le quantità nette. I limiti dei box possono includere elementi simbolici. I warning riportati riguardano i soli failing elements selezionati.
