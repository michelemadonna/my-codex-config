# Installation

This guide describes a clean installation of the native Codex configuration in this repository. The repository is the source of truth for configuration; backups are for recovering machine-specific state and historical data.

## 1. Supported platforms and validation status

Target platforms: macOS Intel and Apple Silicon, Linux x86_64 and ARM64. Use the same Bash procedures on all four targets. Homebrew and mise are optional, not mandatory. Do not run installation as root.

The December 18, 2026 installation on Ubuntu 26 x86_64 validated deployment, idempotence, managed integration snapshots, runtime configuration, and RTK standalone tests. Full Codex integration tests, OAuth on this installation, rollback testing and the other target architectures remain to be validated. The earlier macOS Intel baseline used Codex 0.177.4; the current Linux baseline uses 0.178.0.

No external Codex harness, OpenCodex, OMX, Basic Memory, CodeGraph, Bun or standalone Dolt is required. OffSec is a placeholder, not a working integration.

## 2. Versions and environment

| Component | Baseline |
|---|---|
| Codex CLI | 0.178.0 |
| Python for MemPalace | 3.12.16 |
| Python for other tools | 3.13.18 |
| Node.js | 22.22.1 |
| uv | 0.13.17 |
| MemPalace | 3.12.0 + PR #3001 |
| Serena | 2.1.0 |
| Semble | 0.9.1, MCP extra |
| Code Review Graph | 2.4.0, communities extra |
| RTK | 1.3.0 |
| Beads | 1.4.0 |
| Superpowers plugin | 7.1.0 |
| MemPalace plugin | 3.12.0 |
| Context Mode plugin | 2.2.21 |
| Context7 setup CLI (snapshot audit only) | 0.13.5 |
| Agent OS | e892e61d322759165e7d9173e92c1010406c9f4d |

Install Git, curl, Bash, tar, gzip, zstd, lsof, Node/npm and uv through trusted platform-specific channels. Install Python versions through uv, mise or another compatible manager. Ensure native build tools are available when required by optional language servers. Node and uv versions above are observed baselines, not enforced by the commands below. Marketplace commands may resolve newer plugin versions; compare the installed versions before deployment.

Clone the repository into a development directory of your choice. Run subsequent repository-relative commands from its root. Set the following environment in your shell startup configuration as appropriate; do not overwrite existing XDG preferences.

```bash
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
export PATH="$HOME/.local/bin:$PATH"
mkdir -p "$HOME/.local/bin" "$HOME/.local/lib/node_modules" \
  "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_STATE_HOME" "$XDG_CACHE_HOME"
```

Ensure the PATH is also available to Codex and non-interactive child processes. If using a personal npm prefix, create its `lib/node_modules` directory before running npm/npx. Do not force a new npm prefix over an existing working setup.

## 3. Preserve existing state

For an existing installation, close Codex sessions and stop processes using its databases before taking a consistent backup. Follow [RESTORE.md](RESTORE.md). Preserve authentication, sessions, archived sessions, attachments, generated images, memories, memories_v2, history.jsonl, session_index.jsonl and all SQLite databases. Preserve plugin state and external tool data. Never copy live SQLite databases without their associated state or delete WAL/SHM files while processes are active. Use SQLite backup and integrity checks where appropriate.

Keep the Git checkout separate from `~/.codex`. Do not delete the runtime directory or replace it with a clone. On a migration, archive conflicting legacy configuration before deploying; retain authentication and historical data. Do not remove unrelated desktop plugins or runtime packages.

## 4. Codex CLI and Python tools

If Codex is already installed and authenticated, keep the working installation. For a fresh CLI installation, use the official npm package at the baseline version if available. The desktop application is optional.

```bash
npm install -g @openai/codex@0.178.0
codex --version
codex login
codex login status
```

For headless authentication use `codex login --device-auth` instead of `codex login`. Avoid competing CLI installations. Never commit credentials.

Install the Python runtimes if not already available (`uv python install 3.12.16 3.13.18` is one option). Then install the pinned tools:

