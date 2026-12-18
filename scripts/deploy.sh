#!/usr/bin/env bash
set -euo pipefail
umask 077

# Resolve the repository root independently of the working directory.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

export DEPLOY_REPO_ROOT="$REPO_ROOT"

command -v uv >/dev/null 2>&1 || {
    echo "ERROR: uv is required."
    exit 1
}

PYTHON="$(uv python find 3.13)"

uv run \
    --no-project \
    --no-python-downloads \
    --python "$PYTHON" \
    --with 'tomlkit==0.13.3' \
    -- python - <<'PY'

import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib

from datetime import datetime
from pathlib import Path

import tomlkit


# ============================================================
# Environment
# ============================================================

HOME = Path.home()
REPO = Path(os.environ["DEPLOY_REPO_ROOT"]).resolve()
CODEX_HOME = HOME / ".codex"
GLOBAL_SKILLS = HOME / ".agents" / "skills"

SYSTEM = platform.system()
ARCH = platform.machine()

if SYSTEM not in ("Darwin", "Linux"):
    raise SystemExit(f"ERROR: Unsupported operating system: {SYSTEM}")

if ARCH not in ("x86_64", "amd64", "arm64", "aarch64"):
    raise SystemExit(f"ERROR: Unsupported architecture: {ARCH}")

XDG_CONFIG_HOME = Path(
    os.environ.get("XDG_CONFIG_HOME") or HOME / ".config"
)

XDG_DATA_HOME = Path(
    os.environ.get("XDG_DATA_HOME") or HOME / ".local/share"
)

XDG_STATE_HOME = Path(
    os.environ.get("XDG_STATE_HOME") or HOME / ".local/state"
)

XDG_CACHE_HOME = Path(
    os.environ.get("XDG_CACHE_HOME") or HOME / ".cache"
)

SERENA_HOME = XDG_DATA_HOME / "serena"
CRG_HOME = XDG_DATA_HOME / "code-review-graph"
SEMBLE_CACHE = XDG_CACHE_HOME / "semble"
CONTEXT_MODE_HOME = XDG_DATA_HOME / "context-mode"
CONTEXT_MODE_LINK = HOME / ".context-mode"
AGENT_OS_HOME = XDG_DATA_HOME / "agent-os"

RTK_HOME = (
    HOME / "Library/Application Support/rtk"
    if SYSTEM == "Darwin"
    else XDG_DATA_HOME / "rtk"
)

STAMP = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
BACKUP = XDG_STATE_HOME / "codex-backups" / f"deploy-{STAMP}"

ENVIRONMENT = {
    "XDG_CONFIG_HOME": str(XDG_CONFIG_HOME),
    "XDG_DATA_HOME": str(XDG_DATA_HOME),
    "XDG_STATE_HOME": str(XDG_STATE_HOME),
    "XDG_CACHE_HOME": str(XDG_CACHE_HOME),
    "AGENT_OS_HOME": str(AGENT_OS_HOME),
    "SERENA_HOME": str(SERENA_HOME),
    "CRG_HOME": str(CRG_HOME),
    "SEMBLE_CACHE_LOCATION": str(SEMBLE_CACHE),
}

PROFILES = (
    "minimal",
    "ultra-economy",
    "economy",
    "balanced",
    "deep",
    "frontier",
    "free",
)

REQUIRED_TOOLS = (
    "codex",
    "uv",
    "node",
    "git",
    "rtk",
    "bd",
    "serena",
    "serena-hooks",
    "semble",
    "mempalace",
    "code-review-graph",
)

TOOLS = {}

print("=== Deployment environment ===")
print(f"Platform:   {SYSTEM} {ARCH}")
print(f"Repository: {REPO}")
print(f"Codex home: {CODEX_HOME}")
print(f"Backup:     {BACKUP}")


# ============================================================
# Preflight checks
# ============================================================

print("\n=== Required executables ===")

for name in REQUIRED_TOOLS:
    executable = shutil.which(name)

    if executable is None:
        raise SystemExit(f"ERROR: Missing executable: {name}")

    TOOLS[name] = executable
    print(f"{name}: {executable}")

required_files = [
    REPO / "AGENTS.md",
    REPO / "RTK.md",
    REPO / "config.toml",
    REPO / "hooks.json",
    REPO / "scripts/sync-skills.sh",
]

