#!/usr/bin/env bash
set -u

# Initialize an existing Git repository without changing global tool configuration.
ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export XDG_STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
export XDG_BIN_HOME="${XDG_BIN_HOME:-$HOME/.local/bin}"
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
export SERENA_HOME="${SERENA_HOME:-$XDG_DATA_HOME/serena}"
export CRG_HOME="${CRG_HOME:-$XDG_DATA_HOME/code-review-graph}"
export SEMBLE_CACHE_LOCATION="${SEMBLE_CACHE_LOCATION:-$XDG_CACHE_HOME/semble}"
export CONTEXT_MODE_DATA_DIR="${CONTEXT_MODE_DATA_DIR:-$XDG_DATA_HOME/context-mode}"
export AGENT_OS_HOME="${AGENT_OS_HOME:-$XDG_DATA_HOME/agent-os}"
case ":$PATH:" in *":$XDG_BIN_HOME:"*) ;; *) export PATH="$PATH:$XDG_BIN_HOME";; esac

failures=0
partials=0
run() {
    local label=$1 rc
    shift
    printf '\n=== %s ===\n' "$label"
    "$@"; rc=$?
    if [ "$rc" -eq 0 ]; then printf 'PASS (exit status): %s\n' "$label"; else
        printf 'FAIL: %s (exit %s)\n' "$label" "$rc" >&2
        failures=$((failures+1))
    fi
    return "$rc"
}
confirm() {
    local answer
    [ -t 0 ] || return 1
    printf '%s [y/N] ' "$1"
    read -r answer || return 1
    case "$answer" in y|Y|yes|YES) return 0;; *) return 1;; esac
}
printf 'Repository: %s\n' "$ROOT"
git status --short
for tool in serena code-review-graph semble mempalace bd codex rtk; do
    run "Executable: $tool" command -v "$tool"
done
if [ "$failures" -ne 0 ]; then echo 'Install missing tools before continuing.' >&2; exit 1; fi

# Default language selection for a configuration and scripting repository.
# Pass language IDs as arguments to override this selection.
if [ "$#" -eq 0 ]; then set -- python bash yaml toml json typescript; fi
for language in "$@"; do
    run "Serena dependency: $language" serena download-ls-dependencies "$language"
done
if [ ! -f .serena/project.yml ]; then
    run 'Serena project creation' serena project create --index
else
    echo 'SKIP: existing Serena project configuration preserved.'
fi
printf '\n=== Serena project health check ===\n'
health_output=$(serena project health-check 2>&1)
health_rc=$?
printf '%s\n' "$health_output"
if [ "$health_rc" -eq 0 ]; then
    echo 'PASS: Serena project health check'
elif printf '%s\n' "$health_output" | grep -q 'No symbols found in target file'; then
    echo 'PARTIAL: Serena symbol check inconclusive; verify via MCP.'
    partials=$((partials+1))
else
    echo 'FAIL: Serena project health check' >&2
    failures=$((failures+1))
fi
run 'Code Review Graph build' code-review-graph build --repo "$ROOT"
run 'Code Review Graph status' code-review-graph status --repo "$ROOT"
run 'Semble initial search' semble search 'project architecture configuration and tests' "$ROOT" --content all --top-k 5 --max-snippet-lines 10 --format text

run 'MemPalace status before initialization' mempalace status
if [ -f mempalace.yaml ]; then
    echo 'SKIP: existing MemPalace project configuration preserved.'
elif confirm 'Initialize and mine this project in MemPalace ONLY if not already registered?'; then
    run 'MemPalace project initialization' mempalace init . --embedding-model embeddinggemma --lang it,en --no-llm --auto-mine
else
    echo 'SKIP: MemPalace initialization; existing memory preserved.'
fi
run 'MemPalace status' mempalace status

if confirm 'Initialize local Beads project state (stealth mode)?'; then
    run 'Beads initialization' bd init --init-if-missing --non-interactive --stealth --skip-agents --skip-hooks
    run 'Beads location' bd where
    run 'Beads database status' bd dolt status
    run 'Beads status' bd status
    run 'Beads context' bd prime
    for check in artifacts conventions pollution; do
        run "Beads doctor: $check" bd doctor "--check=$check"
    done
    run 'Beads ready tasks' bd ready
    run 'Beads blocked tasks' bd blocked
else
    echo 'SKIP: Beads initialization and project checks.'
fi
if [ -e agent-os/standards/index.yml ]; then
    echo 'PASS: existing Agent OS standards index preserved.'
elif confirm 'Create an empty Agent OS standards index?'; then
    run 'Agent OS standards directory' mkdir -p agent-os/standards && run 'Agent OS standards index' bash -c 'set -C; printf "{}\n" > agent-os/standards/index.yml'
else
    echo 'SKIP: Agent OS standards initialization.'
fi
run 'Agent OS source directory' test -d "$AGENT_OS_HOME"
run 'Code Review Graph final status' code-review-graph status --repo "$ROOT"
run 'Semble final search' semble search 'configuration and implementation entry points' "$ROOT" --top-k 5 --max-snippet-lines 10 --format text
run 'RTK statistics' rtk gain
run 'Codex MCP inventory' codex mcp list
installed_plugins() {
    local output rc
    output=$(codex plugin list) || return $?
    printf '%s\n' "$output" | grep -E '^[^[:space:]]+[[:space:]]+installed([,[:space:]]|$)'
    rc=$?
    if [ "$rc" -eq 1 ]; then echo 'No installed plugins matched.'; return 0; fi
    return "$rc"
}
run 'Codex installed plugin inventory' installed_plugins
run 'Final Git status' git status --short
printf '\nCLI checks with nonzero exit status: %s\n' "$failures"
printf 'Inconclusive checks: %s\n' "$partials"
echo 'CLI success does not prove authenticated MCP, hook, or memory functionality.'
cat <<'PROMPT'

=== Suggested Codex prompt (run codex from this repository) ===
Perform project onboarding and an integration health check. Do not start implementation.
Use actual integration tools, not fallback commands presented as integration success.
Verify Serena project activation, REPL, language servers, symbol navigation and onboarding; complete onboarding if needed. Test a Bash file with declared functions and a Python file with functions or classes if the CLI health check found no symbols.
Verify Code Review Graph graph queries, architecture and auto-watch configuration; Semble semantic search; MemPalace project recall and lifecycle configuration; Beads project database and task visibility; Agent OS adapters and standards index; Context Mode diagnostics and persistence; Context7 connectivity and OAuth; RTK native hook execution; and Superpowers plugin and skills.
Report PASS, PARTIAL, FAIL, SKIPPED or NOT TESTED for each integration, with concrete evidence. Distinguish configuration inspection from actual execution and report checks requiring a new session or user authorization.
Do not modify source code, global configuration, AGENTS.md or hooks.json. Do not create tasks, invent standards or overwrite existing memory. Do not commit or push.
PROMPT
[ "$failures" -eq 0 ]
