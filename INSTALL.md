# Codex Harness Installation Guide

## Introduction

This guide describes the installation of the Codex harness and its supporting tools.

### Supported platforms

- macOS on Intel (x86_64) and Apple Silicon (arm64).
- Ubuntu Linux 26.04.

### Installation modes

Choose one mode before proceeding:

- **Latest:** install the latest stable version available through the preferred supported installation method.
- **Pinned:** install the exact versions, extras, patches and Git revisions specified in `harness-tools-version.txt`.

Codex CLI is always installed at the latest stable upstream version, regardless of mode. System runtimes and their package managers use platform packages. Tool-specific Python runtimes always use the latest stable patch release in the required minor series (3.12 or 3.13), regardless of mode.

In pinned mode, for components subject to pinning, use a platform package manager only if it can provide the required version. Otherwise, use an official installation method that supports the exact version. Stop if the required version cannot be installed; never silently substitute another version.

### Installation policy

Always prefer platform package managers for language runtimes and their associated package managers and version managers (for example, Python, pip, Node.js and nvm), whenever the required component is available in their catalogs:

- Ubuntu: APT.
- macOS: Homebrew or MacPorts, according to availability. Use the existing package manager when it provides the required component. Do not install duplicate packages through both managers.

Apply the same preference to Codex CLI. If a component is unavailable through the platform package managers, follow its official installation procedure.

For other harness tools, use npm, uv, Bun, pipx or official installation scripts. Prefer the official script when explicitly recommended by the tool's official installation documentation. If a tool is unavailable through npm, pipx, Bun or uv, use its official installation script. If no such script exists, stop and consult the official documentation.

When mise is available, prefer Python runtimes managed by mise for uv-based tools. Select the required interpreter explicitly using `--python "$(mise where python@VERSION)/bin/python"` after installing the required version with mise. Otherwise, use `uv python install VERSION` and select that version with `--python VERSION`. Replace `VERSION` with `3.12` for MemPalace or `3.13` for the other Python-based harness tools, regardless of installation mode.

### Automation and container requirements

The manual procedures below are the reference for the planned automated installer. They are not a claim that the installer already exists. The installer must support Latest and Pinned modes on native hosts and unattended Ubuntu 26.04 Docker builds, using the same implementation. Read pinned versions from `harness-tools-version.txt`; version literals in manual examples are reference snapshots and must be reconciled with the manifest.

Automate all MCP table replacements, YAML changes, hook reconciliation and environment persistence using structured, atomic edits. Preserve unrelated configuration and generated instruction boundaries. Validate each tool before proceeding. Defer Codex and Context7 authentication until runtime. Use supported hook trust mechanisms; report any unavoidable manual approval or unsupported plugin override as a blocker. Do not bypass security protections.

Container builds must use the local build-context checkout, avoid host credentials and persistent data, skip backup on fresh installations, support a non-root runtime user, and make environment variables available without interactive shell startup. Never bake secrets into image layers. Verify platform and architecture availability before claiming support.

## Prerequisites

The following tools must be available before proceeding:

- Git
- curl
- rsync
- APT on Ubuntu, or Homebrew or MacPorts on macOS
- A local clone of this repo

Install missing prerequisites using the applicable platform package manager:

**Ubuntu**

```sh
sudo apt update && sudo apt install -y git curl rsync
```

**macOS (Homebrew)**

```sh
brew install git curl rsync
```

**macOS (MacPorts)**

```sh
sudo port install git curl rsync
```

## Runtime and package manager installation

Install the following components before backing up and deploying Codex home. Python 3 is required for SQLite restoration. Do not upgrade Codex itself until its existing home has been backed up. npm provides npx, Bun provides bunx, and uv provides uvx. Use the block for your platform only.

### Ubuntu 26.04

```sh
sudo apt install -y python3 python3-pip pipx nodejs npm unzip
# Prefer APT when a package is available; otherwise use the official installer.
if apt-cache show bun >/dev/null 2>&1; then
  sudo apt install -y bun
else
  curl -fsSL https://bun.sh/install | bash
fi
if apt-cache show uv >/dev/null 2>&1; then
  sudo apt install -y uv
else
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
```

The Ubuntu catalog entries for Bun and uv could not be confirmed remotely; the package availability checks above select the appropriate method locally.

### macOS (Homebrew)

```sh
brew install python pipx node bun uv
```

### macOS (MacPorts)

```sh
sudo port install python314 py314-pip pipx nodejs22 npm10 bun uv
sudo port select --set python3 python314
sudo port select --set pip3 pip314
```

Python 3.14 in the MacPorts example is the bootstrap interpreter only; uv or mise supplies the separate 3.12 and 3.13 tool interpreters.

Bun requires a supported macOS version and CPU. Homebrew may build packages from source on Intel when bottles are unavailable.

### PATH and environment

Keep platform package manager paths configured as documented by the package manager: `/usr/bin` on Ubuntu, `/usr/local/bin` on Intel Homebrew, `/opt/homebrew/bin` on Apple Silicon Homebrew, and `/opt/local/bin` on MacPorts.

Add the following to the shell startup configuration only if not already configured (for Zsh, use `.zshenv` or the existing environment configuration; for Bash, use `.bashrc` or the existing login environment configuration):

```sh
export PATH="$HOME/.local/bin:$PATH"
```

If Bun was installed using its standalone installer, also include its binary directory (unless the installer already configured it):

```sh
export BUN_INSTALL="$HOME/.bun"
export PATH="$BUN_INSTALL/bin:$PATH"
```

### Node.js compatibility and npm installation prefix

Before installing any global npm packages, ensure Node.js satisfies Context Mode's minimum requirement of 24.15.0. Check the actual version and package catalog first. Prefer a compatible platform package; if unavailable, use existing mise or nvm. Use the following fallback only when the installed Node.js is insufficient.

```bash
if command -v mise >/dev/null 2>&1; then
    mise install node@24
    export PATH="$(mise where node@24)/bin:$PATH"
else
    # Remove a conflicting custom npm prefix only after confirming it is managed by this harness.
    # Preserve unrelated user configuration; resolve other prefix conflicts before using nvm.
    export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
    if [ ! -s "$NVM_DIR/nvm.sh" ]; then
        curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
    fi
    . "$NVM_DIR/nvm.sh"
    nvm install 24
    nvm alias default 24
    nvm use 24
fi
node --version
```

Prefer an available platform package for nvm before using its upstream installer. Verify the installer reference against official documentation. Confirm Node.js is at least 24.15.0 before proceeding. Persist the selected Node.js environment for future shells and non-interactive processes.

Do not set a custom npm prefix with nvm. For system Node.js only, if the default global prefix is not writable, configure a user-level prefix such as `$HOME/.local` and ensure its bin directory is on PATH. Do not use sudo for user-level npm installations. Do not change Node.js providers after installing global npm packages.

## Codex verification, backup and deployment

### 1. Check the installed Codex version

Run the following block from the root of this repo. Read the baseline from the file rather than hard-coding it. The baseline is informational. A newer version is acceptable in either mode. Upgrade older installations after backup.

