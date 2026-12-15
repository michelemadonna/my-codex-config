# Ripristino conservativo

Usare solo archivi propri e fidati: i checksum rilevano alterazioni accidentali, non autenticano la provenienza. Chiudere app, CLI, daemon (`codex app-server daemon stop`) e attendere MCP/mining. Salvare prima la destinazione. Non unire SQLite di due macchine sovrascrivendo file.

```bash
bash ~/.codex/scripts/backup-verify.sh /percorso/backup
```

Il backup storico final-20261215-183337 contiene sette database corrotti documentati; il nuovo verificatore rigoroso deve segnalarli. Non usarli per ripristino operativo. Preferire il nuovo backup dopo quarantena.

```bash
cd /percorso/backup
STAGING=$(mktemp -d)
set -o pipefail
zstd -dc codex.tar.zst | tar -xf - -C "$STAGING"
zstd -dc external-data.tar.zst | tar -xf - -C "$STAGING"
printf '%s\n' "$STAGING"
```

Su stessa macchina, dopo verifica e arresto processi, rinominare la directory esistente in una copia datata e copiare la directory .codex estratta preservando symlink e permessi. Ripristinare le directory esterne elencate in paths.txt separatamente, conservando prima ciascuna destinazione. Non ripristinare alla cieca cache o binari su architettura diversa. Su altro sistema seguire INSTALL.md, adattare percorsi assoluti e symlink, reinstallare runtime e plugin, riautorizzare hook, rifare login se necessario. Verificare progetti e sessioni prima di rimuovere copie precedenti. I dati dei singoli repository, keychain, cache modelli HF, monitoraggio NAS e runtime uv non sono coperti integralmente; salvare separatamente se necessari. Conservare copie cifrate su disco separato. Non riattivare harness o Basic Memory.

## Context7 dopo il ripristino

Verificare che il server ripristinato utilizzi `https://mcp.context7.com/mcp/oauth`, senza header contenenti API key. Se manca, registrarlo con `codex mcp add context7 --url https://mcp.context7.com/mcp/oauth`. Se usa ancora la configurazione precedente, seguire la migrazione in INSTALL.md.

```bash
codex mcp login context7
codex mcp get context7
```

Completare l'autorizzazione nel browser e ripetere il test funzionale descritto in INSTALL.md. Non presumere che il backup includa le credenziali OAuth del portachiavi o che siano trasferibili tra computer. Non recuperare una vecchia chiave revocata dai backup. Conservare gli archivi completi privatamente e cifrati.

## Context Mode e skill globali
Ripristinare prima .local/share/context-mode, poi ricreare il link .context-mode verso la home di destinazione (non seguire il link assoluto estratto). Non sovrascrivere una directory esistente. Ripristinare .dolt e entrambe le directory CRG da paths.txt. Il verificatore controlla il link archiviato senza seguirlo verso la macchina originale. Dopo restore eseguire sync-skills.sh check; per una nuova installazione da Git usare restore. In caso di conflitto confrontare manualmente i file.

L'archivio legacy-20261215-194611 contiene dati divergenti Context Mode, Basic Memory e vecchio MemPalace; conservarlo privatamente, non estrarlo sopra l'ambiente attivo. Se incluso nel nuovo backup, si trova in legacy/. Verificare anche il suo SHA256SUMS. Il backup precedente final-20261215-190005.gabIqK resta valido ma non copre tutti i percorsi definitivi.
