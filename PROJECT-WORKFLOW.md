# PROJECT-WORKFLOW — Codex

Manuale operativo per nuovi repository Python, Java, Node.js, Go, Rust e shell su macOS/Linux. Baseline: configurazione stabile del 15 dicembre 2026. Consultare INSTALL.md per installazioni globali, TESTS.md per collaudi isolati e VALIDATION.md per risultati osservati. Gli esempi di scaffolding sono proposte, non test già eseguiti. Non eseguire tutti i blocchi dei linguaggi: sceglierne uno.

## 1. Preparazione

Da una shell con PATH configurato (anche per processi non interattivi):

```bash
codex --version
mise --version
uv --version
for tool in git serena code-review-graph semble mempalace bd dolt rtk; do
  command -v "$tool" || break
done
codex mcp list
bd setup codex --global --check
```

Se manca uno strumento, fermarsi e consultare INSTALL.md. Non eseguire nuovamente setup globali, installatori plugin o modifiche agli hook per ogni repository. Usare un nome univoco per progetto, anche per evitare ambiguità nella memoria. Per un progetto nuovo:

```bash
mkdir -p "$HOME/Developer"
mkdir "$HOME/Developer/my-project" && cd "$HOME/Developer/my-project" && git init
```

Per repository esistenti, entrare nella root con `cd "$(git rev-parse --show-toplevel)"`; non rigenerare manifest o lockfile. I blocchi seguenti sono destinati a repository nuovi e vuoti; interrompere al primo errore. Scegliere versioni runtime coerenti con il progetto, non aggiornare automaticamente quelle esistenti.

## 2. Scaffolding per linguaggio

### Python — uv, Python 3.12+, pytest

```bash
bash -e <<'SH'
mise use python@3.12
uv init --package --python "$(mise where python@3.12)/bin/python3.12"
uv add --dev pytest ruff
mkdir -p tests
printf 'def test_smoke():\n    assert 1 + 1 == 2\n' > tests/test_smoke.py
uv sync
uv run python --version
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
SH
```

Conservare pyproject.toml, uv.lock e src/. Escludere .venv, __pycache__, .pytest_cache e .ruff_cache. Il test smoke verifica il runner, non la logica applicativa. Per progetti senza dipendenze esterne si può usare unittest invece di pytest: `uv run python -m unittest discover -s tests -v`. Serena: verificare che il language server Python risolva import e simboli del package, non soltanto il file di test.

### Java — JDK 21, Maven, Spring Boot opzionale

Esempio Maven standalone con JUnit 5; richiede Maven installato. Le versioni dei plugin qui sono esempi espliciti, non una verifica delle release più recenti.

```bash
bash -e <<'SH'
mise use java@21
java -version
mvn -version
mkdir -p src/main/java/org/example src/test/java/org/example
cat > pom.xml <<'XML'
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example</groupId><artifactId>my-project</artifactId><version>0.1.0-SNAPSHOT</version>
  <properties><maven.compiler.release>21</maven.compiler.release><project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
  <dependencies><dependency><groupId>org.junit.jupiter</groupId><artifactId>junit-jupiter</artifactId><version>5.11.4</version><scope>test</scope></dependency></dependencies>
  <build><plugins>
    <plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-compiler-plugin</artifactId><version>3.13.0</version></plugin>
    <plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-surefire-plugin</artifactId><version>3.5.2</version></plugin>
  </plugins></build>
</project>
XML
cat > src/main/java/org/example/App.java <<'JAVA'
package org.example;
public class App {
    public static int add(int a, int b) { return a + b; }
}
JAVA
cat > src/test/java/org/example/AppTest.java <<'JAVA'
package org.example;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
class AppTest {
    @Test void adds() { assertEquals(3, App.add(1, 2)); }
}
JAVA
mvn -B verify
SH
```

Per Spring Boot usare invece https://start.spring.io/ (Java 21, Maven o Gradle, versione Boot supportata, dipendenze concordate). Estrarre il progetto nella root senza sovrascrivere file esistenti. Eseguire `./mvnw verify` oppure `./gradlew build`. Conservare wrapper e manifest; ignorare target/, build/, .gradle/. Serena: attendere inizializzazione Java e risoluzione classpath; cercare App.add o un metodo del servizio e i riferimenti dal test.

### Node.js — npm, JavaScript o TypeScript

```bash
bash -e <<'SH'
mise use node@24
node --version
npm --version
npm init -y
npm pkg set type=module 'scripts.test=node --test'
mkdir -p src test
printf 'export const add = (a, b) => a + b;\n' > src/index.js
cat > test/index.test.js <<'JS'
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { add } from '../src/index.js';
test('add', () => assert.equal(add(1, 2), 3));
JS
npm install
npm test
SH
```