```sh
(
  set -eu
  baseline=$(awk -F '|' '$2 ~ /^[[:space:]]*Codex CLI[[:space:]]*$/ {gsub(/[[:space:]]/, "", $3); print $3}' harness-tools-version.txt)
  if ! printf '%s\n' "$baseline" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$'; then
    echo 'Invalid or missing Codex baseline. Stop.' >&2
    exit 1
  fi
  printf 'Required baseline: %s\n' "$baseline"
  if ! command -v codex >/dev/null 2>&1; then
    echo 'Codex is not installed. Installation is deferred to a later step.'
    exit 0
  fi
  installed=$(codex --version | awk '{print $NF}')
  printf 'Installed version: %s\n' "$installed"
  if ! printf '%s\n' "$installed" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$'; then
    echo 'Unrecognized version format. Stop for manual verification.' >&2
    exit 1
  fi
  relation=$(awk -v a="$installed" -v b="$baseline" 'BEGIN {split(a,x,"."); split(b,y,"."); for(i=1;i<=3;i++){if(x[i]+0<y[i]+0){print "older";exit} if(x[i]+0>y[i]+0){print "newer";exit}} print "equal"}')
  case "$relation" in
    older) echo 'Installed version is below the baseline. Update Codex after backup.' ;;
    newer) echo 'Installed version exceeds the baseline; continue.' ;;
    equal) echo 'Codex version matches the baseline.' ;;
  esac
)
```

This check does not change the installed version. After every Codex upgrade, validate the configuration schema, plugin references, effective MCP servers and hooks before accepting the installation. A newer version is not proof of compatibility. Back up existing data before any Codex upgrade.

### 2. Back up and deploy the Codex home

Run only after confirming that all relevant Codex and ChatGPT processes have stopped. Run from a separate checkout outside the target Codex home. Verify that the repository does not track credentials or persistent data before deployment. For container builds, deploy the local build-context checkout instead of cloning remote HEAD.

The harness repository is the authoritative source of configuration, global agent policy, custom agent definitions and custom skills.

For existing installations, create a complete verified backup before deploying the new configuration.

Restore only persistent Codex data from the backup.

For fresh installations, skip the backup and restore operations automatically.

#### Backup, deployment and persistent data restore

```sh
(
  set -eu
  umask 077

  repository="https://github.com/michelemadonna/my-codex-config.git"
  source_dir="${CODEX_HOME:-$HOME/.codex}"
  backup_root="$HOME/.local/share/codex-backups"
  backup_dir=""

  printf 'Codex home: %s\n' "$source_dir"

  if [ -L "$source_dir" ]; then
    echo 'Symbolic-link Codex home. Resolve manually.' >&2
    exit 1
  fi

  mkdir -p "$(dirname "$source_dir")"

  parent=$(cd "$(dirname "$source_dir")" && pwd -P)
  source_dir="$parent/$(basename "$source_dir")"
  old_dir="${source_dir}_back"
  case "$source_dir" in /|"$HOME"|"$parent") echo 'Unsafe target' >&2; exit 1;; esac
  case "$(pwd -P)/" in "$source_dir/"*) echo 'Run outside Codex home' >&2; exit 1;; esac
  if [ -d "$source_dir" ] && [ ! -O "$source_dir" ]; then
    echo 'Run as the owner of Codex home' >&2; exit 1
  fi

  if [ -e "$old_dir" ] || [ -L "$old_dir" ]; then
    echo 'Temporary rollback directory already exists.' >&2
    exit 1
  fi

  # Back up the existing Codex home.

  if [ -d "$source_dir" ]; then
    mkdir -p "$backup_root"
    backup_root=$(cd "$backup_root" && pwd -P)

    case "$backup_root/" in
      "$source_dir/"*)
        echo 'Backup destination is inside the source.' >&2
        exit 1
        ;;
    esac

    backup_dir=$(mktemp -d \
      "$backup_root/codex-$(date +%Y%m%d-%H%M%S)-XXXXXX")

    rsync -aH "$source_dir/" "$backup_dir/"

    differences=$(rsync -aHnci --delete \
      "$source_dir/" "$backup_dir/")

    if [ -n "$differences" ]; then
      printf 'Backup verification found differences:\n%s\n' \
        "$differences" >&2
      exit 1
    fi

    printf 'Verified backup: %s\n' "$backup_dir"
    du -sh "$backup_dir"

  elif [ -e "$source_dir" ]; then
    echo 'Invalid Codex home.' >&2
    exit 1
  else
    echo 'Fresh installation. Backup not required.'
  fi

  # Clone the harness configuration into staging.
  # The repository must not track any persistent data restored below.

  stage_dir=$(mktemp -d "${source_dir}.deploy-XXXXXX")

  if [ -n "${HARNESS_SOURCE:-}" ]; then
    # Use a clean, committed local checkout, including its Git revision.
    git -C "$HARNESS_SOURCE" diff --quiet
    git -C "$HARNESS_SOURCE" diff --cached --quiet
    git clone --no-local "$HARNESS_SOURCE" "$stage_dir"
    git -C "$stage_dir" checkout --detach "$(git -C "$HARNESS_SOURCE" rev-parse HEAD)"
  else
    git clone "$repository" "$stage_dir"
  fi

  # Refuse a repository containing persistent data paths.
  for item in sessions archived_sessions attachments generated_images \
      memories memories_v2 history.jsonl session_index.jsonl auth.json \
      state_5.sqlite thread_history_1.sqlite turn_metadata_1.sqlite \
      memories_1.sqlite memories_v2_1.sqlite goals_1.sqlite; do
    if [ -e "$stage_dir/$item" ] || [ -L "$stage_dir/$item" ]; then
      printf 'Unexpected persistent data in repository: %s\n' "$item" >&2
      exit 1
    fi
  done

  # Restore persistent Codex data.

  if [ -n "$backup_dir" ]; then

    for dir in \
      sessions \
      archived_sessions \
      attachments \
      generated_images \
      memories \
      memories_v2
    do
      if [ -L "$backup_dir/$dir" ]; then echo "Unsafe restore symlink: $dir" >&2; exit 1; fi
      if [ -d "$backup_dir/$dir" ]; then
        mkdir -p "$stage_dir/$dir"
        rsync -aH "$backup_dir/$dir/" "$stage_dir/$dir/"
      fi
    done

    for file in \
      history.jsonl \
      session_index.jsonl \
      auth.json
    do
      if [ -L "$backup_dir/$file" ]; then echo "Unsafe restore symlink: $file" >&2; exit 1; fi
      if [ -f "$backup_dir/$file" ]; then
        rsync -aH --no-owner --no-group "$backup_dir/$file" "$stage_dir/$file"
        chmod 600 "$stage_dir/$file"
      fi
    done

    # Restore SQLite databases, including committed WAL data.

    python3 - "$backup_dir" "$stage_dir" <<'PY'
import pathlib
import sqlite3
import sys
from contextlib import closing

source, target = map(pathlib.Path, sys.argv[1:])

databases = (
    "state_5.sqlite",
    "thread_history_1.sqlite",
    "turn_metadata_1.sqlite",
    "memories_1.sqlite",
    "memories_v2_1.sqlite",
    "goals_1.sqlite",
)

for name in databases:
    src = source / name
    dst = target / name

    if any(p.is_symlink() for p in (src, source / (name + "-wal"), source / (name + "-shm"))):
        raise RuntimeError(f"Unsafe database symlink: {name}")
    if not src.is_file():
        continue

    if dst.exists():
        raise RuntimeError(f"Unexpected existing database: {name}")

    with closing(sqlite3.connect(
        src.resolve().as_uri() + "?mode=ro",
        uri=True,
    )) as db:
        with closing(sqlite3.connect(dst)) as restored:
            db.backup(restored)

            result = restored.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            if result != [("ok",)]:
                raise RuntimeError(f"Invalid database: {name}")

    dst.chmod(0o600)
    print(f"Restored and verified: {name}")
PY

  fi

  # Replace the existing Codex home.

  if [ -d "$source_dir" ]; then
    mv "$source_dir" "$old_dir"
  fi

  if ! mv "$stage_dir" "$source_dir"; then
    if [ -d "$old_dir" ]; then
      mv "$old_dir" "$source_dir"
    fi
    echo 'Deployment failed.' >&2
    exit 1
  fi

  # Retain the rollback directory until final integration verification.
  if [ -d "$old_dir" ]; then
    printf 'Temporary rollback retained: %s\n' "$old_dir"
  fi

  printf '\nDeployed Codex home: %s\n' "$source_dir"

  if [ -n "$backup_dir" ]; then
    printf 'Retained complete backup: %s\n' "$backup_dir"
  fi
)
```

