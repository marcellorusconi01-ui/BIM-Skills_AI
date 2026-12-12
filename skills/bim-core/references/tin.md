# Confronto di quote e contatto con un TIN

Per campioni su una superficie LandXML 1.2 triangolare esplicita, usa [tin.py](../scripts/tin.py) dalla cartella bim-core. Python 3.10+ standard, verificato offline. Esempio con soglia da sostituire secondo il rilievo.

    python scripts/tin.py superficie.xml controlli.csv --unit meter --tol 0.01

Se ci sono più superfici specifica `--surface Nome`. LandXML usa Nord, Est, quota. Nel CSV UTF-8 con intestazione `x,y,z` usa Est, Nord, quota nelle medesime unità e datum. Confronta capisaldi indipendenti o punti lungo una sezione. Lo script controlla indici, degenerazioni, lati con oltre due facce e quote baricentriche, incluse le coincidenze al bordo. Uscita 0 entro soglia, 1 fuori dominio o scarto, 2 dati non supportati o malformati. Media e massimo assoluti escludono gli esterni. Il campione riporta riga e differenza Z osservata meno interpolata.

Per appoggi verifica centro, vertici e cambi di triangolo lungo il perimetro, dopo la trasformazione completa delle istanze. Uno scarto positivo indica distacco, uno negativo penetrazione, da valutare secondo il giunto. I soli campioni non dimostrano il contatto su tutta la base. Per estremi esatti interseca in XY le facce planari dell'impronta e del terreno, valuta le quote a tutti i vertici dei poligoni comuni e verifica la copertura.

Il filtro rettangolare in virgola mobile esclude solo candidati esterni. Determinanti, appartenenza, quote e soglia usano razionali esatti sui decimali in ingresso. Due quote diverse sullo stesso campione generano errore anche sotto la soglia del rilievo.

Controllo puntuale O(facce × campioni), adatto a sezioni limitate. Richiede facce visibili e un solo Z per XY. Non interpreta maschere, breakline separate, CRS, trasformazioni o scavi. Isola prima il dominio corretto, senza colmare vuoti. Per una verifica globale servono anche topologia e copertura indipendenti.