Alternativa TypeScript: `npm install -D typescript @types/node`, `npx tsc --init`, configurare include, module e target secondo il progetto, convertire i sorgenti e i test, poi `npx tsc --noEmit` e configurare un runner compatibile. Non mescolare npm, pnpm e Bun nello stesso lockfile. Per CI npm usare `npm ci`. Ignorare node_modules/, dist/, coverage/. Serena: verificare simboli JS/TS e riferimenti tra moduli.

### Go — moduli nativi

```bash
bash -e <<'SH'
mise use go@latest
go version
go mod init example.com/my-project
cat > main.go <<'GO'
package main
import "fmt"
func add(a, b int) int { return a + b }
func main() { fmt.Println(add(1, 2)) }
GO
cat > main_test.go <<'GO'
package main
import "testing"
func TestAdd(t *testing.T) {
    if add(1, 2) != 3 { t.Fatal("unexpected result") }
}
GO
gofmt -w main.go main_test.go
go mod tidy
go test ./...
go vet ./...
go build ./...
SH
```

Sostituire il module path con quello reale prima di pubblicare. `go@latest` è una scelta per nuovi progetti: fissare la versione risolta in mise.toml per riproducibilità. Conservare go.mod e go.sum se generato; ignorare binari prodotti. Serena: verificare gopls e riferimenti di add dal test.

### Rust — Cargo

Usare rustup o il toolchain Rust già gestito dal sistema; evitare installazioni concorrenti. Se rustup è il gestore scelto, `rustup component add rustfmt clippy rust-analyzer` per il toolchain attivo.

```bash
bash -e <<'SH'
rustc --version
cargo --version
cargo init --bin --vcs none --name my-project .
cat > src/main.rs <<'RS'
fn add(a: i32, b: i32) -> i32 { a + b }
fn main() { println!("{}", add(1, 2)); }
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn adds() { assert_eq!(add(1, 2), 3); }
}
RS
cargo fmt
cargo fmt --check
cargo test --all-targets
cargo clippy --all-targets -- -D warnings
cargo build
SH
```

Conservare Cargo.toml e Cargo.lock, ignorare target/. Per librerie scegliere `cargo init --lib` invece di --bin. Fissare toolchain con rust-toolchain.toml se necessario. Serena: verificare rust-analyzer e risoluzione dei simboli Cargo.

### Shell — Bash, POSIX sh o Zsh

Esempio Bash compatibile con Bash 3.2 di macOS; richiede ShellCheck e shfmt per lint e formattazione.

```bash
bash -e <<'SH'
mkdir -p bin lib tests
cat > bin/my-project <<'SCRIPT'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' 'hello'
SCRIPT
cat > tests/smoke.sh <<'SCRIPT'
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(bash bin/my-project)" == hello ]]
SCRIPT
chmod +x bin/my-project tests/smoke.sh
bash -n bin/my-project
bash -n tests/smoke.sh
shellcheck -s bash bin/my-project tests/smoke.sh
shfmt -w bin/my-project tests/smoke.sh
shfmt -d bin/my-project tests/smoke.sh
bash tests/smoke.sh
SH
```

Per POSIX sh usare shebang /bin/sh, `sh -n`, `shellcheck -s sh` e test con sh; per Zsh usare `zsh -n` e test Zsh, non presumere che ShellCheck supporti Zsh. Verificare su BSD e GNU. Bats è opzionale per suite Bash. Serena/CRG: verificare il supporto effettivo del dialetto e delle estensioni, non dichiarare PASS sulla sola presenza del server.

## 3. Baseline Git e igiene

Creare README con scopo e comandi di test, .gitignore specifico del linguaggio e, se necessario, .env.example senza segreti. Non sovrascrivere .gitignore esistente. Escludere cache, build, credenziali e database locali degli strumenti; verificare `git status --short --ignored`. In particolare valutare `.serena/`, `.code-review-graph/`, `.beads/`, `mempalace.yaml` ed `entities.json` secondo contenuto e policy del progetto: non ignorare automaticamente specifiche condivise o configurazioni utili. Non committare memoria privata o indici contenenti sorgenti riservati. Creare un commit iniziale solo dopo revisione esplicita dei file (`git add` selettivo, `git diff --cached`, `git commit -m "Initial scaffold"`). Nessun push automatico.

## 4. Inizializzazione strumenti per repository

### Serena 2.1.0