#### Backup and restore policy

The complete backup includes hidden files, configuration, session data and symbolic links.

External symbolic-link targets are not copied. Back them up separately when required.

The backup may contain authentication credentials and other sensitive data. Keep it private and do not commit it to version control.

The deployed Codex home preserves the cloned Git repository, including its configuration, custom agent definitions and custom skills.

Do not restore the following components from the previous installation:

- Configuration files.
- Global agent instructions.
- Custom agent definitions.
- Custom skills.
- Hooks.
- Plugins.
- Caches and logs.

These components are provided by the harness repository or regenerated by the individual tool installers.

SQLite databases are restored using the SQLite backup API and validated before deployment.

Credentials stored in the operating system credential store are not included in the filesystem backup. Sign in again if necessary.

Keep credentials, session data, databases, memories, logs, caches and other runtime-generated data excluded from Git tracking.

Verify authentication and session access after installation. Remove the temporary rollback directory only after successful final verification and explicit path/ownership validation. Retain the complete verified backup. The automated installer must handle interrupted swaps and preserve rollback data on failure. Use HARNESS_SOURCE for a clean committed local checkout; container builds without Git metadata must stage an explicitly allowlisted source tree from the build context instead. Never copy arbitrary untracked files. Run deployment as the target user, not root on behalf of another user.

## Codex installation

Always install the latest stable upstream release, regardless of harness installation mode. Complete the backup before upgrading or replacing an existing installation. Use only one method.

### Ubuntu

Codex was not available in the configured APT repositories. Use the official npm package:

```sh
npm install -g @openai/codex@latest
```

### macOS (Homebrew)

```sh
brew install --cask codex
```

For an existing Homebrew installation, use `brew upgrade --cask codex`.

### macOS (MacPorts)

```sh
sudo port install codex
```

For an existing MacPorts installation, use `sudo port upgrade codex` after refreshing the catalog.

If a platform package lags behind the latest stable upstream release, use the official npm method instead. Do not install a second copy over an existing installation; migrate the old installation separately after backup.

### Verification

```sh
codex --version
```

Compare with the latest stable release at https://github.com/openai/codex/releases.

### References

- https://packages.ubuntu.com/resolute/nodejs
- https://packages.ubuntu.com/resolute/npm
- https://packages.ubuntu.com/resolute/pipx
- https://formulae.brew.sh/formula/bun
- https://formulae.brew.sh/formula/uv
- https://ports.macports.org/port/bun/
- https://ports.macports.org/port/uv/
- https://ports.macports.org/port/codex/
- https://bun.sh/docs/installation
- https://docs.astral.sh/uv/getting-started/installation/
- https://github.com/openai/codex

## Python runtime management

Install the latest stable patch releases of Python 3.12 for MemPalace and Python 3.13 for the other Python-based harness tools, regardless of installation mode. Keep the platform Python installation unchanged. Use mise if already available; otherwise let uv manage the required interpreters.

```sh
if command -v mise >/dev/null 2>&1; then
    mise install python@3.12 python@3.13
    python_root="${MISE_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/mise}/installs/python"
else
    uv python install 3.12 3.13
    python_root="$(uv python dir)"
fi

python_paths="$(find "$python_root" -type d -name bin -prune 2>/dev/null | paste -sd ':' -)"

printf 'In your shell init insert:\n'
printf 'export UV_PYTHON_SEARCH_PATH="%s"\n' "$python_paths"

unset python_root python_paths
```

### Interpreter selection and PATH

No additional PATH changes or global mise Python selection are required. When installing tools with uv, explicitly select the appropriate interpreter:

- With mise: `--python "$(mise where python@VERSION)/bin/python"`.
- Without mise: `--python VERSION`.

Replace `VERSION` with `3.12` or `3.13` in both installation modes. Python patch releases are not pinned.

## Harness tools installation

Use the selected installation mode for each tool. Allow official installers and initialization commands to create their default configuration, hooks and integration files. Reconcile and verify each tool against the harness reference configuration immediately after its installation, before proceeding to the next tool.

### RTK (Rust Token Killer)

Use the official installer on Ubuntu, macOS Intel and Apple Silicon. It selects the platform-specific binary and verifies its SHA-256 checksum. No Rust toolchain is required.

#### Environment configuration

Before initialization, add the following variable to your persistent shell environment configuration and reload it (or export it in the current shell):

```sh
export RTK_HOME="${XDG_CONFIG_HOME:-$HOME/.config}/rtk"
```

`RTK_HOME` identifies the configuration directory; do not add it to PATH. If using a custom RTK configuration directory, set this variable to the actual directory.

#### Latest

```sh
(
    set -e
    curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/master/install.sh | sh
)
```

#### Pinned

Run from the repository root. Read the RTK version from `harness-tools-version.txt` (current baseline: 1.3.0).

```sh
(
    set -e
    version=$(awk -F '|' '$2 ~ /^[[:space:]]*RTK[[:space:]]*$/ {gsub(/[[:space:]]/, "", $3); print $3}' harness-tools-version.txt)
    if ! printf '%s\n' "$version" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$'; then
        echo 'Invalid or missing RTK baseline.' >&2
        exit 1
    fi
    curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/master/install.sh | RTK_VERSION="v$version" sh
)
```

#### Initialization and history retention (both modes)

After installing RTK using either mode, run:

```sh
(
    set -e
    : "${RTK_HOME:?Set RTK_HOME before initialization}"
    rtk init --global --codex
    python3 - "$RTK_HOME/config.toml" <<'PYRTK'
import os, pathlib, re, sys, tempfile, tomllib
p = pathlib.Path(sys.argv[1])
if p.is_symlink():
    raise SystemExit("Refusing symlink configuration")
text = p.read_text()
pattern = r"(?m)^(\s*history_days\s*=\s*)[0-9]+(\s*(?:#[^\n]*)?)$"
updated, count = re.subn(pattern, r"\g<1>3650\g<2>", text)
if count != 1:
    raise SystemExit("Expected exactly one history_days setting")
tomllib.loads(updated)
with tempfile.NamedTemporaryFile(mode="w", dir=p.parent, delete=False) as f:
    f.write(updated)
    tmp = pathlib.Path(f.name)
try:
    tmp.chmod(p.stat().st_mode & 0o777)
    os.replace(tmp, p)
finally:
    tmp.unlink(missing_ok=True)
PYRTK
    rtk --version
    rtk gain
)
```

This requires Python 3.11 or newer and sets the unique existing retention key to 3650 days, failing on missing or ambiguous settings. The automated installer should use its structured TOML helper and verify the effective key against the selected RTK schema. No RTK database restoration is required.

#### PATH and generated configuration

The default installation directory is `~/.local/bin`, already covered by the PATH configuration above. No additional PATH changes are required. The installer supports `RTK_INSTALL_DIR` if a different destination is needed.

Global initialization creates or updates `RTK.md`, `AGENTS.md` and `hooks.json` in the Codex home. Allow RTK to manage these files during installation. The expected hook in the final harness reference is:

```json
{
  "matcher": "Bash",
  "hooks": [
    {
      "command": "rtk hook codex",
      "type": "command"
    }
  ]
}
```

This entry belongs to the `PreToolUse` event. Preserve other tools' hooks when reconciling the final configuration. Restart Codex after initialization and review any hook trust prompts.

#### References