required_files.extend(
    REPO / f"{name}.config.toml"
    for name in PROFILES
)

for path in required_files:
    if not path.is_file():
        raise SystemExit(f"ERROR: Missing repository file: {path}")

if not AGENT_OS_HOME.is_dir():
    raise SystemExit(f"ERROR: Agent OS not installed: {AGENT_OS_HOME}")

if CONTEXT_MODE_LINK.is_symlink():
    if CONTEXT_MODE_LINK.resolve() != CONTEXT_MODE_HOME.resolve():
        raise SystemExit(
            f"ERROR: Unexpected Context Mode symlink: {CONTEXT_MODE_LINK}"
        )
elif CONTEXT_MODE_LINK.exists():
    if CONTEXT_MODE_LINK.resolve() != CONTEXT_MODE_HOME.resolve():
        raise SystemExit(
            "ERROR: Existing Context Mode directory requires migration."
        )


# ============================================================
# Configuration helpers
# ============================================================

# Verify audited integration snapshots before writing any runtime files.
manifest = json.loads((REPO / "managed-integrations.json").read_text())
if manifest["schema_version"] != 1:
    raise SystemExit("ERROR: Unsupported integration manifest")

def verify_digest(content, expected, label):
    if hashlib.sha256(content).hexdigest() != expected:
        raise SystemExit(f"ERROR: Integration checksum mismatch: {label}")

canonical_agents = (REPO / "AGENTS.md").read_bytes()
for name, opening, closing in (
    ("context7", b"<!-- context7 -->", b"<!-- context7 -->"),
    ("beads", b"<!-- BEGIN BEADS CODEX SETUP:", b"<!-- END BEADS CODEX SETUP -->"),
):
    expected_count = 2 if opening == closing else 1
    if canonical_agents.count(opening) != expected_count or canonical_agents.count(closing) != expected_count:
        raise SystemExit(f"ERROR: Invalid managed markers: {name}")
    start = canonical_agents.index(opening)
    end = canonical_agents.index(closing, start + len(opening)) + len(closing)
    verify_digest(canonical_agents[start:end], manifest["blocks"][name], name)

for relative, entry in manifest["files"].items():
    verify_digest((REPO / relative).read_bytes(), entry["sha256"], relative)

revision = subprocess.check_output(["git", "-C", str(AGENT_OS_HOME), "rev-parse", "HEAD"], text=True).strip()
if revision != manifest["versions"]["agent_os"]:
    raise SystemExit("ERROR: Agent OS revision mismatch")
for relative, digest in manifest["agent_os_sources"].items():
    verify_digest((AGENT_OS_HOME / relative).read_bytes(), digest, relative)
print("PASS: Managed integration snapshots verified")

def read_toml(path):
    return tomlkit.parse(path.read_text(encoding="utf-8"))


def read_local_config():
    path = CODEX_HOME / "config.toml"

    if path.exists():
        return read_toml(path)

    return tomlkit.document()


def ensure_table(document, name):
    if name not in document:
        document[name] = tomlkit.table()

    return document[name]


def remove_machine_state(document):
    # Project trust must be established locally.
    document.pop("projects", None)

    # Hook authorization hashes are machine-specific.
    hooks = document.get("hooks")

    if hooks is not None:
        hooks.pop("state", None)

        if not hooks:
            document.pop("hooks", None)


def replace_home(value):
    return value.replace("/Users/michele", str(HOME))