La configurazione globale usa LSP, REPL e `--project-from-cwd`; l'attivazione avviene all'avvio di Codex nella root. Non è obbligatorio creare manualmente un indice Serena. Per inizializzazione esplicita, controllare `serena project --help`, `serena project create --help` e `serena project index --help`: se presenti nella versione installata, usare la sintassi mostrata per root e linguaggio; non imporre flag non verificati. Non rigenerare un project.yml già esistente. Controllare `SERENA_HOME` (baseline ~/.local/share/serena) e i language server nel prompt di verifica sotto. Dashboard locale: http://localhost:24282/dashboard/index.html (porta effettiva dai log). Se manca un LSP, verificare runtime e istruzioni Serena; non mascherare errori con grep.

### Code Review Graph 2.4.0

```bash
code-review-graph build --repo "$PWD"
code-review-graph status --repo "$PWD"
code-review-graph search add --repo "$PWD"
```

Sostituire add con un simbolo reale. Il server MCP globale usa `serve --auto-watch`; non rieseguire `install --platform codex` per ogni repository, né ripristinare il vecchio hook di aggiornamento. Verificare nodi e file indicizzati, non soltanto exit code. Dopo una modifica autorizzata, attendere il watcher con Codex attivo, ripetere status e search. Se non aggiorna, verificare il server e rieseguire build manualmente, distinguendo aggiornamento manuale da automatico. Il grafo non sostituisce test o analisi LSP. Per shell o linguaggi non riconosciuti registrare supporto parziale.

### Semble 0.9.1

Non occorre reinstallare skill/MCP o inizializzare un database separato per ogni repo. Eseguire una prima ricerca semantica, adattando la query:

```bash
semble search "application entry point and tests" "$PWD" \
  --content all --top-k 5 --max-snippet-lines 10 --format text
```

Verificare risultati pertinenti e, in Codex, search e find_related via MCP. Cache globale separata dal repository secondo configurazione.

### MemPalace 3.12.0

Prima controllare `mempalace status` e `mempalace init --help`. Usare lo stesso embedding del palace esistente (EmbeddingGemma). Non inizializzare nuovamente il database globale né cambiare modello. Per un progetto non ancora registrato:

```bash
mempalace init . --embedding-model embeddinggemma \
  --lang it,en --no-llm --yes --auto-mine
mempalace status
```

Controllare mempalace.yaml ed entities.json generati, wing/room e assenza di errori di embedding. La memoria è condivisa nel palace globale ma organizzata per progetto; non equivale a isolamento fisico o controllo accessi. Evitare segreti nei prompt e nei file indicizzati. Per repository esistente già registrato non ripetere init. Per mining manuale consultare `mempalace mine --help`; non usarlo durante test di acquisizione automatica. Dopo una sessione normale con daemon, uscire con /exit, attendere mining e verificare:

```bash
mempalace status
mempalace search "identificativo univoco del progetto"
tail -n 60 "$HOME/.mempalace/hook_state/hook.log"
```

Usare un identificativo realmente comunicato nella sessione. In una nuova sessione chiedere di recuperarlo senza nominare MemPalace. PASS solo con dato corretto e chiamata MCP osservata. Per checkpoint e aggiornamenti ADR seguire MP-01..07 in TESTS.md. La patch locale della 3.12.0 va preservata secondo INSTALL.md; non applicarla a versioni diverse.

### Beads 1.4.0 + Dolt

Per progetti sostanziali, non per una modifica minima. Dalla root Git:

```bash
bd init --init-if-missing --non-interactive --stealth --skip-agents --skip-hooks
bd where
bd dolt status
bd status
bd prime
bd list
bd ready
bd blocked
```

`bd doctor` è diagnostica aggiuntiva: alcuni controlli possono non essere applicabili al backend embedded. Non rieseguire setup globale, non sovrascrivere AGENTS.md, non creare hook Git o sincronizzazioni remote senza autorizzazione. Stealth mantiene il tracking locale; valutare modalità condivisa separatamente per team. Dopo pianificazione: `bd graph --all`, `bd list --all`, `bd ready`, `bd status`. Verificare dipendenze reali, non soltanto gerarchia epic/figli.

### Agent OS e Superpowers

Per progetto sostanziale inizializzare solo la struttura minima, senza upstream installer:

```bash
mkdir -p agent-os/standards
if [ ! -e agent-os/standards/index.yml ]; then
  printf '{}\n' > agent-os/standards/index.yml
fi
```

Le skill globali agent-os-plan-product, agent-os-shape-spec, agent-os-discover-standards, agent-os-index-standards e agent-os-inject-standards gestiscono prodotto, requisiti e standard. Non inventare standard normativi né sovrascrivere quelli approvati. Superpowers gestisce brainstorming, writing-plans, TDD, implementazione e review. Beads è la fonte dello stato esecutivo persistente. Non duplicare il backlog in TODO Markdown. Le directory prodotto/spec si creano quando necessarie.

## 5. Avvio e verifica integrata