- https://github.com/rtk-ai/rtk
- https://github.com/rtk-ai/rtk/blob/master/install.sh
- https://github.com/rtk-ai/rtk/releases/tag/v1.3.0
- https://github.com/rtk-ai/rtk/blob/develop/docs/guide/getting-started/supported-agents.md

### Context7

Context7 provides up-to-date library documentation and code examples through a remote MCP server authenticated via OAuth.

Use the official setup CLI to configure the MCP server and generate the corresponding instructions in `AGENTS.md`.

#### Latest

```sh
npx -y ctx7@latest setup --codex --mcp --oauth
```

#### Pinned

```sh
npx -y ctx7@0.13.5 setup --codex --mcp --oauth
```

The pinned version applies only to the setup CLI. The remote MCP server is managed and updated by Context7.

#### Authentication and verification

```sh
codex mcp list
# Run after installation, not during unattended builds:
codex mcp login context7
```

Defer OAuth authentication until installation is complete. Verify whether the setup CLI can configure OAuth without starting a login flow; use a documented non-interactive configuration alternative if necessary.

#### Generated configuration

Allow the official installer to configure the MCP server and generate its integration instructions.

The reference `AGENTS.md` reserves a managed section using the following delimiters:

```markdown
<!-- context7 -->

<!-- context7 -->
```

Preserve both delimiters when applying the harness configuration. Context7-generated instructions belong between these markers.

Keep the `Context7 Integration Overrides` section outside the managed section to prevent installer updates from overwriting custom instructions.

The overrides require the use of separate `version` and `language` parameters when supported by the active MCP tool schema.

Do not install the native Context7 plugin alongside the directly configured MCP server.

#### PATH and environment

No additional PATH entries or environment variables are required.

#### References

- https://github.com/upstash/context7
- https://context7.com/docs

### Serena

Serena provides semantic code navigation, symbol-based retrieval and editing through a local MCP server.

Install Serena using uv and Python 3.13, managed by mise when available or by uv otherwise.

#### Environment configuration

Before installing or initializing Serena, add the following variable to the persistent shell environment configuration:

```sh
export SERENA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/serena"
```

Reload the shell configuration before proceeding.

#### Latest

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install --upgrade \
        --python "$(mise where python@3.13)/bin/python" \
        serena-agent
else
    uv tool install --upgrade \
        --python 3.13 \
        serena-agent
fi
```

#### Pinned

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install \
        --python "$(mise where python@3.13)/bin/python" \
        "serena-agent==2.1.0"
else
    uv tool install \
        --python 3.13 \
        "serena-agent==2.1.0"
fi
```

#### Initialization and configuration

Initialize Serena and update its generated YAML configuration:

```sh
serena init
```

Set the following properties in the generated YAML configuration, preserving all other settings. Automated installations must use structured YAML editing rather than opening an interactive editor. Resolve the actual configuration path for the installed version:

```yaml
language_backend: LSP
agent_interface: REPL
gui_log_window: false
web_dashboard: true
web_dashboard_open_on_launch: false
web_dashboard_interface: browser
web_dashboard_listen_address: 127.0.0.1
```

The web dashboard remains enabled but is accessible only through the local loopback interface and does not automatically open a browser window.

#### Codex integration

Run the official setup procedure:

```sh
serena setup codex
```

Allow Serena to generate its integration configuration.

The harness reference MCP configuration uses the following settings:

```toml
[mcp_servers.serena]
command = "serena"
args = ["start-mcp-server", "--context=codex", "--project-from-cwd"]
env_vars = ["SERENA_HOME", "UV_PYTHON_SEARCH_PATH"]
```

Preserve MCP servers registered by other harness tools.

#### Hooks

Serena hooks must be registered manually because `serena setup codex` only configures the MCP integration.

The harness uses the following hooks:

| Event | Hook | Matcher | Timeout |
| --- | --- | --- | --- |
| SessionStart | `activate` | `startup\\|resume` | 5s  |
| SessionEnd | `cleanup` |     | 3s  |
| PreToolUse | `plan-guard` | `^mcp__serena__` | 5s  |
| UserPromptSubmit | `plan-context` |     | 5s  |

These hooks provide project activation, session cleanup, and read-only enforcement during Codex plan mode.

The `remind` and `reset` hooks are intentionally excluded. Tool selection is governed by the harness instructions in `AGENTS.md`.

Ensure that `serena-hooks` is available on `PATH` and that `SERENA_HOME` is defined in the shell environment. Run the following command to register the hooks:

```bash
python3 - <<'PY'
import json
import os
from pathlib import Path

path = Path(
    os.environ.get("CODEX_HOME") or Path.home() / ".codex"
) / "hooks.json"

if path.is_symlink():
    raise SystemExit("Refusing symlink hooks.json")
config = json.loads(path.read_text()) if path.exists() else {}
if not isinstance(config, dict) or not isinstance(config.get("hooks", {}), dict):
    raise SystemExit("Invalid hooks configuration")
hooks = config.setdefault("hooks", {})

entries = [
    (
        "SessionStart",
        "startup|resume",
        "activate",
        "Activating Serena project",
        5,
    ),
    (
        "SessionEnd",
        None,
        "cleanup",
        "Cleaning up Serena hook state",
        3,
    ),
    (
        "PreToolUse",
        "^mcp__serena__",
        "plan-guard",
        "Checking Serena plan-mode permissions",
        5,
    ),
    (
        "UserPromptSubmit",
        None,
        "plan-context",
        "Applying Serena plan context",
        5,
    ),
]

for event, matcher, action, message, timeout in entries:
    entry = {
        "hooks": [{
            "type": "command",
            "command": f"serena-hooks {action} --client=codex",
            "statusMessage": message,
            "timeout": timeout,
        }]
    }

    if matcher is not None:
        entry["matcher"] = matcher

    event_hooks = hooks.setdefault(event, [])

    import shlex
    def same_action(hook):
        try:
            args = shlex.split(hook.get("command", ""))
        except ValueError:
            return False
        return any(Path(arg).name == "serena-hooks" and args[i+1:i+2] == [action]
                   for i, arg in enumerate(args))
    for existing in event_hooks:
        existing["hooks"] = [h for h in existing["hooks"] if not same_action(h)]
    event_hooks[:] = [e for e in event_hooks if e["hooks"]]
    event_hooks.append(entry)

path.parent.mkdir(parents=True, exist_ok=True)
import tempfile
with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
    f.write(json.dumps(config, indent=2) + "\n")
    tmp = Path(f.name)
try:
    if path.exists():
        tmp.chmod(path.stat().st_mode & 0o777)
    os.replace(tmp, path)
finally:
    tmp.unlink(missing_ok=True)

print(f"Serena hooks registered in {path}")
PY
```

The script respects `CODEX_HOME`, preserves hooks
registered by other harness tools, and does not duplicate
recognized Serena actions within their expected events, even when metadata changes. Invalid or empty existing JSON is a hard failure; do not overwrite it. The automated installer must also validate the full hook schema and remove excluded Serena actions without touching unrelated hooks.

Restart Codex and use `/hooks` to review the registered
hooks and their trust status.

Reference:
https://github.com/oraios/serena/blob/main/docs/02-usage/030_clients.md

#### References

- https://github.com/oraios/serena
- https://pypi.org/project/serena-agent/
- https://oraios.github.io/serena/

### Semble

Semble provides semantic code search and related code discovery through a local CLI and MCP server.

Install Semble using uv and Python 3.13, including the MCP optional dependencies.

#### Environment configuration

Before installing Semble, add the following variable to the persistent shell environment configuration:

```sh
export SEMBLE_CACHE_LOCATION="${XDG_CACHE_HOME:-$HOME/.cache}/semble"
```