```bash
bash <<'BASH'
set -euo pipefail
P12="$(uv python find 3.12.16)"
P13="$(uv python find 3.13.18)"
uv tool install --no-python-downloads --python "$P12" 'mempalace==3.12.0'
uv tool install --no-python-downloads --python "$P13" 'serena-agent==2.1.0'
uv tool install --no-python-downloads --python "$P13" 'semble[mcp]==0.9.1'
uv tool install --no-python-downloads --python "$P13" 'code-review-graph[communities]==2.4.0'
uv tool list
BASH
```

Do not reinstall a patched MemPalace environment unnecessarily. If upgrading or reinstalling, reassess and reapply the patch only if applicable.

## 5. MemPalace checkpoint compatibility patch

MemPalace 3.12.0 requires the archived patch from [PR #3001](https://github.com/MemPalace/mempalace/pull/3001), commit `8e7f6ead3975200597dbe551f751ad57bff2e98a`. It corrects Codex rollout handling when user messages are represented by `response_item` records, preserves canonical event handling, excludes injected/system/subagent-parent content and protects checkpoint acknowledgement and duplicate handling. Without it, automatic mining/checkpointing can miss genuine user turns.

Run from the repository root. Stop active MemPalace consumers first. The patch is version-specific and must not be blindly applied to newer releases.

```bash
bash <<'BASH'
set -euo pipefail
umask 077
PATCH="$PWD/patches/mempalace/3.12.0-pr3001.patch"
PY="$(uv tool dir)/mempalace/bin/python"
EXPECTED=249b1f10655b408feea46d03362ac6244089caf9a5457e86b6ad90d4317fea40
"$PY" - "$PATCH" "$EXPECTED" <<'PY'
import hashlib, sys
from pathlib import Path
from importlib.metadata import version
assert version('mempalace') == '3.12.0'
assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest() == sys.argv[2]
PY
PKG="$("$PY" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
BACKUP="${XDG_STATE_HOME:-$HOME/.local/state}/ai-backups/mempalace/pr3001-$(date +%Y%m%d-%H%M%S)-$$"
mkdir -p "$BACKUP"
cp -p "$PKG/mempalace/hooks_cli.py" "$BACKUP/"
cp "$PATCH" "$BACKUP/"
(cd "$BACKUP"; git apply --include='tests/test_codex_checkpoint_response_items.py' "$PATCH")
cd "$PKG"
if git apply --reverse --check --include=mempalace/hooks_cli.py "$PATCH"; then
  echo 'Patch already applied'
else
  git apply --check --include=mempalace/hooks_cli.py "$PATCH"
  git apply --include=mempalace/hooks_cli.py "$PATCH"
fi
# Install test-only dependencies outside the actual tool environment.
if ! uv pip install --python "$PY" --target "$BACKUP/test-deps" pytest || \
   ! PYTHONPATH="$BACKUP/test-deps" "$PY" -m pytest -v "$BACKUP/tests/test_codex_checkpoint_response_items.py"; then
  cp -p "$BACKUP/hooks_cli.py" "$PKG/mempalace/hooks_cli.py"
  echo 'ERROR: Regression test failed; original file restored' >&2
  exit 1
fi
git apply --reverse --check --include=mempalace/hooks_cli.py "$PATCH"
echo "PASS: Patch verified; backup: $BACKUP"
BASH
```

The Linux installation reported a successful patch and regression test run. The test invocation above explicitly uses the installed tool interpreter; this revised invocation still needs execution on the target. Preserve the patch in Git and never include private session data in regression fixtures.

## 6. Native binaries: RTK and Beads

Install official release binaries into `~/.local/bin`, without a mandatory package manager or standalone Dolt. The following architecture selection and release checksums cover all four target platforms. Linux x86_64 was executed successfully.

```bash
bash <<'BASH'
set -euo pipefail
case "$(uname -s):$(uname -m)" in
 Linux:x86_64) R=rtk-x86_64-unknown-linux-musl; RS=cdef84131115926a1a9c42aa4ec24cdadfac430d757f90424d3c07876aa83163; B=beads_1.4.0_linux_amd64; BS=aa15ed0645ad56ccccfb152d636c88877a3b8715c5c0c4a517da72dab0b81c5d;;
 Linux:aarch64|Linux:arm64) R=rtk-aarch64-unknown-linux-musl; RS=82c3f2e3e60dc11f7e2c55656ca262fd52108ebe521f5cd3cae90c6a17691dc9; B=beads_1.4.0_linux_arm64; BS=aeeb3adf3bec5d6d85a682d6e45db42f674d0f874e4dd17b8cc75047dd233ad0;;
 Darwin:x86_64) R=rtk-x86_64-apple-darwin; RS=c60a043078b119053d9ddad781778007f1483e78e567900a3218dc5a48b6ee2f; B=beads_1.4.0_darwin_amd64; BS=bbf73cc13c9c40ab5a298c47ad61166e36855b331689021ff25a10d4b22944d5;;
 Darwin:arm64) R=rtk-aarch64-apple-darwin; RS=f815ede4d19294150fb4d5cd6be337a2007ac621b8d3f669f5c9dce7996ef134; B=beads_1.4.0_darwin_arm64; BS=2bb68c65ba44767c92c8958ad75faab36b0586da00825430c7fb0af252720039;;
 *) echo 'Unsupported platform' >&2; exit 1;;
esac
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$HOME/.local/bin"
fetch() {
  local name="$1" url="$2" sha="$3" version="$4" actual binary
  if command -v "$name" >/dev/null 2>&1; then
    if "$name" --version | grep -F "$version"; then return; fi
    echo "Conflicting installed binary: $name" >&2; return 1
  fi
  mkdir -p "$T/$name/extracted"
  curl -fL --retry 3 "$url" -o "$T/$name/archive.tar.gz"
  if command -v sha256sum >/dev/null; then
    actual="$(sha256sum "$T/$name/archive.tar.gz" | awk '{print $1}')"
  else
    actual="$(shasum -a 256 "$T/$name/archive.tar.gz" | awk '{print $1}')"
  fi
  test "$actual" = "$sha"
  tar -xzf "$T/$name/archive.tar.gz" -C "$T/$name/extracted"
  binary="$(find "$T/$name/extracted" -type f -name "$name" -print -quit)"
  test -n "$binary"
  install -m 755 "$binary" "$HOME/.local/bin/$name"
}
fetch rtk "https://github.com/rtk-ai/rtk/releases/download/v1.3.0/$R.tar.gz" "$RS" 1.3.0
fetch bd "https://github.com/gastownhall/beads/releases/download/v1.4.0/$B.tar.gz" "$BS" 1.4.0
hash -r
rtk --version
bd --version
command -v rtk bd
BASH
```

Beads uses its own supported database backend. Validate `bd dolt status` after project initialization; do not install a separate Dolt executable unless deliberately selecting a backend that requires one.

## 7. Agent OS

```bash
bash <<'BASH'
set -euo pipefail
A="${XDG_DATA_HOME:-$HOME/.local/share}/agent-os"
REV=e892e61d322759165e7d9173e92c1010406c9f4d
if [ ! -e "$A" ]; then
  git clone https://github.com/buildermethods/agent-os.git "$A"
  git -C "$A" checkout --detach "$REV"
fi
test "$(git -C "$A" rev-parse HEAD)" = "$REV"
test -z "$(git -C "$A" status --porcelain)"
BASH
```

The five repository skills are Codex adapters, not verbatim upstream skills. They read the pinned upstream commands at invocation and adapt them to Codex modes, approved standards, Superpowers and Beads. Do not replace them with raw upstream commands.

## 8. Bootstrap native integrations

On a fresh configuration only, run the installers before deploying canonical files. Do not rerun setup commands over the deployed configuration simply to fix a diagnostic warning.

```bash
bash <<'BASH'
set -euo pipefail
codex plugin add superpowers@openai-curated-remote
codex plugin marketplace add MemPalace/mempalace
codex plugin add mempalace@mempalace
codex plugin marketplace add mksglu/context-mode
codex plugin add context-mode@context-mode
serena setup codex
semble install --agent codex --type mcp skill --yes
bd setup codex --global
codex plugin list | grep -iE '\binstalled\b' | grep -viE 'not installed|uninstalled'
codex mcp list
BASH
```

RTK and Context7 integration files are already provided by the repository. Do not run `rtk init -g`, `rtk init --codex --global` or `ctx7 setup` against the deployed configuration. Their generated artifacts were audited in isolated homes. Context7 uses OAuth, not an API key.

## 9. Deploy canonical configuration

Run from the repository root after installing the tools. Ensure `managed-integrations.json`, `scripts/deploy.sh`, the archived patch and all canonical configuration files are present and tracked in the intended revision. Close active Codex sessions before changing configuration.

```bash
bash scripts/deploy.sh
bash scripts/deploy.sh
source "$HOME/.codex/environment.sh"
bd setup codex --global --check
bash "$HOME/.codex/scripts/sync-skills.sh" check
codex mcp list
codex plugin list | grep -iE '\binstalled\b' | grep -viE 'not installed|uninstalled'
```

Deployment deliberately overwrites repository-owned configuration, unlike the conflict-avoiding restore helper. It renders platform-specific paths, preserves relevant local desktop configuration and trust where applicable, verifies managed snapshots, backs up changed files and validates TOML, JSON and shell syntax. The second run must report zero changed files. The observed Linux run validated 43 files, seven profiles, 15 hooks and nine global skill files. Rollback behavior has not been fault-injection tested.

The generated `environment.sh` must be sourced where needed. Context Mode uses `$XDG_DATA_HOME/context-mode` with `~/.context-mode` as a compatibility symlink. Do not overwrite an existing real directory; reconcile its data first. Preserve existing Beads, Dolt and graph data even when standalone Dolt is not installed.

Managed Context7 and Beads blocks must remain byte-identical to their audited upstream snapshots. Custom workflow and memory rules belong outside the markers. RTK.md is upstream-owned; its AGENTS.md reference is rendered from the repository placeholder. The literal `rtk hook codex` and `bd codex-hook EVENT` commands are preserved. Do not regenerate these blocks during every deployment. Update the manifest intentionally when upgrading integrations.

## 10. Configure external runtime state

### Serena and RTK initialization

```bash
bash <<'BASH'
set -euo pipefail
source "$HOME/.codex/environment.sh"
if [ ! -f "$SERENA_HOME/serena_config.yml" ]; then serena init; fi
rtk ls "$HOME/.codex"
rtk config --create
rtk gain
BASH
```

On an existing RTK installation, skip `rtk config --create` if the configuration already exists. Obtain its actual path from `rtk config` (the `Config:` line). On Linux the observed config is `$XDG_CONFIG_HOME/rtk/config.toml`, while databases are in `$XDG_DATA_HOME/rtk`. On macOS the observed historical data location is `~/Library/Application Support/rtk`; inspect the actual configuration path rather than assuming it is the data directory.

Back up both generated configuration files privately before editing. Set the following existing top-level YAML keys in `$SERENA_HOME/serena_config.yml`, preserving all other settings and comments:

```yaml
language_backend: LSP
agent_interface: REPL
gui_log_window: false
web_dashboard: true
web_dashboard_open_on_launch: false
web_dashboard_interface: browser
web_dashboard_listen_address: 127.0.0.1
```

In the existing RTK TOML `[tracking]` section, set `history_days = 3650` and retain `enabled = true`. Keep the separate `[retriever]` retention at its default 30 days. Do not replace the entire file. The Serena authentication secret must remain private; if exposed, stop Serena consumers and rotate it once, not at every deployment. Never print the complete YAML into logs or commit it.

The following repeatable block applies only these settings, preserves comments and validates the RTK semantic diff. It does not rotate secrets.

```bash
bash <<'BASH'
set -euo pipefail
umask 077
source "$HOME/.codex/environment.sh"
export RTK_CONFIG="$(rtk config | sed -n 's/^Config: //p')"
"$(uv python find 3.13)" - <<'PY'
import os, re, shutil, tomllib
from pathlib import Path
from datetime import datetime
s = Path(os.environ['SERENA_HOME']) / 'serena_config.yml'
r = Path(os.environ['RTK_CONFIG'])
for p in (s,r):
    if not p.is_file() or p.is_symlink(): raise SystemExit(f'Invalid config: {p}')
a,b = s.read_text(),r.read_text()
settings = dict(language_backend='LSP', agent_interface='REPL', gui_log_window='false', web_dashboard='true', web_dashboard_open_on_launch='false', web_dashboard_interface='browser', web_dashboard_listen_address='127.0.0.1')
for k,v in settings.items():
    a,n = re.subn(rf'(?m)^{k}:[^\n]*$',f'{k}: {v}',a)
    if n != 1: raise SystemExit(f'Unexpected setting: {k}')
expected = tomllib.loads(b)
expected['tracking']['history_days'] = 3650
b,n = re.subn(r'(?m)^history_days[ \t]*=[ \t]*\d+[ \t]*$', 'history_days = 3650',b)
if n != 1 or tomllib.loads(b) != expected: raise SystemExit('Unexpected RTK changes')
backup = Path(os.environ['XDG_STATE_HOME']) / 'codex-backups' / datetime.now().strftime('runtime-config-%Y%m%d-%H%M%S-%f')
backup.mkdir(parents=True,mode=0o700)
for p in (s,r): shutil.copy2(p,backup/p.name)
try:
    for p,t in ((s,a),(r,b)):
        p.write_text(t); p.chmod(0o600)
except BaseException:
    for p in (s,r): shutil.copy2(backup/p.name,p)
    raise
print(f'PASS: Runtime settings updated; backup: {backup}')
PY
rtk config | grep -A 2 '^\[tracking\]'
rtk verify
BASH
```

The Linux baseline passed 151/151 RTK filter tests, database integrity checks and output recall. `rtk verify` reported the hook check as SKIP; this does not establish whether the native Codex hook runs. Verify the actual hook in Codex before declaring integration success.

### Serena language servers (optional prefetch)

Serena 2.1.0 exposes 79 built-in server identifiers. Language servers are normally prepared on demand. Prefetch only the languages needed by your projects. The following 13 completed dependency preparation on the Linux baseline:

```bash
source "$HOME/.codex/environment.sh"
serena download-ls-dependencies python java typescript cpp bash lua yaml toml json ansible html scss php
```

Seven additional servers failed due to missing external prerequisites. They are optional, not installation blockers:

| Server | Required remediation |
|---|---|
| rust | Install rust-analyzer for the selected Rust toolchain; with rustup use `rustup component add rust-analyzer`. |
| go | Install a compatible pinned gopls release and expose it on PATH. |
| swift | Install a Swift toolchain providing sourcekit-lsp. |
| powershell | Install PowerShell 7+ (`pwsh`). |
| terraform | Install Terraform CLI. |
| csharp | Install .NET runtime 10.0 or a compatible higher version. |
| ruby | Install matching Ruby development headers and build tools; retry `gem install ruby-lsp -v 0.26.8` in the configured user gem environment. |

Choose compatible toolchain versions for the host and project; these optional toolchains have not been pinned or installed by this guide. On Debian/Ubuntu the Ruby error specifically indicated missing ruby.h (typically ruby-dev or the matching versioned development package). On macOS use a Ruby installation with matching headers. Do not use sudo gem install as a workaround. Retry only the required server after resolving its prerequisite. Successful prefetch is not a functional LSP test.

## 11. Context7 OAuth and hook authorization

The canonical configuration already declares `https://mcp.context7.com/mcp/oauth`. Do not register a duplicate server.

```bash
codex mcp login context7
codex mcp get context7
codex mcp list
```

Complete browser authorization. If migrating an old API-key configuration, remove the obsolete credential from active configuration and revoke it through the Context7 dashboard after confirming OAuth. Never commit tokens. The Linux OAuth step remains pending.

Start Codex in a trusted test repository and inspect `/hooks`. Review and authorize the expected native hooks through Codex; do not copy old trust hashes or bypass sandbox permissions. Restart sessions after changing runtime configuration. Verify RTK by observing an actual Bash command rewrite and increased `rtk gain` statistics. The configured RTK hook must appear exactly once.

## 12. Profiles and agents

| Profile | Main model | Effort |
|---|---|---|
| default | gpt-6-luna | low |
| minimal | gpt-6-luna | low |
| ultra-economy | gpt-6-luna | high |
| economy | gpt-6.1-terra | high |
| balanced | gpt-6.2-sol | high |
| deep | gpt-6.2-sol | xhigh |
| frontier | gpt-6.2-astra | high |
| free | z-ai/glm-5.3:free | high |

The seven named profiles are repository files. Minimal disables agents and Superpowers; free disables agents and uses OpenRouter. Free remains unvalidated. Supply OPENROUTER_API_KEY privately only when using that provider. Enabled profiles use the canonical agent definitions:

| Agent | Model | Effort | Sandbox |
|---|---|---|---|
| explorer | gpt-6-luna | medium | read-only |
| executor | gpt-6-luna | high | workspace-write |
| advanced_executor | gpt-6.1-terra | medium | workspace-write |
| reviewer | gpt-6.2-sol | high | read-only |
| reasoner | gpt-6.2-sol | xhigh | read-only |
| deep_reasoner | gpt-6.2-astra | high | read-only |
| offsec | gpt-6.2-sol | high | workspace-write (placeholder) |

Use `codex --no-daemon -p economy` for embedded profile tests and normal daemon sessions for memory tests. Preserve the native multi_agent_v2 settings and agent permissions. The canonical configuration files take precedence over this descriptive table if intentionally updated.

## 13. Initialize a project

Follow [PROJECT-WORKFLOW.md](PROJECT-WORKFLOW.md) for detailed project workflows. Run from an existing project root; do not create an example application as part of global installation.

- Serena: automatic activation with `--project-from-cwd`; explicit project commands only when needed.
- Semble: no separate initialization; search the project with `semble search "application entry point and tests" "$PWD" --content all --top-k 5 --max-snippet-lines 10 --format text`.
- Code Review Graph: `code-review-graph build --repo "$PWD"`, then `code-review-graph status --repo "$PWD"`. Preserve the canonical MCP whitelist and `serve --auto-watch` configuration.
- MemPalace: check `mempalace status` first. For a new project requiring memory, use `mempalace init . --embedding-model embeddinggemma --lang it,en --no-llm --yes --auto-mine`. Do not initialize over an existing palace. Restore existing palace and embedding configuration together. Project wings/rooms are organizational boundaries, not physical isolation.
- Beads: for substantial persistent work only, use `bd init --init-if-missing --non-interactive --stealth --skip-agents --skip-hooks`, then `bd where`, `bd dolt status`, `bd status`, `bd prime`. Do not automatically enable remote synchronization or Git hooks.
- Agent OS: create `agent-os/standards` only when needed; initialize `index.yml` to `{}` only if absent. Use the adapters to discover, approve and inject standards. Superpowers handles technical planning and TDD; Beads tracks durable tasks; MemPalace retains historical knowledge and decisions.
- Context Mode, Context7 and RTK: no mandatory per-project initialization.

## 14. Acceptance and maintenance

Follow [TESTS.md](TESTS.md) and [VALIDATION.md](VALIDATION.md). Verify real tool calls, not merely an assistant claiming success. Use disposable test projects before production work.

Required acceptance: native hooks and RTK rewriting; Serena REPL and project activation; Semble search and related results; graph indexing and auto-watch without manual rebuild; Context7 versioned Spring Boot documentation using the actual tool schema; Context Mode execution, search and persistence; Superpowers/Agent OS/Beads responsibility boundaries; native agent delegation and permissions; MemPalace MP-01 through MP-07 (acquisition, recall in new sessions, ADR update, subagent recall, autonomous recall, anti-hallucination and restart persistence). Do not manually mine or seed answers during automatic memory tests.

Monitoring is optional and outside core installation; see [CODEX-WATCH.md](CODEX-WATCH.md) and the existing monitoring tools. No Bun installation is required.

When upgrading, review release changes, regenerate upstream snapshots in an isolated home, compare managed blocks and skills, update the manifest deliberately, reassess the MemPalace patch, deploy twice and repeat acceptance tests. Keep secrets and local databases out of Git. Do not claim cross-platform validation until each target has been exercised.
