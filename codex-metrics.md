# codex-metrics

Script standalone per Python 3.8 o successivo. Usa la libreria standard e legge la directory impostata da `CODEX_HOME`, con `~/.codex` come valore predefinito.

```bash
# Da mezzanotte nel fuso orario del computer
python3 codex-metrics.py

# Dal cambio di configurazione, con un offset esplicito
python3 codex-metrics.py --since "2026-12-09T10:30:00+01:00"

# Dal cambio di configurazione, in ora locale
python3 codex-metrics.py --since "2026-12-09 10:30"

# Ultime 168 ore
python3 codex-metrics.py --days 7

# Directory alternativa e output JSON
python3 codex-metrics.py --codex-home "/percorso/alla/directory/.codex" --json
```

Su Windows puoi sostituire `python3` con `py -3` e usare un percorso come `"C:\Users\Michele\.codex"`. Durante il passaggio all’ora solare, usa un offset esplicito per distinguere le due occorrenze della stessa ora locale. La soglia iniziale è inclusiva.

## Come leggere il report

- Il periodo si applica al timestamp degli eventi. I contatori precedenti alla soglia servono da baseline anche per sessioni aperte giorni prima. SQLite si apre in modalità di sola lettura e fornisce metadati e relazioni di delega.
- Quando disponibile, lo script usa l’uso della singola risposta e riconcilia la relativa variazione cumulativa. Per i log con soli contatori usa le differenze tra snapshot consecutivi. Un reset può usare l’ultimo consumo registrato. Se il primo campione cumulativo è ambiguo, lo script lo usa come baseline e lo segnala nella diagnostica.
- Nei fork, gli eventi del thread originario possono ricomparire con timestamp nuovi. Lo script usa quei contatori come baseline e comincia ad attribuire consumo dopo un segnale che identifica il thread locale. Con log incompleti o senza un segnale di proprietà, il totale può essere parziale.
- Le copie attive e archiviate si raggruppano per ID del thread. Lo script usa la copia con più record di consumo e, a parità, quella con l’ultimo evento più recente. Cronologie duplicate che divergono sono segnalate.
- La tabella mostra sessioni ed eventi con consumo per agente, modello e reasoning effort. Il cached è incluso nell’input e il reasoning nell’output. L’input uncached è calcolato dove sono disponibili sia l’input sia il cached. Le colonne con campi mancanti sommano i valori disponibili e l’output JSON include anche `cache_write_input_tokens`.
- I metadati degli eventi hanno precedenza. Se mancano modello o reasoning, lo script usa i metadati della sessione o del database, che possono riflettere una configurazione successiva. Le deleghe nel periodo sono stimate dalla creazione dei figli con un legame padre noto.
- Per ogni limite, il report mostra lo snapshot di quota più recente nel periodo. La percentuale e il reset provengono dal log e descrivono lo stato al momento dello snapshot.