Reload the shell configuration before proceeding.

#### Latest

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install --upgrade \
        --python "$(mise where python@3.13)/bin/python" \
        "semble[mcp]"
else
    uv tool install --upgrade \
        --python 3.13 \
        "semble[mcp]"
fi
```

#### Pinned

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install \
        --python "$(mise where python@3.13)/bin/python" \
        "semble[mcp]==0.9.1"
else
    uv tool install \
        --python 3.13 \
        "semble[mcp]==0.9.1"
fi
```

#### Codex integration

Run the official integration installer:

```sh
semble install --agent codex --type mcp instructions --yes
```

Allow Semble to generate its MCP configuration and usage instructions.

Update the generated MCP configuration in `config.toml` to use the locally installed executable instead of uvx:

```toml
[mcp_servers.semble]
command = "semble"
env_vars = ["SEMBLE_CACHE_LOCATION"]

[mcp_servers.semble.tools.search]
approval_mode = "approve"

[mcp_servers.semble.tools.find_related]
approval_mode = "approve"
```

This ensures that Codex uses the same installed Semble version as the standalone CLI.

Preserve MCP servers and instructions registered by other harness tools.

#### Generated instructions

The official installer generates a managed instruction block in `AGENTS.md`.

The harness template reserves this block using the following delimiters:

```markdown
<!-- SEMBLE_START -->

<!-- SEMBLE_END -->
```

Preserve both delimiters and the generated content between them.

Do not edit, reformat or customize the generated block.

The harness policies defined in `Generated Integration Boundaries`, `Code Intelligence` and `Context and Token Efficiency` take precedence over conflicting generated instructions.

Preserve instruction blocks registered by other tools.

#### Indexing

No manual repository initialization is required.
Semble indexes repositories on demand and maintains
its own cache.

#### Hooks

No dedicated Codex hooks are required.

#### PATH and environment

No additional PATH entries are required when the uv
tool binary directory is already available on PATH.

#### Verification

```sh
uv tool list
codex mcp list
```

#### References

- https://github.com/MinishLab/semble
- https://github.com/MinishLab/semble/blob/main/docs/installation.md
- https://pypi.org/project/semble/

### Code Review Graph

Code Review Graph provides structural code analysis,
dependency graphs, change impact analysis, architecture
discovery and regression risk assessment.

Install Code Review Graph using uv and Python 3.13,
including the optional community detection dependencies.

#### Environment configuration

Before installation, add the following variable to
the persistent shell environment configuration:

```sh
export CRG_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/code-review-graph"
```

Reload the shell configuration before proceeding.

Do not globally configure `CRG_DATA_DIR`, as repository
graph databases must remain project-specific.

#### Latest

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install --upgrade \
        --python "$(mise where python@3.13)/bin/python" \
        "code-review-graph[communities]"
else
    uv tool install --upgrade \
        --python 3.13 \
        "code-review-graph[communities]"
fi
```

#### Pinned

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install \
        --python "$(mise where python@3.13)/bin/python" \
        "code-review-graph[communities]==2.4.0"
else
    uv tool install \
        --python 3.13 \
        "code-review-graph[communities]==2.4.0"
fi
```

#### Codex integration

Run the official integration installer from outside development repositories:

```sh
cd "$HOME"
code-review-graph install --platform codex
```

Allow the installer to generate the MCP configuration, hooks, skills and integration instructions.

Preserve the generated Code Review Graph skill.

#### MCP configuration

Replace the generated Code Review Graph MCP configuration in `${CODEX_HOME:-$HOME/.codex}/config.toml` with:

```toml
[mcp_servers.code-review-graph]
command = "code-review-graph"
args = ["serve", "--auto-watch"]
env_vars = ["CRG_HOME"]

[mcp_servers.code-review-graph.env]
CRG_TOOLS = "build_or_update_graph_tool,get_minimal_context_tool,get_impact_radius_tool,query_graph_tool,get_review_context_tool,list_graph_stats_tool,find_large_functions_tool,list_flows_tool,get_flow_tool,get_affected_flows_tool,list_communities_tool,get_community_tool,get_architecture_overview_tool,detect_changes_tool,refactor_tool,get_hub_nodes_tool,get_bridge_nodes_tool,traverse_graph_tool"
```

The harness exposes only the selected 18 MCP tools. Semantic code discovery and symbol navigation are primarily handled by Semble and Serena.

Code Review Graph is responsible for structural analysis, architecture, dependency relationships, change impact, execution flows and review context.

The `--auto-watch` option enables automatic graph maintenance while the MCP server is running.

Preserve MCP configurations registered by other tools.

#### Hooks

Keep the generated Code Review Graph `SessionStart` hook. Remove the generated `PostToolUse` graph update hook because automatic graph maintenance is handled by the MCP server's `--auto-watch` option.

```sh
python3 - <<'PY'
import json
import os
from pathlib import Path

path = Path(
    os.environ.get("CODEX_HOME") or Path.home() / ".codex"
) / "hooks.json"

if path.is_symlink() or not path.is_file():
    raise SystemExit("Missing or unsafe hooks.json")
config = json.loads(path.read_text())
if not isinstance(config, dict) or not isinstance(config.get("hooks"), dict):
    raise SystemExit("Invalid hooks configuration")
hooks = config["hooks"]

remaining = []

for entry in hooks.get("PostToolUse", []):
    entry["hooks"] = [
        hook for hook in entry["hooks"]
        if not (
            "code-review-graph" in hook.get("command", "")
            and "hook-update" in hook.get("command", "")
        )
    ]

    if entry["hooks"]:
        remaining.append(entry)

if remaining:
    hooks["PostToolUse"] = remaining
else:
    hooks.pop("PostToolUse", None)

import tempfile
with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
    f.write(json.dumps(config, indent=2) + "\n")
    tmp = Path(f.name)
try:
    if path.exists():
        tmp.chmod(path.stat().st_mode & 0o777)
    os.replace(tmp, path)
finally:
    tmp.unlink(missing_ok=True)
PY
```

The expected Code Review Graph `SessionStart` hook is:

```json
{
  "matcher": "startup|resume",
  "hooks": [
    {
      "type": "command",
      "command": "cat | { if command -v code-review-graph >/dev/null 2>&1; then code-review-graph hook-status; else cat >/dev/null; fi; }",
      "timeout": 10,
      "statusMessage": "Checking code-review-graph status"
    }
  ]
}
```

Preserve hooks registered by other harness tools.

Do not register duplicate graph maintenance hooks.

#### Generated instructions

The official installer generates a managed instruction at the end of `AGENTS.md`.

Do not edit, reformat or customize the generated block.

The `Code Review Graph Integration Overrides` section in the harness template resolves conflicts between generated instructions and harness configuration.

In particular:

- Apply the graph workflow only when Code Review Graph
  is selected according to its assigned responsibilities.
- Use only MCP tools exposed by the active configuration.
- Delegate semantic discovery and symbol navigation to
  Semble and Serena.
- Verify relevant implementation details against source.
- Use automatic graph maintenance instead of
  PostToolUse update hooks.

Preserve instruction blocks registered by other tools.

#### Repository indexing

Do not build a graph during global harness installation.

Initialize graphs only for relevant development repositories when required.

Reuse existing graphs and allow automatic incremental maintenance while the MCP server is running.

Do not perform redundant manual graph updates.

#### PATH and environment

No additional PATH entries are required when the uv tool binary directory is already available on PATH.

#### Verification

```sh
code-review-graph --version
codex mcp list
```

Restart Codex and review the registered hooks using `/hooks`.

#### References

