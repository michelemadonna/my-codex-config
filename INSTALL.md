# Installazione Codex stabile

Baseline osservata il 15 dicembre 2026: macOS Intel, Codex 0.177.4. Linux è una destinazione prevista, non ancora collaudata. Questa guida aggiorna Codex-install(1).md; non eseguire le vecchie istruzioni di sovrascrittura dei database.

## 1. Prerequisiti
Installare Git, curl, tar, zstd, lsof, Python 3, uv, mise, Node/npm e Bun mediante i canali ufficiali della piattaforma. Su macOS Homebrew è ammesso; su Linux usare il gestore di sistema per le dipendenze native. Aggiungere ~/.local/bin al PATH anche per i processi non interattivi. Verificare architettura e versioni con inventory.txt del backup. Usare un account normale, non root.

## 2. Codex e runtime
Su macOS: `brew install --cask codex` (app desktop); per la CLI su macOS/Linux usare `npm install -g @openai/codex@0.177.4` se la versione è disponibile nel registro. Non installare due CLI concorrenti. `codex --version`, `codex login` (headless: `codex login --device-auth`), `codex login status`.

```bash
mise install python@3.12.16 python@3.13.18
P12="$(mise where python@3.12.16)/bin/python3.12"
P13="$(mise where python@3.13.18)/bin/python3.13"
uv tool install --no-python-downloads --python "$P12" 'mempalace==3.12.0'
uv tool install --no-python-downloads --python "$P13" 'serena-agent==2.1.0'
uv tool install --no-python-downloads --python "$P13" 'semble[mcp]==0.9.1'
uv tool install --no-python-downloads --python "$P13" 'code-review-graph[communities]==2.4.0'
```

## 3. Integrazioni
Prima di ripristinare la configurazione, su installazione vuota:

```bash
codex plugin add superpowers@openai-curated-remote
codex plugin marketplace add MemPalace/mempalace
codex plugin add mempalace@mempalace
codex plugin marketplace add mksglu/context-mode
codex plugin add context-mode@context-mode
serena setup codex
semble install --agent codex --type mcp skill --yes
```

Versioni plugin osservate: Superpowers 7.1.0, MemPalace 3.12.0, Context Mode 2.2.20. I comandi marketplace possono installare versioni più recenti: confrontare prima di accettare la configurazione. Serena: LSP, REPL, gui_log_window false, web_dashboard true, web_dashboard_open_on_launch false, web_dashboard_interface browser, web_dashboard_listen_address 127.0.0.1. SERENA_HOME=~/.local/share/serena. Non ripristinare il remind hook rimosso; mantenere gli altri hook validati.

RTK 1.3.0: su macOS `brew install rtk`; su Linux usare release ufficiale compatibile, verificando versione. Conservare RTK.md, hook e history_days=3650 dal backup. Beads 1.4.0 e Dolt 2.8.4: installare dalle release ufficiali gastownhall/beads e dolthub/dolt in ~/.local/bin, verificare `bd --version` e `dolt version`. Su ambiente vuoto `bd setup codex --global`; dopo restore usare solo `bd setup codex --global --check` per non sovrascrivere AGENTS.md. Agent OS: `git clone https://github.com/buildermethods/agent-os.git "$HOME/.local/share/agent-os"`, checkout del commit completo in inventory.txt (baseline e892e61). Ripristinare le cinque skill Agent OS da .agents, non reinstallare per ogni progetto senza necessità.

### Context7: autenticazione OAuth

Su una nuova installazione, dopo aver ripristinato eventuali configurazioni, registrare il server se non è già presente:

```bash
codex mcp add context7 --url https://mcp.context7.com/mcp/oauth
codex mcp login context7
codex mcp get context7
```

Completare l'autorizzazione nel browser. Se esiste già una configurazione Context7 basata su API key, salvare privatamente il config.toml, eseguire `codex mcp remove context7` e ripetere i tre comandi sopra. Se il server OAuth è già configurato, eseguire soltanto login e get.

Configurazione attesa:

```toml
[mcp_servers.context7]
url = "https://mcp.context7.com/mcp/oauth"
```

