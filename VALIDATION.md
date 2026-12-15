# Validazione della configurazione stabile
15 dicembre 2026, macOS Intel, Codex 0.177.4.

## Risultati osservati
- Backup preventivo: nove database operativi verificati sulle copie estraibili.
- Migrazione runtime e rimozione harness: completata; Context Mode divergente conservato nel backup precedente, non fuso.
- MCP e plugin: test funzionali riusciti; RTK history, Serena simboli, Semble ricerca, Context Mode execute/search, MemPalace recall. CRG disponibile.
- Delegazione parallela e sequenziale: osservata nei transcript; modelli osservati nel monitor, attribuzione precisa dei ruoli non sempre disponibile.
- Delegazione automatica: riuscita con mode hint multi_agent_v2; workflow finale con due implementatori e reviewer indipendente.
- Workflow integrato: quattro issue Beads chiuse, 17 test riportati su Python 3.14/3.15; reviewer ha individuato problemi di export e aggiornamenti concorrenti, poi corretti. Approvazione brainstorming arrivata dopo l'inizio del lavoro: gate non pienamente rispettato. Red/green TDD non dimostrato.
- Minimal: nessun subagente o workflow Superpowers/Beads/Agent OS osservato; modifica README circoscritta; Serena parziale, fallback Python. Effort non confermato da telemetria; non prova assenza di tutti gli hook.
- MemPalace: 269 drawer originari migrati conservando ID e metadati; parser corretto, acquisizione a fine sessione e recupero verificati. MP-01..06 funzionali, MP-07 condizionato al riavvio effettivo non documentato direttamente. Chiamate MCP dei figli riportate, non tutte osservate nei log grezzi. Skill recall esplicita e checkpoint periodico ogni 15 messaggi non dimostrati.
- Backup final-20261215-183337: 39/46 SQLite integri, 7 copie storiche corrotte; 9/9 checksum OK. Quarantena successiva quarantine-20261215-183647: 7 database e 10 sidecar spostati, 21,11 MiB. Database operativi non modificati.

## Limiti
Free OpenRouter non testato. Python 3.12 non testato direttamente nel workflow. Intercettazione automatica di ogni shell command da Context Mode non dimostrata. Patch MemPalace da rivalutare a ogni upgrade. Ripristino estratto, non collaudato su seconda macchina. Monitoraggio remoto e lab sospesi. Backup non cifrato, sullo stesso disco; xattr/ACL macOS esclusi. La pulizia non verifica file non SQLite. I nuovi script richiedono collaudo sul Mac e Linux; non attribuire loro i risultati del vecchio backup.

## Aggiornamento Context7: OAuth

- Procedura documentata: endpoint OAuth, `codex mcp login context7`, controllo configurazione e test funzionale.
- Migrazione e autenticazione OAuth: PASS, secondo output riportato.
- Test MCP dopo migrazione: PASS, resolve_library_id e query_docs Spring Boot.
- Revoca della precedente API key e controllo della cronologia Git: da confermare.
- Il precedente test MCP non costituisce prova del funzionamento OAuth.

## Accettazione finale dei percorsi (15 dicembre 2026)
- Backup final-20261215-190005.gabIqK: 39/39 SQLite integri, checksum verificati; copertura incompleta di Dolt e CRG home.
- Archivio legacy: 58 MiB, cinque directory confrontate con originali, checksum PASS; conservati otto chunk Context Mode divergenti.
- MemPalace: 7/7 ID del vecchio palace presenti nel nuovo (341 ID al momento del controllo); non prova equivalenza completa dei metadati.
- Context Mode 2.2.20: symlink unificato; indicizzazione, ricerca in nuova sessione CLI e recupero Desktop nello stesso worktree PASS; tre skill native disponibili. Diagnostica PASS, errore TLS registry npm non risolto. Riduzione contesto non misurata significativamente.
- Dotfiles: rimosse variabili Basic Memory e CodeGraph; sintassi e ambiente PASS.
- Snapshot skill: otto directory, nove file; whitelist corretta; 34 file rimossi dall'indice Git, non dalla cronologia.
- Nuovi script: richiedono collaudo operativo sul Mac; nessun ripristino su seconda macchina dimostrato.