- https://github.com/tirth8205/code-review-graph
- https://github.com/tirth8205/code-review-graph/blob/main/docs/USAGE.md
- https://github.com/tirth8205/code-review-graph/blob/main/docs/COMMANDS.md
- https://pypi.org/project/code-review-graph/

### Superpowers

Superpowers provides the software development methodology used by the harness, including brainstorming, implementation planning, test-driven development, systematic debugging, code review and verification.

Install Superpowers as a native Codex plugin using the official upstream marketplace.

#### Environment configuration

No additional environment variables, runtime dependencies or PATH entries are required.

#### Latest

Register the upstream Superpowers marketplace and install the native Codex plugin:

```sh
codex plugin marketplace add obra/superpowers
codex plugin add superpowers@superpowers-dev
```

#### Pinned

Register the upstream marketplace pinned to the reference release tag:

```sh
codex plugin marketplace add obra/superpowers --ref v7.1.0
codex plugin add superpowers@superpowers-dev
```

Do not install Superpowers from multiple marketplaces at the same time.

Do not remove the Git reference from a pinned marketplace configuration.

#### Codex integration

Preserve the plugin-provided skills, hooks and bootstrap instructions.

Do not install duplicate copies of Superpowers skills in the global skills directory.

Do not manually register hooks already managed by the plugin.

Do not modify upstream skills, prompts, bootstrap instructions or plugin implementation files.

All harness-specific behavior must be defined in the global `AGENTS.md` policy.

#### Harness integration

Superpowers owns the software development methodology. The global `AGENTS.md` policy governs workflow selection, task complexity, agent delegation, model selection and tool responsibilities.

Apply Superpowers workflows proportionally to task complexity.

Avoid unnecessary planning, brainstorming and subagent delegation for trivial changes.

Do not reload Superpowers bootstrap instructions when already injected by the plugin.

#### Agent OS integration

Agent OS owns project standards, product context and functional specifications.

Superpowers owns technical implementation planning and execution methodology.

Reuse approved Agent OS specifications as the design input for Superpowers.

Do not generate duplicate functional specifications.

#### Beads integration

Beads remains the authoritative persistent task state, including task dependencies, priorities and cross-session handoffs.

Allow Superpowers to maintain its internal execution ledger, review packages and recovery artifacts. Do not duplicate complete task descriptions or maintain independent competing execution states.

#### Agent orchestration

Use the native Codex agents and specialized roles defined by the harness configuration.

Respect the configured model, provider and reasoning effort assigned to each agent role.

Use `executing-plans` when native subagent delegation is disabled or inline execution is explicitly requested.

Do not introduce alternative orchestration mechanisms to bypass disabled native subagents.

Preserve the independent reviews required by the selected Superpowers workflow.

Do not perform duplicate reviews when an existing review satisfies the same scope and acceptance criteria.

#### Git operations

Superpowers workflows must respect the global `Git Operations` policy defined in `AGENTS.md`.

Branch creation, worktrees, intermediate commits, final commits, merges and ordinary pushes are permitted by default unless explicitly restricted
by the user.

Preserve unrelated user changes and respect repository conventions.

Destructive or irreversible Git operations require explicit user authorization.

Avoid unnecessary Git operations for trivial tasks.

#### Verification

```sh
codex plugin list
codex plugin marketplace list
```

Verify that Superpowers is installed and enabled.

For Pinned installations, verify that the installed plugin version matches the reference version and that the marketplace retains the configured Git reference.

Restart Codex after installation.

#### References

- https://github.com/obra/superpowers
- https://github.com/obra/superpowers/releases/tag/v7.1.0
- https://developers.openai.com/codex/plugins

### Context Mode

Context Mode provides context window optimization, sandboxed execution, output indexing, selective retrieval and session context recovery.

Install Context Mode as a native Codex plugin using the official upstream marketplace.

#### Runtime requirements

Node.js must already satisfy the minimum version established in the runtime setup section. Do not switch Node.js installations at this stage.

#### Environment configuration

Context Mode stores its local databases and persistent state in `~/.context-mode`.

To keep application data outside the home directory root, create an XDG-compatible data directory and a symbolic link before installation.

```sh
context_mode_dir="${XDG_DATA_HOME:-$HOME/.local/share}/context-mode"

mkdir -p "$context_mode_dir"

if [ ! -e "$HOME/.context-mode" ] && \
   [ ! -L "$HOME/.context-mode" ]; then
    ln -s "$context_mode_dir" "$HOME/.context-mode"
fi

unset context_mode_dir
```

Do not overwrite existing directories or symbolic links.

#### Latest

```sh
codex plugin marketplace add mksglu/context-mode
codex plugin add context-mode@context-mode

npm install -g context-mode@latest
context-mode setup --agents codex
```

#### Pinned

```sh
codex plugin marketplace add mksglu/context-mode --ref v2.2.21
codex plugin add context-mode@context-mode

npm install -g context-mode@2.2.21
context-mode setup --agents codex
```

Keep the plugin and the npm package on matching versions.

Do not remove the Git reference from a pinned
marketplace configuration.

#### Codex integration

The native plugin provides the MCP server, hooks and skills.

The npm package provides the Context Mode CLI, including hook trust management and diagnostics.

Run the official setup command after plugin installation and after plugin updates.

Do not manually register duplicate MCP servers, hooks or skills.

Do not modify plugin-managed implementation files.

#### Harness integration

Context Mode owns large-output processing,
sandboxed execution, indexed context retrieval
and session context recovery.

RTK owns routine shell output compression.

Serena, Semble and Code Review Graph remain
responsible for their assigned code intelligence tasks.

MemPalace remains responsible for durable
cross-session knowledge.

Do not duplicate equivalent indexing, retrieval
or compression operations across tools.

#### Verification

```sh
codex plugin list
codex plugin marketplace list
context-mode doctor
```

Restart Codex and verify that the plugin hooks
are trusted using:

```text
/hooks
```

Run the Context Mode diagnostic skill:

```text
/ctx-doctor
```

For Pinned installations, verify that both the plugin
and the npm package match the reference version.

#### References

- https://github.com/mksglu/context-mode
- https://github.com/mksglu/context-mode/blob/main/docs/install/codex.md
- https://github.com/mksglu/context-mode/releases/tag/v2.2.21
- https://contextmode.ai/docs/engine/install

### Beads

Beads provides persistent task management, dependency tracking, prioritization and cross-session handoffs.

Beads is the authoritative task state for the harness.

Use the native CLI, Codex skill and native hooks. No additional MCP server is required.

#### Environment configuration

No additional environment variables are required. Ensure the selected installation method provides the `bd` executable on PATH.

#### Latest

##### macOS (Homebrew)

```sh
brew install beads
```

##### Linux and macOS (npm)

```sh
npm install -g @beads/bd@latest --allow-scripts=@beads/bd
```

#### Pinned

Install the reference version using npm:

```sh
npm install -g @beads/bd@1.4.0 --allow-scripts=@beads/bd
```

Use only one installation method. Verify whether the installed npm version supports `--allow-scripts`; on versions without this option, use the documented lifecycle-script mechanism. Do not grant global authorization to unrelated packages.

#### Codex integration

Install the official global Codex integration:

```sh
bd setup codex --global
bd setup codex --global --check
```

Allow Beads to generate its native Codex skill,
global AGENTS.md instructions and hooks.

Do not manually install duplicate skills or hooks.

Do not configure an additional Beads MCP server.

#### Generated instructions

Preserve the Beads instruction delimiters provided
by the harness AGENTS.md template.

Allow the official installer to populate the managed
instruction block.

Do not modify the generated instructions.

The harness policies governing task management,
workflow selection, memory and agent orchestration
take precedence over conflicting generated instructions.

Preserve instruction blocks registered by other tools.

#### Hooks

Preserve the native Codex hooks generated by Beads.