Non inserire API key o token OAuth nel TOML, negli script o in Git. Verificare che non rimangano vecchie chiavi nelle configurazioni e revocare la chiave precedente dalla dashboard https://context7.com/dashboard dopo il test funzionale. La revoca è necessaria anche se la chiave è stata rimossa dal file corrente: potrebbe essere presente nei backup o nella cronologia Git.

Avviare `codex --no-daemon -p minimal` e chiedere di usare esclusivamente Context7 per individuare Spring Boot e recuperare la documentazione sui virtual thread con Java 21. Verificare le chiamate MCP effettive e il risultato, non soltanto la risposta finale. Autenticazione OAuth e test Spring Boot riusciti sulla baseline locale; revoca della vecchia chiave da confermare.

## 4. Configurazione effettiva
La fonte autorevole è il backup della configurazione finale, non il config.toml della VM precedente. Seguire RESTORE.md. Ripristinare AGENTS.md, RTK.md, hooks.json, config.toml, profili, agents/*.toml e .agents; reinstallare cache plugin native quando incompatibili. Adattare percorsi assoluti, variabili XDG, credenziali, trust hook e progetti. MCP: Serena (start-mcp-server --context=codex --project-from-cwd), Semble, Code Review Graph (serve --auto-watch), Context7; MemPalace e Context Mode tramite plugin. Mantenere whitelist CRG e impostazioni tool dal backup. Non riattivare Basic Memory, CodeGraph o harness. Nessun OpenCodex/OMX nella configurazione stabile.

| Preset | Modello | Effort |
|---|---|---|
| minimal | gpt-6-luna | low |
| ultra-economy | gpt-6-luna | high |
| economy | gpt-6.1-terra | high |
| balanced | gpt-6.2-sol | high |
| deep | gpt-6.2-sol | xhigh |
| frontier | Astra 6.2 (ID dal backup) | high |
| free | z-ai/glm-5.3:free | high (non validato) |

Agenti: explorer, executor, advanced_executor, reviewer, reasoner, deep_reasoner, offsec. Preservare definizioni originali, permessi e modelli. Minimal disabilita agenti e Superpowers; free disabilita agenti. `codex --no-daemon -p economy` per profili embedded. Conservare [features.multi_agent_v2] con enabled e mode hint; hooks appartiene a [features], non alla sottotabella. Non modificare permessi per aggirare restrizioni runtime.

## 5. MemPalace
Ripristinare palace e configurazione EmbeddingGemma insieme. Non inizializzare sopra un palace esistente. La versione 3.12.0 è stata corretta con PR #3001, commit 8e7f6ead3975200597dbe551f751ad57bff2e98a. Usare patch archiviata, verificare versione e `git apply --check --include=mempalace/hooks_cli.py` dalla directory site-packages; applicare solo se compatibile e non già presente. Conservare originale. Non sovrascrivere il file di una versione diversa. Ripetere MP-01..07.

## 6. Accettazione
Seguire TESTS.md; verificare tutti i percorsi, trust e plugin prima di usare progetti reali. Monitoraggio e ambiente lab restano fuori perimetro. La guida non è un installer automatico; per una ricostruzione esatta serve il backup finale, incluso inventory.txt.

## 7. Percorsi definitivi e skill globali
Context Mode usa ~/.local/share/context-mode. Creare ~/.context-mode come link a tale directory solo se il percorso non esiste; se esiste, fermarsi e confrontare i dati. Non ricreare Basic Memory o CodeGraph. Conservare ~/.dolt, ~/.beads, ~/.code-review-graph e ~/.local/share/code-review-graph.

```bash
mkdir -p "$HOME/.local/share/context-mode"
# Solo su installazione nuova, senza percorso preesistente:
ln -s "$HOME/.local/share/context-mode" "$HOME/.context-mode"
bash ~/.codex/scripts/sync-skills.sh restore
bash ~/.codex/scripts/sync-skills.sh check
```
Le otto skill globali sono uno snapshot di nove file; restore non sovrascrive conflitti. Le skill native Context Mode sono fornite dal plugin, non da copie manuali. Conservare i monitor locali esistenti.