Per sviluppo sostanziale: `codex --no-daemon -p economy`. Per piccoli interventi: `codex --no-daemon -p minimal`. Per test MemPalace con daemon: `codex` (controllare modello attivo). Altri preset in INSTALL.md. Non modificare la configurazione globale per attivare un progetto. In Codex controllare /hooks e /mcp se disponibili; approvare soltanto hook attesi.

Prompt da incollare dopo lo scaffolding e l'inizializzazione:

> Verifica il repository corrente e la configurazione degli strumenti, senza modificare sorgenti, configurazioni globali o stato dei task. Leggi AGENTS.md e le istruzioni native pertinenti. Serena: verifica progetto attivo, LSP del linguaggio, initial_instructions, serena_repl, ricerca di un simbolo reale, corpo e riferimenti. CRG: leggi statistiche e grafo esistente, verifica una relazione o impact radius reale. Semble: esegui search e find_related. MemPalace: verifica disponibilità MCP e recupero di una memoria di questo progetto, se esiste. Context7: risolvi una libreria effettivamente usata e recupera documentazione pertinente; se nessuna dipendenza è presente usa il runtime o marca N/A. Context Mode: esegui ctx_doctor e ctx_stats, verifica ctx_execute e ctx_search su un marker innocuo, senza indicizzare segreti. RTK: verifica esecuzione di un comando Git e relativa evidenza. Beads: se inizializzato, leggi stato e ready senza creare task. Agent OS e Superpowers: verifica skill disponibili e standard applicabili. Esegui i test del linguaggio senza installare dipendenze nuove. Riporta PASS, FAIL, PARTIAL o N/A con evidenza per ogni controllo; non sostituire un tool guasto con un altro per dichiarare successo. Nessun commit o push.

Context Mode crea il contesto per sessione; non serve un init manuale per repo. Il test marker può scrivere nel suo indice, non nei sorgenti. Context7 non richiede un indice per progetto. RTK è globale: `rtk gain` mostra statistiche aggregate, non dimostra da solo l'intercettazione di uno specifico comando. Verificare log o history per il comando eseguito. L'intercettazione automatica Context Mode non è stata completamente validata nella baseline. Un progetto vuoto può non avere simboli, relazioni o memorie: segnare N/A e ripetere dopo scaffolding/sessione.

## 6. Workflow quotidiano

Prompt iniziale per progetto sostanziale:

> Segui il workflow globale. Analizza requisiti e standard del progetto, chiarisci le decisioni mancanti e attendi la mia approvazione prima di implementare. Coordina Agent OS e Superpowers senza duplicare la raccolta requisiti. Prepara specifica e piano tecnico, quindi organizza attività persistenti e dipendenze in Beads. Usa delegazione nativa quando appropriata e revisione indipendente per modifiche sostanziali. Esegui test, lint e build del progetto. Aggiorna lo stato dei task solo sulla base del lavoro effettivamente verificato. Non modificare la configurazione globale, non eseguire commit o push senza autorizzazione.

Sequenza: requisiti → approvazione → specifica/standard → piano → task → implementazione TDD → review indipendente → test/build → aggiornamento Beads → riepilogo. Per modifiche minime usare minimal e saltare pianificazione pesante; non presumere che tutti gli hook siano disattivati. Serena per simboli, Semble per scoperta semantica, CRG per dipendenze e impatto, Context7 per API, Context Mode per output estesi, RTK per output CLI, MemPalace per fatti storici. Le decisioni approvate vanno anche in specifiche/ADR versionati: la memoria non sostituisce documentazione autorevole.

## 7. Chiusura e manutenzione

```bash
git diff --check
git status --short
# Se Beads è inizializzato:
bd status
bd list --all
# Se CRG è inizializzato:
code-review-graph status --repo "$PWD"
```

Ripetere i test specifici del linguaggio, controllare differenze e task aperti. Uscire da Codex e attendere MemPalace. Verificare la memoria quando sono state prese decisioni significative. Conservare i vecchi monitor personali insieme a Token Monitor e Agent Profiler; non rimuoverli durante pulizie. Per backup chiudere app, daemon e writer, poi usare ~/.codex/scripts/backup.sh e backup-verify.sh secondo RESTORE.md. Il backup Codex non sostituisce il backup dei repository e dei database Beads locali.

## 8. Provenienza e limiti

Comandi CRG, Semble, MemPalace, Beads e configurazione Serena ricavati da Codex-install(1).md, AGENTS(1).md e INSTALL.md/TESTS.md della migrazione. Scaffolding, versioni runtime di esempio, smoke test e prompt integrato sono nuove proposte. Non sono stati eseguiti su tutti e sei i linguaggi né su Linux; verificare supporto LSP/parser e sintassi delle CLI installate. Non sono state verificate online le release correnti. La guida non modifica alcun file globale e non introduce un harness.