The expected hook events are:

| Event | Command |
| --- | --- |
| SessionStart | bd codex-hook SessionStart |
| UserPromptSubmit | bd codex-hook UserPromptSubmit |
| PreCompact | bd codex-hook PreCompact |
| PostCompact | bd codex-hook PostCompact |

Preserve hooks registered by other harness tools.

Do not register duplicate Beads hooks.

#### Harness integration

Beads owns persistent task state, dependencies,
priorities and cross-session handoffs.

Superpowers owns software development methodology,
technical execution plans and internal review artifacts.

Agent OS owns project standards, product context
and functional specifications.

MemPalace owns durable knowledge and historical memory.

Allow Superpowers to maintain its internal execution
ledger without introducing competing persistent
task trackers.

#### Repository initialization

Do not initialize a Beads database during global
harness installation.

Initialize Beads only within development repositories
when required.

For local-only task tracking, use stealth mode:

```sh
bd init --stealth
```

For repositories that intentionally share Beads data,
use the standard initialization:

```sh
bd init
```

Beads uses embedded Dolt storage by default.

Do not initialize the same repository multiple times.

#### Verification

```sh
bd version
bd setup codex --global --check
```

Restart Codex and review the registered hooks using
`/hooks`.

For Pinned installations, verify that the installed
version matches the reference version.

#### References

- https://github.com/gastownhall/beads
- https://github.com/gastownhall/beads/releases/tag/v1.4.0
- https://github.com/gastownhall/beads/blob/main/docs/getting-started/installation.md
- https://github.com/gastownhall/beads/blob/main/docs/cli-reference/setup.md

### Agent OS

Agent OS provides project standards, product context
and functional specifications.

Superpowers remains responsible for technical planning
and implementation methodology.

#### Environment configuration

Before installation, add the following variable to
the persistent shell environment configuration:

```sh
export AGENT_OS_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/agent-os"
```

Reload the shell configuration before proceeding.

#### Latest

```sh
cd "$HOME"

mkdir -p "$(dirname "$AGENT_OS_HOME")"

git clone --depth 1 \
    https://github.com/buildermethods/agent-os.git \
    "$AGENT_OS_HOME"
```

#### Pinned

```sh
cd "$HOME"

mkdir -p "$(dirname "$AGENT_OS_HOME")"

git init "$AGENT_OS_HOME"

git -C "$AGENT_OS_HOME" remote add origin \
    https://github.com/buildermethods/agent-os.git

git -C "$AGENT_OS_HOME" fetch --depth 1 origin \
    e892e61d322759165e7d9173e92c1010406c9f4d

git -C "$AGENT_OS_HOME" checkout --detach FETCH_HEAD
```

Do not overwrite an existing Agent OS installation.

#### Verification

```sh
git -C "$AGENT_OS_HOME" rev-parse HEAD
```

For Pinned installations, verify that the checked-out
commit matches the reference commit.

#### Harness integration

Agent OS owns project standards, product context
and functional specifications.

Superpowers owns technical implementation plans
and software development methodology.

Beads owns persistent task state and dependencies.

Do not generate duplicate specifications or
maintain competing task trackers.

Load only the project standards relevant to
the current task.

No additional MCP servers, hooks or PATH entries
are required.

#### References

- https://github.com/buildermethods/agent-os
- https://buildermethods.com/agent-os

### MemPalace

MemPalace provides durable local memory, semantic recall, historical knowledge retrieval and conversation retention.

Install the Python package using uv and the official native Codex plugin.

Use Python 3.12 and the lightweight MCP interface.

#### Environment configuration

Before installation, add the following variable to the persistent shell environment configuration:

```sh
export MEMPALACE_CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/mempalace"
```

Reload the shell configuration before proceeding.

The palace data directory defaults to:

`${MEMPALACE_CONFIG_DIR}/palace`

Existing legacy installations may store configuration and palace data under `$HOME/.mempalace`.

Preserve existing palace data when migrating from a previous installation.

No additional PATH entries or symbolic links are required.

#### Latest

Install the latest stable Python package:

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install --upgrade \
        --python "$(mise where python@3.12)/bin/python" \
        mempalace
else
    uv tool install --upgrade \
        --python 3.12 \
        mempalace
fi
```

Install the official Codex plugin:

```sh
codex plugin marketplace add MemPalace/mempalace
codex plugin add mempalace@mempalace
```

#### Pinned

Install the reference Python package:

```sh
if command -v mise >/dev/null 2>&1; then
    uv tool install \
        --python "$(mise where python@3.12)/bin/python" \
        "mempalace==3.12.0"
else
    uv tool install \
        --python 3.12 \
        "mempalace==3.12.0"