def preserve_local_desktop(document, local):
    # Never deploy desktop runtime paths from another machine.
    document.pop("notify", None)
    document.pop("desktop", None)

    mcp = ensure_table(document, "mcp_servers")
    mcp.pop("node_repl", None)

    marketplaces = ensure_table(document, "marketplaces")

    for name in list(marketplaces):
        if marketplaces[name].get("source_type") == "local":
            del marketplaces[name]

    plugins = ensure_table(document, "plugins")

    for name in list(plugins):
        if name.endswith((
            "@openai-bundled",
            "@openai-primary-runtime",
        )):
            del plugins[name]

    policy = document.get("shell_environment_policy", {})
    policy_set = policy.get("set", {})
    policy_set.pop(
        "NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S",
        None,
    )

    # Restore desktop settings generated on this machine.
    for name in ("notify", "desktop"):
        if name in local:
            document[name] = local[name]

    local_mcp = local.get("mcp_servers", {})

    if "node_repl" in local_mcp:
        mcp["node_repl"] = local_mcp["node_repl"]

    for name, entry in local.get("marketplaces", {}).items():
        if entry.get("source_type") == "local":
            marketplaces[name] = entry

    # Preserve locally installed plugins not managed by the repository.
    for name, entry in local.get("plugins", {}).items():
        if name not in plugins:
            plugins[name] = entry

    local_policy = local.get("shell_environment_policy", {})
    local_set = local_policy.get("set", {})

    browser_hash = local_set.get(
        "NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S"
    )

    if browser_hash is not None:
        policy = ensure_table(document, "shell_environment_policy")
        settings = ensure_table(policy, "set")
        settings["NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S"] = browser_hash


# ============================================================
# Render canonical config.toml
# ============================================================

print("\n=== Rendering canonical configuration ===")

local_config = read_local_config()
config = read_toml(REPO / "config.toml")

remove_machine_state(config)
preserve_local_desktop(config, local_config)

mcp = ensure_table(config, "mcp_servers")

# Serena
serena = ensure_table(mcp, "serena")
serena["command"] = TOOLS["serena"]

serena_env = ensure_table(serena, "env")
serena_env["SERENA_HOME"] = str(SERENA_HOME)

# Semble: use the installed executable instead of uvx.
semble = ensure_table(mcp, "semble")
semble["command"] = TOOLS["semble"]
semble.pop("args", None)

semble_env = ensure_table(semble, "env")
semble_env["SEMBLE_CACHE_LOCATION"] = str(SEMBLE_CACHE)

# Code Review Graph: preserve the canonical tool whitelist.
crg = ensure_table(mcp, "code-review-graph")
crg["command"] = TOOLS["code-review-graph"]

crg_env = ensure_table(crg, "env")
crg_env["CRG_HOME"] = str(CRG_HOME)

# Avoid forwarding variables already explicitly defined
# in the MCP server environment.
for server in (serena, semble, crg):
    explicit_env = set(server.get("env", {}).keys())

    if "env_vars" in server:
        inherited_env = [
            name
            for name in server["env_vars"]
            if name not in explicit_env
        ]

        if inherited_env:
            server["env_vars"] = inherited_env
        else:
            del server["env_vars"]

# Explicitly enable the required native plugins.
plugins = ensure_table(config, "plugins")

for name in (
    "superpowers@openai-curated-remote",
    "mempalace@mempalace",
    "context-mode@context-mode",
):
    plugin = ensure_table(plugins, name)
    plugin["enabled"] = True

# Export the environment to Codex-managed shell commands.
policy = ensure_table(config, "shell_environment_policy")
policy_set = ensure_table(policy, "set")

for name, value in ENVIRONMENT.items():
    policy_set[name] = value

# Preserve canonical sandbox settings and adapt RTK storage.
sandbox = ensure_table(config, "sandbox_workspace_write")

roots = []

for root in sandbox.get("writable_roots", []):
    if root == "/Users/michele/Library/Application Support/rtk":
        roots.append(str(RTK_HOME))
    else:
        roots.append(replace_home(root))

if str(RTK_HOME) not in roots:
    roots.append(str(RTK_HOME))

sandbox["writable_roots"] = list(dict.fromkeys(roots))

# Preserve trust decisions established on this machine.
if "projects" in local_config:
    config["projects"] = local_config["projects"]


# ============================================================
# Render canonical hooks.json
# ============================================================

hooks = json.loads(
    (REPO / "hooks.json").read_text(encoding="utf-8")
)


def render_hook_command(command):
    command = command.replace(
        "'/Users/michele/.local/share/serena'",
        shlex.quote(str(SERENA_HOME)),
    )

    for name in ("serena-hooks", "mempalace"):
        command = command.replace(
            f"/Users/michele/.local/bin/{name}",
            shlex.quote(TOOLS[name]),
        )

    # Preserve the original Beads and RTK hook commands.
    command = re.sub(
        r"\bcode-review-graph\b",
        lambda _: shlex.quote(TOOLS["code-review-graph"]),
        command,
    )

    if "/Users/michele" in command:
        raise SystemExit(
            f"ERROR: Unresolved source-machine hook path: {command}"
        )

    return command


