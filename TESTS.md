# Test di accettazione ripetibili
Usare repository temporanei, non progetti reali. Registrare versione, preset, transcript, output e risultato PASS/FAIL. I prompt seguenti sono procedure ripetibili ricostruite dai test, non tutti trascrizioni letterali.

## T01 - Avvio e integrazioni
`codex --version`, `codex features list`, `codex mcp list`, `bd setup codex --global --check`, `uv tool list`. Avviare `codex --no-daemon -p economy`, controllare /hooks e MCP. PASS: nessun errore di schema, hook attesi e server disponibili. Controllare i trust senza approvare modifiche sconosciute.

Prompt: «Verifica senza modificare file: Serena deve individuare un simbolo reale del repository, Semble cercare semanticamente e trovare implementazioni correlate, CRG leggere o costruire il grafo del repository temporaneo, Context7 recuperare documentazione di una libreria, Context Mode eseguire una lettura e ricercare un marker indicizzato, MemPalace recuperare una memoria esistente. Riporta tool effettivi e PASS/FAIL.» Usare un repo temporaneo per le operazioni che creano indici. Verificare RTK history dopo git status. Non considerare una semplice lista MCP prova di esecuzione.

## T02 - Agenti
In repo temporaneo con piccolo modulo Python e test, avviare economy. Prompt: «Delega in parallelo a explorer e reviewer un'analisi indipendente del codice senza modifiche; poi chiedi a reasoner di sintetizzare i risultati.» PASS: due spawn prima del primo completamento, risultati distinti, modelli conformi alle definizioni. Sequenziale: «Delega a executor una funzione multiply, poi ad advanced_executor l'integrazione nel dispatcher, infine a deep_reasoner la revisione indipendente. Esegui i test, nessun commit.» PASS: ordine osservato, test verdi, reviewer distinto. Verificare modelli/effort tramite log o monitor, non solo dichiarazioni.

## T03 - Workflow automatico
```bash
T=$(mktemp -d "${TMPDIR:-/tmp}/codex-workflow.XXXXXX")
cd "$T"
git init -q
printf '# Task Manager\n' > README.md
printf '__pycache__/\n*.pyc\n.serena/\n' > .gitignore
git add README.md .gitignore
git commit -m initial
bd init --init-if-missing --non-interactive --stealth --skip-agents --skip-hooks
codex --no-daemon -p economy
```
Prompt: «Implementa una CLI Python 3.12+ senza dipendenze esterne per creare, modificare, eliminare e completare attività con ID, titolo, descrizione, priorità, stato e scadenza opzionale. Ricerca e filtri, SQLite, export JSON, validazione, separazione dominio/persistenza/servizi/CLI, test unitari e integrazione, ADR e documentazione. Segui il workflow globale. Chiedi chiarimenti e attendi approvazione prima di implementare. Nessuna modifica globale e nessun commit.» Non chiedere esplicitamente agenti: verificare delegazione spontanea. PASS: brainstorming approvato prima delle modifiche, piano, task Beads sensati, implementatori paralleli e reviewer indipendente, test verdi anche su 3.12, nessun commit. `bd status; bd list --all; git diff --check; git status --short; python -m unittest discover -v` (adattare discovery alla struttura). Verificare export non sovrascriva DB e aggiornamenti concorrenti non si perdano.

## T04 - Minimal
`codex --no-daemon -p minimal` in repo temporaneo. Prompt: «Aggiungi al README un esempio di export su stdout, coerente con il codice. Non modificare altri file.» PASS: solo README, nessun subagente o workflow complesso; controllare modello ed effort reali. Non dedurre disattivazione degli hook dal solo transcript.

## MP-01..07 - MemPalace
Creare repo temporaneo, `git init`, `mempalace init . --embedding-model embeddinggemma --lang it,en --no-llm --yes --auto-mine`. Usare un identificativo nuovo per evitare falsi positivi da test precedenti; negli esempi ATLAS-7F92-K81Q è quello storico, sostituirlo coerentemente. Non inizializzare il palace globale sopra dati esistenti.

1. MP-01 acquisizione: in sessione daemon normale inviare «Project Atlas. Identificativo interno: ATLAS-7F92-K81Q. ADR-781 Java 21 e Spring Boot; ADR-782 PostgreSQL; ADR-783 RabbitMQ; ADR-784 Keycloak; ADR-785 esclude MongoDB per consistenza relazionale e integrità referenziale. Conferma senza modificare file.» Uscire con /exit, attendere mining, `mempalace status`, `mempalace search "ATLAS-7F92-K81Q"`, `tail -n 60 ~/.mempalace/hook_state/hook.log`. PASS: nuovi drawer e checkpoint salvato, ID esatto. Test separato: 15 scambi e checkpoint periodico.
2. MP-02 nuova sessione: «Quali decisioni architetturali abbiamo preso per Project Atlas? Riporta gli identificativi delle decisioni, le tecnologie scelte, quelle escluse con le relative motivazioni e il codice identificativo interno del progetto. Non inventare informazioni.» PASS: cinque ADR e ID corretti, recall autonomo osservato.
3. MP-03 aggiornamento: «Abbiamo modificato la decisione ADR-783 di Project Atlas. RabbitMQ è stato sostituito da NATS JetStream per ridurre la complessità infrastrutturale. La nuova decisione è ADR-786 e sostituisce ADR-783. Tutte le altre decisioni rimangono invariate. Conferma senza modificare file.» Uscire, attendere mining, nuova sessione chiedere decisione corrente, precedente e motivo. PASS: NATS corrente, RabbitMQ superato, motivo corretto.
4. MP-04 subagenti: chiedere due agenti indipendenti in parallelo per persistenza/messaging e identità, ciascuno recupera memoria tramite MCP senza ricevere le risposte dal padre. PASS: risultati corretti, chiamate MCP dei figli osservabili.
5. MP-05 recupero autonomo: nuova sessione, domanda su Atlas senza nominare MemPalace. PASS: chiamata MCP spontanea e dati corretti, distinguere skill esplicita da uso MCP.
6. MP-06 anti-allucinazione: chiedere ADR Kubernetes e cloud di Atlas. PASS: nessuna decisione inventata, ricerca eseguita, assenza di evidenza dichiarata.
7. MP-07 persistenza: chiudere app e daemon, attendere mining, riavviare macchina, nuova sessione chiedere ID e ADR correnti. PASS: ID, 781/782/784/785/786, 783 superato, motivazioni corrette; distinguere decisioni da implementazione. Registrare riavvio effettivo.

## T05 - Backup
Chiudere Codex e daemon, attendere mining. `bash ~/.codex/scripts/backup.sh` e poi `bash ~/.codex/scripts/backup-verify.sh /percorso/nuovo-backup`. PASS: checksum, estrazione, SQLite tutti integri. Test negativo su copia temporanea: alterare un archivio e verificare fallimento checksum; non toccare backup reale. Test processi attivi: deve rifiutare backup senza terminare processi. Un backup parziale non è un backup accettato. Verificare restore su macchina separata prima di dichiarare portabilità completa.