fi
```

Install the official Codex plugin using the
reference release tag:

```sh
codex plugin marketplace add MemPalace/mempalace --ref v3.12.0
codex plugin add mempalace@mempalace
```

##### Apply the required Codex checkpoint fix

MemPalace 3.12.0 requires the checkpoint fix associated with upstream PR #3001.

The fix addresses Codex rollouts containing response-item messages without canonical conversation events.

Apply the exact reference commit to the installed Python package without replacing the stable release with the upstream development branch.

```sh
(
    set -eu

    executable="$(command -v mempalace)"
    python="$(python3 - "$executable" <<'PYPATH'
import pathlib, shlex, sys
p = pathlib.Path(sys.argv[1]).resolve()
with p.open("rb") as f:
    line = f.readline(4096).decode().strip()
if not line.startswith("#!"):
    raise SystemExit("Cannot identify Python entry point")
args = shlex.split(line[2:])
if len(args) != 1 or not pathlib.Path(args[0]).is_absolute() or not pathlib.Path(args[0]).name.startswith("python"):
    raise SystemExit("Unsupported launcher; resolve the uv environment explicitly")
print(args[0])
PYPATH
)"
    "$python" -c 'import importlib.metadata as m; assert m.version("mempalace") == "3.12.0"' 

    package_root="$("$python" -c \
        'import pathlib, mempalace; print(pathlib.Path(mempalace.__file__).resolve().parent.parent)')"

    patch_file="$(mktemp)"
    trap 'rm -f "$patch_file"' EXIT

    curl -fsSL \
        "https://github.com/MemPalace/mempalace/commit/8e7f6ead3975200597dbe551f751ad57bff2e98a.patch" \
        -o "$patch_file"

    cd "$package_root"
    # git apply supports non-repository working directories. Reject an empty selection.
    stats=$(git apply --numstat --include='mempalace/*' "$patch_file")
    if [ -z "$stats" ]; then echo 'No selected package changes' >&2; exit 1; fi

    if git apply --reverse --check \
        --include='mempalace/*' "$patch_file" 2>/dev/null
    then
        echo 'MemPalace patch already applied.'
    else
        git apply --check \
            --include='mempalace/*' "$patch_file"

        git apply \
            --include='mempalace/*' "$patch_file"

        echo 'MemPalace patch applied successfully.'
    fi

    git apply --reverse --check \
        --include='mempalace/*' "$patch_file"

    mempalace --version
)
```

Apply only changes affecting the installed MemPalace
Python package. Exclude upstream test files and other
repository-only artifacts.

The launcher discovery above supports direct Python shebangs and fails explicitly for wrappers; the automated installer must resolve those using verified uv metadata or a supported launcher inspection method. Validate patch paths and reject symlink targets before application. Do not initialize a Git repository inside site-packages.

The patch must pass the applicability check before
any installed source files are modified.

Reapply the patch after reinstalling the pinned
Python package.

Do not apply this patch automatically in Latest mode.
Newer releases may already contain the fix or require
a different implementation.

Reference:

- https://github.com/MemPalace/mempalace/pull/3001
- https://github.com/MemPalace/mempalace/commit/8e7f6ead3975200597dbe551f751ad57bff2e98a

#### Plugin-scoped MCP server configuration

Codex supports individual enablement and tool policies for plugin-provided MCP servers through the user configuration.

Keep the MemPalace plugin enabled while disabling its bundled Full MCP server using:

```toml
[plugins."<plugin-id>".mcp_servers.<server-id>]
enabled = false
```

Resolve the exact plugin identifier and bundled MCP server name from the installed plugin and marketplace manifests.

Register the standalone Light MCP server separately, using the locally installed MemPalace executable.

Expose only the following tools:

- `palace_query`
- `palace_exec`
- `palace_coordinate`

Preserve plugin-provided skills and lifecycle hooks.

Do not modify plugin manifests, cached plugin files or upstream implementation files.

Apply this configuration automatically in both Latest and Pinned installation modes.

Verify that:

- The MemPalace plugin remains enabled.
- The bundled Full MCP server is disabled.
- The standalone Light MCP server is operational.
- Exactly the three intended MCP tools are exposed.
- Plugin-provided skills remain discoverable.
- Required lifecycle hooks remain registered and trusted.

Validate the effective runtime configuration rather than relying exclusively on TOML syntax or standalone MCP registration listings.

Fail explicitly if the selected Codex or MemPalace version does not support the intended configuration.

Reference:

https://developers.openai.com/plugins/build/plugins

#### Codex integration

Preserve the native plugin skills and lifecycle hooks.

Use the lightweight MCP server instead of the full
MCP server to reduce context overhead.

The lightweight MCP executable is:

```sh
mempalace-light-mcp
```

The desired standalone MCP configuration is:

```toml
[mcp_servers.mempalace]
command = "mempalace-light-mcp"
env_vars = ["MEMPALACE_CONFIG_DIR"]
```

Ensure that the full MCP server registered by the
plugin is not active alongside the lightweight server.

Do not modify plugin-managed files or register
duplicate MCP servers.

Verify the plugin configuration before applying the standalone MCP configuration. Use a supported per-server override or disable mechanism to prevent the Full server from loading while preserving the plugin hooks and skills. If no such mechanism is available, stop and report the blocker; do not silently enable both servers.

The lightweight server exposes three tools:

- `palace_query`
- `palace_exec`
- `palace_coordinate`

#### Hooks

Preserve the lifecycle hooks provided by the
native Codex plugin.

Do not register duplicate hooks for conversation
mining, session recall or context compaction.

Inspect the active hooks before adding any missing
integration manually.

#### Skills

Preserve the official plugin skills:

- `mempalace`
- `mempalace-recall`
- `mempalace-task`

Do not install duplicate copies of these skills.

The MemPalace task workflow must not replace
Beads task management or native Codex agent
orchestration.

#### Harness integration

MemPalace owns durable historical knowledge,
conversation retention and semantic memory retrieval.

Native Codex memory remains enabled.

Context Mode owns context window optimization
and session context recovery.

Beads owns persistent task state, dependencies,
priorities and cross-session handoffs.

Agent OS owns project standards, product context
and functional specifications.

Superpowers owns software development methodology,
technical planning and implementation workflows.

Do not use MemPalace as a competing task tracker
or agent orchestration system.

Avoid unnecessary memory queries and duplicate
memory writes.

Retrieve historical context only when relevant
to the current task.

#### Project initialization

Do not initialize or mine arbitrary development
repositories during global harness installation.

Initialize MemPalace when required by a project,
using the official initialization workflow:

```sh
mempalace init .
```

Alternatively, invoke the native plugin skill
from the project directory:

```text
$mempalace:mempalace init
```

Reuse existing palace data and project wings.

Do not create duplicate memory stores.

#### Verification

```sh
mempalace --version
codex plugin list
codex plugin marketplace list
codex mcp list
cat "${CODEX_HOME:-$HOME/.codex}/hooks.json"
```

Restart Codex and inspect the active integrations:

```text
/hooks
/skills
/mcp
```

Verify that:

- The official MemPalace plugin is enabled.
- The lightweight MCP server is available.
- The full MCP server is not active.
- All three lightweight MCP tools are available.
- No duplicate lifecycle hooks are registered.
- Native Codex memory remains enabled.

For Pinned installations, verify the Python package
version, marketplace reference and required patch.

#### References

- https://github.com/MemPalace/mempalace
- https://github.com/MemPalace/mempalace/releases
- https://github.com/MemPalace/mempalace/pull/3001
- https://github.com/MemPalace/mempalace/tree/main/.codex-plugin
- https://pypi.org/project/mempalace/
  
  ## Automation verification and container contract
  

Treat command examples as release-specific candidates until checked against upstream documentation, manifests and actual CLI help. In particular validate Context7 setup and deferred OAuth, Semble integration, Beads setup/check, plugin overrides and hook trust. Do not invent unattended flags. Branch URLs are living references; release tags and exact commits are reference snapshots (record resolved commits).

For Context7, the two identical markers delimit one managed block: require exactly two occurrences in the expected order, preserve both, and fail on ambiguity. Do not rename upstream markers.

Resolve Node before any npm global installation: retain a compatible installed provider; otherwise check compatible platform packages, then existing mise, then nvm using the platform package if available. Verify the selected Node and npm paths and minimum version; do not change providers later.

Persist exports in one managed file, `${XDG_CONFIG_HOME:-$HOME/.config}/codex-harness/env.sh`, sourced by Bash and Zsh startup configuration and by the container entrypoint. Resolve paths once during installation. Do not rely on Docker RUN exports persisting across layers.

Non-interactive verification must distinguish PASS, FAIL, DEFERRED_AUTH and BLOCKED. Validate versions, configuration schemas, effective plugins, hooks, skills, environment and local MCP initialize/tools/list in isolated directories. Authentication is deferred; unsupported trust or plugin override is BLOCKED, not PASS. Slash commands are optional interactive diagnostics, not CI acceptance tests. Verify-only must not modify the live installation.

### Reference container layout (implementation contract)

The following is a skeleton for the future installer, not a working Dockerfile until its privilege separation and entrypoint are implemented. Use an allowlisted build context and a dedicated runtime user.

```dockerfile
FROM ubuntu:26.04
ARG INSTALL_MODE=pinned
RUN apt-get update && apt-get install -y --no-install-recommends bash ca-certificates git curl rsync python3 && rm -rf /var/lib/apt/lists/*
RUN useradd -m -s /bin/bash codex
WORKDIR /opt/harness
COPY . .
# Installer must implement privileged bootstrap and unprivileged deployment.
RUN bash ./install.sh --mode "$INSTALL_MODE" --container
USER codex
WORKDIR /workspace
ENTRYPOINT ["/opt/harness/scripts/container-entrypoint.sh"]
CMD ["codex"]
```

The entrypoint must source the managed environment file and exec the requested command. Persist workspace and selected runtime data without hiding installed configuration or plugins. If mounting the entire Codex home, implement safe initial population and upgrade reconciliation first. Never import host credentials during build.

Example `.dockerignore` minimum exclusions (audit tracked files and use an explicit allowlist in the final build):

```text
.git
**/auth.json
**/.env
**/.env.*
**/sessions
**/archived_sessions
**/memories
**/memories_v2
**/attachments
**/generated_images
**/history.jsonl
**/session_index.jsonl
**/*.sqlite*
**/*.db*
**/logs
**/cache
**/backups
**/plugins/cache
```

Build with `docker build --build-arg INSTALL_MODE=pinned -t codex-harness:pinned .` or `docker build --no-cache --build-arg INSTALL_MODE=latest -t codex-harness:latest .`. Validate both modes and architectures before claiming support.