hook_count = 0

for event, groups in hooks["hooks"].items():
    for group in groups:
        for hook in group["hooks"]:
            if hook.get("type") == "command":
                hook["command"] = render_hook_command(
                    hook["command"]
                )
                hook_count += 1

hooks_text = json.dumps(
    hooks,
    indent=2,
    ensure_ascii=False,
) + "\n"

# Retain local hook approvals only when the hook file is unchanged.
local_hooks_path = CODEX_HOME / "hooks.json"

if local_hooks_path.is_file():
    try:
        unchanged = (
            json.loads(local_hooks_path.read_text()) == hooks
        )
    except (ValueError, OSError):
        unchanged = False

    local_hook_state = local_config.get("hooks", {}).get("state")

    if unchanged and local_hook_state is not None:
        hook_config = ensure_table(config, "hooks")
        hook_config["state"] = local_hook_state

print(f"Rendered command hooks: {hook_count}")


# ============================================================
# Build deployment plan
# ============================================================

plan = {}


def add_file(source, destination):
    if source.is_symlink():
        raise SystemExit(f"ERROR: Source symlink: {source}")

    plan[destination] = (
        source.read_bytes(),
        source.stat().st_mode & 0o777,
    )


def add_text(destination, content, mode=0o600):
    plan[destination] = (content.encode("utf-8"), mode)


add_text(
    CODEX_HOME / "config.toml",
    tomlkit.dumps(config),
)

add_text(
    CODEX_HOME / "hooks.json",
    hooks_text,
)

for name in PROFILES:
    source = REPO / f"{name}.config.toml"
    profile = read_toml(source)

    remove_machine_state(profile)

    add_text(
        CODEX_HOME / source.name,
        tomlkit.dumps(profile),
    )

agents_text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
if agents_text.count("__CODEX_HOME__") != 1 or not agents_text.startswith("@__CODEX_HOME__/RTK.md\n"):
    raise SystemExit("ERROR: Invalid RTK reference placeholder")
add_text(CODEX_HOME / "AGENTS.md", agents_text.replace("__CODEX_HOME__", str(CODEX_HOME)))
add_file(REPO / "RTK.md", CODEX_HOME / "RTK.md")

for directory in (
    "agents",
    "skills",
    "global-agents",
    "rules",
    "scripts",
):
    for source in sorted((REPO / directory).rglob("*")):
        if source.is_file() and source != REPO / "scripts/deploy.sh":
            add_file(
                source,
                CODEX_HOME / source.relative_to(REPO),
            )

skills_source = REPO / "global-agents/skills"

for source in sorted(skills_source.rglob("*")):
    if source.is_file():
        add_file(
            source,
            GLOBAL_SKILLS / source.relative_to(skills_source),
        )


# ============================================================
# Generate portable shell environment
# ============================================================

env_lines = [
    "# Generated by scripts/deploy.sh.",
    "# Source this file from the interactive shell if needed.",
    "",
]

for name, value in ENVIRONMENT.items():
    env_lines.append(
        f"export {name}={shlex.quote(value)}"
    )

env_lines.append("")

add_text(
    CODEX_HOME / "environment.sh",
    "\n".join(env_lines),
)


# ============================================================
# Validate all files before modifying the installation
# ============================================================

print("\n=== Validating deployment plan ===")

for destination, (content, mode) in plan.items():

    if destination.suffix in (".md", ".toml", ".json", ".yaml", ".yml"):
        text = content.decode("utf-8")
        if "__CODEX_HOME__" in text:
            raise SystemExit(f"ERROR: Unresolved placeholder: {destination}")
        if HOME != Path("/Users/michele") and "/Users/michele/" in text:
            raise SystemExit(f"ERROR: Source-machine path: {destination}")

    if destination.suffix == ".toml":
        tomllib.loads(content.decode("utf-8"))

    elif destination.suffix == ".json":
        json.loads(content.decode("utf-8"))

    elif destination.suffix == ".sh":
        subprocess.run(
            ["bash", "-n"],
            input=content,
            check=True,
        )

    # Do not follow destination symlinks.
    for path in (destination, *destination.parents):
        if path == HOME:
            break

        if path.is_symlink():
            raise SystemExit(
                f"ERROR: Unexpected destination symlink: {path}"
            )

    if destination.exists() and not destination.is_file():
        raise SystemExit(
            f"ERROR: Destination is not a regular file: {destination}"
        )

print(f"PASS: {len(plan)} deployment files validated")


# ============================================================
# Backup existing files
# ============================================================

print("\n=== Backing up existing configuration ===")

BACKUP.mkdir(parents=True, exist_ok=False)

changed = []
unchanged = []

for destination, (content, mode) in plan.items():

    if destination.exists():
        if destination.read_bytes() == content:
            unchanged.append(destination)
            continue

        backup_file = BACKUP / destination.relative_to(HOME)
        backup_file.parent.mkdir(parents=True, exist_ok=True)

        shutil.copy2(destination, backup_file)
        print(f"BACKED UP: {destination}")

    changed.append(destination)

manifest = {
    "repository": str(REPO),
    "platform": SYSTEM,
    "architecture": ARCH,
    "changed": [str(path) for path in changed],
    "unchanged": [str(path) for path in unchanged],
}

(BACKUP / "manifest.json").write_text(
    json.dumps(manifest, indent=2) + "\n",
    encoding="utf-8",
)


# ============================================================
# Deploy with atomic file replacement
# ============================================================

print("\n=== Deploying canonical configuration ===")

applied = []


def atomic_write(destination, content, mode):
    destination.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary = tempfile.mkstemp(
        prefix=f".{destination.name}.",
        dir=destination.parent,
    )

    temporary = Path(temporary)

    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())

        temporary.chmod(mode)
        os.replace(temporary, destination)

    finally:
        if temporary.exists():
            temporary.unlink()


try:
    for destination in changed:
        content, mode = plan[destination]
        existed = destination.exists()

        atomic_write(destination, content, mode)
        applied.append(destination)

        action = "OVERWRITTEN" if existed else "INSTALLED"
        print(f"{action}: {destination}")

    for destination in unchanged:
        print(f"UNCHANGED: {destination}")

    # Verify the canonical global skills.
    subprocess.run(
        [
            "bash",
            str(CODEX_HOME / "scripts/sync-skills.sh"),
            "check",
        ],
        check=True,
    )

    # Verify deployed file contents.
    for destination, (content, _) in plan.items():
        if destination.read_bytes() != content:
            raise RuntimeError(
                f"Deployment verification failed: {destination}"
            )

except BaseException:
    print("\nERROR: Deployment failed. Restoring previous files.")

    for destination in reversed(applied):
        backup_file = BACKUP / destination.relative_to(HOME)

        if backup_file.exists():
            atomic_write(
                destination,
                backup_file.read_bytes(),
                backup_file.stat().st_mode & 0o777,
            )
        elif destination.exists():
            destination.unlink()

    raise


# ============================================================
# Initialize persistent storage directories
# ============================================================

print("\n=== Persistent storage directories ===")

for directory in (
    SERENA_HOME,
    CRG_HOME,
    SEMBLE_CACHE,
    CONTEXT_MODE_HOME,
    RTK_HOME,
):
    directory.mkdir(parents=True, exist_ok=True)
    print(f"READY: {directory}")

if (
    not CONTEXT_MODE_LINK.exists()
    and not CONTEXT_MODE_LINK.is_symlink()
):
    CONTEXT_MODE_LINK.symlink_to(
        CONTEXT_MODE_HOME,
        target_is_directory=True,
    )

    print(
        f"LINKED: {CONTEXT_MODE_LINK} -> {CONTEXT_MODE_HOME}"
    )


# ============================================================
# Final report
# ============================================================

print("\n=== Deployment summary ===")
print(f"Platform:        {SYSTEM} {ARCH}")
print(f"Profiles:        {len(PROFILES)}")
print(f"Command hooks:   {hook_count}")
print(f"Changed files:   {len(changed)}")
print(f"Unchanged files: {len(unchanged)}")
print(f"Backup:          {BACKUP}")
print(f"Environment:     {CODEX_HOME / 'environment.sh'}")
print("PASS: Canonical configuration deployed")

PY
