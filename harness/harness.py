#!/usr/bin/env python3
"""Install and diagnose the local Codex harness without replacing user configuration."""
import argparse
import hashlib
import io
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path

from protocol import connect

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "runtime"
SOURCE = ROOT.parent
CODEX = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser().resolve()
DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "ai-memory"
USER_BIN = Path.home() / ".local/bin"
SHARED_SKILLS = Path.home() / ".agents/skills"
PROFILES = ("ultra-economy", "economy", "balanced", "deep", "frontier")
ROLES = ("explorer", "executor", "advanced_executor", "reviewer", "reasoner", "deep_reasoner")
SERVERS = ("context-mode", "serena", "codegraph", "basic-memory")
SKILLS = ("context-management", "memory-management", "code-intelligence", "verification-before-completion")
MAINTENANCE = ("install", "doctor", "update", "benchmark")
PLATFORM = platform.system()
ARCH = {"AMD64": "x86_64", "arm64": "aarch64"}.get(platform.machine(), platform.machine())
INTEL_MAC = PLATFORM == "Darwin" and ARCH == "x86_64"
VERSIONS = json.loads((ROOT / "tools.json").read_text())
NPM = RUNTIME / "npm"
BIN = RUNTIME / "bin"
NPM_BIN = NPM / "node_modules/.bin"
NODE_BIN = RUNTIME / "node" / VERSIONS["node"] / "bin"


def run(*args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, text=True, **kwargs)


def output(*args, timeout=30, **kwargs):
    return run(*args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, **kwargs).stdout.strip()


def download(url):
    return subprocess.run(["curl", "-fsSL", "--max-time", "90", url], check=True,
                          stdout=subprocess.PIPE).stdout


def executable(name):
    result = shutil.which(name)
    if not result:
        raise RuntimeError(f"executable missing: {name}")
    return result


def launch_env():
    return dict(os.environ, PATH=os.pathsep.join(map(str, (BIN, NPM_BIN, NODE_BIN, os.environ.get("PATH", "")))))


def uv_env():
    return dict(launch_env(), UV_TOOL_DIR=str(RUNTIME / "uv-tools"), UV_TOOL_BIN_DIR=str(BIN),
                UV_CACHE_DIR=str(RUNTIME / "uv-cache"), UV_PYTHON_INSTALL_DIR=str(RUNTIME / "python"),
                CARGO_HOME=str(RUNTIME / "cargo"))


def install_release(name, update):
    if shutil.which(name, path=str(BIN)) and not update:
        return
    repo, tag_prefix = {"rtk": ("rtk-ai/rtk", "v"), "uv": ("astral-sh/uv", ""),
                        "codex": ("openai/codex", "rust-v")}[name]
    tag = tag_prefix + VERSIONS[name]
    suffix = "latest" if update else f"tags/{tag}"
    release = json.loads(download(f"https://api.github.com/repos/{repo}/releases/{suffix}"))
    target = {
        "Darwin": "apple-darwin",
        "Linux": "unknown-linux-gnu" if name == "uv" else "unknown-linux-musl",
        "Windows": "pc-windows-msvc",
    }[PLATFORM]
    binary = name + (".exe" if PLATFORM == "Windows" else "")
    stem = ("rtk-oss" if name == "rtk" else name) + f"-{ARCH}-{target}"
    extension = ".zip" if PLATFORM == "Windows" else ".tar.gz"
    asset = next((item for item in release["assets"] if item["name"] == stem + extension), None)
    if asset is None:
        raise RuntimeError(f"no upstream release asset for {stem}")
    raw = download(asset["browser_download_url"])
    if "sha256:" + hashlib.sha256(raw).hexdigest() != asset.get("digest"):
        raise RuntimeError(f"release digest did not match for {stem}")
    if extension == ".zip":
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            content = archive.read(next(x for x in archive.namelist() if Path(x).name == binary))
    else:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            member = next(x for x in archive if x.isfile() and Path(x.name).name in (binary, stem))
            content = archive.extractfile(member).read()
    atomic(BIN / binary, content, 0o755)
    print(output(BIN / binary, "--version"))


def node_compatible():
    try:
        version, node_arch = output("node", "-p", "process.versions.node+' '+process.arch").split()
        architecture = {"x86_64": "x64", "aarch64": "arm64"}.get(ARCH)
        return tuple(map(int, version.split("."))) >= (24, 15, 0) and node_arch == architecture and bool(shutil.which("npm"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def bootstrap_tools():
    if not node_compatible():
        os_name = {"Darwin": "darwin", "Linux": "linux"}[PLATFORM]
        architecture = {"x86_64": "x64", "aarch64": "arm64"}[ARCH]
        version = VERSIONS["node"]
        stem = f"node-v{version}-{os_name}-{architecture}"
        filename = f"{stem}.tar.gz"
        upstream = f"https://nodejs.org/dist/v{version}"
        checksums = download(f"{upstream}/SHASUMS256.txt").decode()
        expected = next((digest for digest, name in (line.split() for line in checksums.splitlines())
                         if name == filename), None)
        raw = download(f"{upstream}/{filename}")
        if expected != hashlib.sha256(raw).hexdigest():
            raise RuntimeError(f"Node checksum did not match for {filename}")
        parent = NODE_BIN.parent.parent
        parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as staging:
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
                archive.extractall(staging, filter="data")
            node_home = NODE_BIN.parent
            if node_home.exists():
                raise RuntimeError(f"existing managed Node install is incomplete: {node_home}")
            (Path(staging) / stem).rename(node_home)
        os.environ["PATH"] = launch_env()["PATH"]
    if not shutil.which("codex"):
        install_release("codex", update=False)
        os.environ["PATH"] = launch_env()["PATH"]


def install_tools(update=False):
    for name in ("uv", "rtk"):
        install_release(name, update)
    npm_packages = {"context-mode": "context-mode", "codegraph": "@colbymchenry/codegraph"}
    packages = [f"{package}@{'latest' if update else VERSIONS[name]}"
                for name, package in npm_packages.items()
                if update or not shutil.which(name, path=str(NPM_BIN))]
    if packages:
        npm_env = dict(os.environ, npm_config_cache=str(RUNTIME / "npm-cache"))
        if not npm_env.get("npm_config_cafile"):
            for cafile in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
                if Path(cafile).is_file():
                    npm_env["npm_config_cafile"] = cafile
                    break
        run("npm", "install", "--prefix", NPM, "--ignore-scripts", "--no-audit", "--no-fund",
            *packages, env=npm_env)
    uv = shutil.which("uv", path=str(BIN))
    for package, command in (("serena-agent", "serena"), ("basic-memory", "basic-memory")):
        if shutil.which(command, path=str(BIN)) and not update:
            continue
        version = VERSIONS[package]
        python = "3.14"
        extra = []
        if package == "basic-memory" and INTEL_MAC:
            version = VERSIONS["basic-memory-macos-x86_64"]
            python = "3.13"
            extra = ["--with", "fastembed==0.9.0", "--with", "onnxruntime==1.23.2"]
        requirement = package if update and not extra else f"{package}=={version}"
        if update:
            extra += ["--upgrade"]
        run(uv, "tool", "install", "--python", python, *extra, requirement, env=uv_env())


def commands():
    node = output(executable("node"), "-p", "process.execPath")
    return {
        "context-mode": ([node, str(NPM / "node_modules/context-mode/cli.mjs"), "server",
                          "--agent", "codex"], {"CONTEXT_MODE_DATA_DIR": str(RUNTIME / "context-mode")}),
        "serena": ([shutil.which("serena", path=str(BIN)) or str(BIN / "serena"),
                    "start-mcp-server", "--context=codex", "--project-from-cwd",
                    "--enable-web-dashboard=false"], {
                        "SERENA_HOME": str(RUNTIME / "serena"),
                        "UV_CACHE_DIR": str(RUNTIME / "uv-cache"),
                        "UV_TOOL_DIR": str(RUNTIME / "uv-tools"),
                        "UV_PYTHON_INSTALL_DIR": str(RUNTIME / "python"),
                    }),
        "codegraph": ([node, str(NPM / "node_modules/@colbymchenry/codegraph/npm-shim.js"),
                       "serve", "--mcp", "--no-watch", "--no-telemetry"],
                      {"CODEGRAPH_NO_DAEMON": "1"}),
        "basic-memory": ([shutil.which("basic-memory", path=str(BIN)) or str(BIN / "basic-memory"),
                          "mcp"], {"BASIC_MEMORY_CONFIG_DIR": str(DATA / ".state"),
                                   "BASIC_MEMORY_CLOUD_MODE": "false"}),
    }


def atomic(path, content, mode=None):
    if path.exists() and path.read_bytes() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = mode or (stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(content)
    try:
        temp.chmod(mode)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def set_key(text, section, key, value):
    table = re.search(r"^\[" + re.escape(section) + r"\][ \t]*$", text, re.M) if section else None
    if section and not table:
        return text.rstrip() + f"\n\n[{section}]\n{key} = {value}\n"
    start = table.end() + 1 if table else 0
    following = re.search(r"^\[", text[start:], re.M)
    end = start + following.start() if following else len(text)
    chunk = text[start:end]
    pattern = rf"^{re.escape(key)}[ \t]*=.*$"
    line = f"{key} = {value}"
    changed, count = re.subn(pattern, lambda _: line, chunk, flags=re.M)
    return text[:start] + (changed if count else line + "\n" + chunk) + text[end:]


def merge_config(path, server_commands):
    original = path.read_text() if path.exists() else ""
    previous = tomllib.loads(original)
    desired = original
    settings = {
        "": {"model": "gpt-6.1-terra", "model_reasoning_effort": "high"},
        "agents": {"enabled": True, "max_concurrent_threads_per_session": 2, "max_depth": 1,
                   "default_subagent_model": "gpt-6-luna", "default_subagent_reasoning_effort": "medium"},
        "features": {"multi_agent": True, "code_mode": False},
    }
    for role in ROLES:
        section = previous.get("agents", {}).get(role, {})
        if section.get("config_file", f"agents/{role}.toml") != f"agents/{role}.toml":
            raise RuntimeError(f"existing custom registration must be reconciled: {role}")
        description = tomllib.loads((SOURCE / f"agents/{role}.toml").read_text())["description"]
        settings[f"agents.{role}"] = {"description": description, "config_file": f"agents/{role}.toml"}
    for section, keys in settings.items():
        for key, value in keys.items():
            desired = set_key(desired, section, key, json.dumps(value, ensure_ascii=False))
    for name, (command, env) in server_commands.items():
        existing = previous.get("mcp_servers", {}).get(name)
        if existing:
            current_env = existing.get("env", {})
            if (existing.get("command"), existing.get("args")) != (command[0], command[1:]) or any(
                    key in env and env[key] != value for key, value in current_env.items()):
                raise RuntimeError(f"existing MCP server must be reconciled: {name}")
            if all(current_env.get(key) == value for key, value in env.items()):
                continue
            env = current_env | env
        else:
            desired = set_key(desired, f"mcp_servers.{name}", "command", json.dumps(command[0], ensure_ascii=False))
            desired = set_key(desired, f"mcp_servers.{name}", "args", json.dumps(command[1:], ensure_ascii=False))
        if env:
            new_env = ", ".join(f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in env.items())
            desired = set_key(desired, f"mcp_servers.{name}", "env", "{ " + new_env + " }")
    tomllib.loads(desired)
    atomic(path, desired.encode())


def backup(paths):
    folder = Path(tempfile.mkdtemp(prefix="harness-backup.", dir=CODEX))
    entries = {}
    for number, path in enumerate(dict.fromkeys(paths)):
        if path.is_file():
            shutil.copy2(path, folder / str(number))
            entries[str(path)] = str(number)
        else:
            entries[str(path)] = None
    (folder / "manifest.json").write_text(json.dumps(entries, indent=2) + "\n")
    print(f"Backup: {folder}")
    return folder


def parse_skills():
    for name in SKILLS:
        frontmatter = (ROOT / f"skills/{name}/SKILL.md").read_text().split("---", 2)
        if (len(frontmatter) != 3 or frontmatter[0].strip()
                or f"name: {name}" not in frontmatter[1].splitlines()
                or not re.search(r"^description: .+", frontmatter[1], re.M)):
            raise ValueError(f"invalid skill frontmatter: {name}")


def create_projects(command, env):
    state = Path(env["BASIC_MEMORY_CONFIG_DIR"])
    paths = {"global": DATA / "global", "lig": DATA / "projects/lig",
             "dotfiles-nomad": DATA / "projects/dotfiles-nomad"}
    local_env = dict(os.environ, **env)
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    for category in ("preferences", "conventions", "lessons", "architecture"):
        (paths["global"] / category).mkdir(exist_ok=True)
    config_path = state / "config.json"
    if not config_path.exists():
        initial = {"projects": {name: {"path": str(path)} for name, path in paths.items()},
                   "default_project": "global"}
        atomic(config_path, (json.dumps(initial, indent=2) + "\n").encode())
    configured = json.loads(config_path.read_text())["projects"]
    for name, path in paths.items():
        entry = configured.get(name)
        if entry is None:
            run(command[0], "project", "add", name, path, "--local", env=local_env)
        elif Path(entry["path"] if isinstance(entry, dict) else entry).expanduser() != path:
            raise RuntimeError(f"existing Basic Memory project has another path: {name}")
    output(command[0], "project", "list", "--local", "--json", env=local_env)
    state.chmod(0o700)


def fragment(path, server_commands):
    mcp = {}
    for name, (command, env) in server_commands.items():
        if name == "context-mode":
            command = [*command[:-1], "opencode"]
        elif name == "serena":
            command = ["--context=ide-assistant" if arg == "--context=codex" else arg for arg in command]
        item = {"type": "local", "command": command, "enabled": True}
        if env:
            item["environment"] = env
        mcp[name] = item
    atomic(path, (json.dumps({"$schema": "https://opencode.ai/config.json", "mcp": mcp}, indent=2)
                  + "\n").encode())


def link(target, source):
    if target.is_symlink() and target.resolve() == source.resolve():
        return
    if target.is_symlink() and source == ROOT / "launch.sh" and target.resolve() == ROOT / "harness.py":
        temporary = target.with_name(f".{target.name}.{os.getpid()}")
        temporary.symlink_to(source)
        temporary.replace(target)
        return
    if target.exists() or target.is_symlink():
        raise RuntimeError(f"existing path must be preserved: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(source, target_is_directory=source.is_dir())


def zsh_aliases(path):
    original = path.read_text()
    aliases = '\n'.join(f"alias codex-{name}='codex --profile {name}'" for name in PROFILES)
    marker = "# ai-harness: Codex profiles"
    block = marker + "\n" + aliases + "\n# ai-harness: end profiles"
    if marker in original:
        desired = re.sub(r"(?ms)^# ai-harness: Codex profiles\n.*?^# ai-harness: end profiles$",
                         lambda _: block, original)
    else:
        desired = re.sub(r"(?m)^alias codex-(economy|deep)='codex -c model_reasoning_effort=(low|high)'\n",
                         "", original)
        conflicts = [n for n in PROFILES if f"alias codex-{n}=" in desired]
        if conflicts:
            raise RuntimeError(f"existing Zsh aliases require manual merge: {', '.join(conflicts)}")
        desired = desired.rstrip() + "\n\n" + block + "\n"
    with tempfile.NamedTemporaryFile(suffix=".zsh") as candidate:
        candidate.write(desired.encode())
        candidate.flush()
        run("zsh", "-n", candidate.name)
    atomic(path.resolve(), desired.encode())


def install(args):
    print(f"{PLATFORM} {ARCH} | Codex home {CODEX} | memory {DATA}")
    if args.dry_run:
        for name in ("codex", "node", "npm", "uv", "rtk", "context-mode", "serena", "codegraph", "basic-memory"):
            print(f"{name}: {shutil.which(name, path=launch_env()['PATH']) or 'missing'}")
        print("Plan: install missing managed releases, merge Codex settings, create memory projects")
        print("Plan: publish shared skills, command links, and OpenCode fragment")
        if args.zshrc:
            print(f"Plan: update profile aliases in {args.zshrc}")
        return 0
    parse_skills()
    if args.bootstrap and not args.use_installed:
        executable("curl")
        executable("git")
        bootstrap_tools()
    for name in ("codex", "curl", "git", "node", "npm"):
        executable(name)
    node_version = tuple(map(int, output("node", "--version").removeprefix("v").split(".")))
    if node_version < (24, 15, 0):
        raise RuntimeError("Context Mode requires Node >=24.15")
    CODEX.mkdir(parents=True, exist_ok=True)
    config = CODEX / "config.toml"
    assets = [Path("AGENTS.md"), *(Path(f"{name}.config.toml") for name in PROFILES),
              *(Path(f"agents/{name}.toml") for name in ROLES)]
    paths = [config, DATA / ".state/config.json", *(CODEX / asset for asset in assets)]
    if args.zshrc:
        paths.append(args.zshrc.resolve())
    if not config.exists() or any((CODEX / asset) != (SOURCE / asset) for asset in assets) or args.zshrc:
        backup(paths)
    else:
        backup([config, DATA / ".state/config.json"])
    if args.use_installed:
        for name in ("uv", "rtk", "context-mode", "serena", "codegraph", "basic-memory"):
            executable_in_env(name)
    else:
        install_tools()
    for asset in assets:
        destination = CODEX / asset
        if destination.exists() and destination.read_bytes() != (SOURCE / asset).read_bytes():
            raise RuntimeError(f"existing file requires manual merge: {destination}")
        atomic(destination, (SOURCE / asset).read_bytes())
    registered = commands()
    create_projects(*registered["basic-memory"])
    original_config = config.read_bytes() if config.exists() else None
    merge_config(config, registered)
    try:
        output("codex", "--strict-config", "app-server", "--print-startup-config")
    except subprocess.SubprocessError:
        if original_config is None:
            config.unlink()
        else:
            atomic(config, original_config)
        raise
    fragment(ROOT / "opencode.fragment.json", registered)
    for skill in SKILLS:
        link(SHARED_SKILLS / skill, ROOT / "skills" / skill)
    launcher = ROOT / "launch.sh"
    for name in (*[f"ai-harness-{item}" for item in MAINTENANCE], *[f"codex-{item}" for item in PROFILES]):
        link(USER_BIN / name, launcher)
    for name in ("rtk", "uv", "serena", "basic-memory", "bm", "context-mode", "codegraph"):
        source = shutil.which(name, path=launch_env()["PATH"])
        if source and not (USER_BIN / name).exists():
            link(USER_BIN / name, launcher)
    if (BIN / "codex").is_file() and not (USER_BIN / "codex").exists():
        link(USER_BIN / "codex", BIN / "codex")
    if args.zshrc:
        zsh_aliases(args.zshrc)
    print("Installed local tools, Codex profiles, MCP registrations, shared skills and launchers.")
    return 0


def doctor(args):
    rows = []

    def report(status, name, detail):
        rows.append({"status": status, "check": name, "detail": detail})

    def check(name, operation, status="FAIL"):
        try:
            detail = operation()
            report("PASS", name, str(detail))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            report(status, name, str(error).splitlines()[0])

    def codex_config():
        output("codex", "--strict-config", "app-server", "--print-startup-config")
        return "strict startup validation passed"

    config_path = CODEX / "config.toml"
    try:
        config = tomllib.loads(config_path.read_text())
        report("PASS", "Codex TOML", "parsed user configuration")
    except (OSError, ValueError) as error:
        config = {}
        report("FAIL", "Codex TOML", str(error).splitlines()[0])
    env = launch_env()
    report("PASS", "Python", sys.version.split()[0])
    check("Codex", lambda: output("codex", "--version"))
    check("Codex auth", lambda: output("codex", "login", "status") or "login status returned success")
    check("Codex config", codex_config)
    for name in ("node", "npm", "uv", "rtk", "context-mode", "serena", "codegraph", "basic-memory"):
        tool_env = dict(env, SERENA_HOME=str(RUNTIME / "serena"),
                        BASIC_MEMORY_CONFIG_DIR=str(DATA / ".state"))
        resolved = shutil.which(name, path=env["PATH"])
        if not resolved:
            report("FAIL", name, "executable missing")
        else:
            check(name, lambda: f"{resolved} | {output(resolved, '--version', env=tool_env)}")
    catalog_path = CODEX / "models_cache.json"
    catalog = {item["slug"]: item for item in json.loads(catalog_path.read_text()).get("models", [])} if catalog_path.is_file() else {}

    def model_pair(entry):
        model = entry["model"]
        effort = entry["model_reasoning_effort"]
        if catalog and (model not in catalog or effort not in {
                level["effort"] for level in catalog[model]["supported_reasoning_levels"]}):
            raise ValueError(f"{model} / {effort} missing from the local model catalog")
        return f"{model} / {effort}"

    if not catalog:
        report("SKIP", "Model catalog", "no local cache to verify account catalog entries")
    def profile_config(profile):
        json.loads(output("codex", "-p", profile, "mcp", "list", "--json"))
        return model_pair(tomllib.loads((CODEX / f"{profile}.config.toml").read_text()))

    for profile in PROFILES:
        check(f"profile {profile}", lambda: profile_config(profile))
    for role in ROLES:
        check(f"agent {role}", lambda: model_pair(tomllib.loads(
            (CODEX / config["agents"][role]["config_file"]).read_text()))
            if role in config.get("agents", {}) else "missing registration")
        if role not in config.get("agents", {}):
            rows[-1]["status"] = "FAIL"
    agents = config.get("agents", {})
    limits = agents.get("max_concurrent_threads_per_session"), agents.get("max_depth")
    report("PASS" if limits == (2, 1) else "FAIL", "Agent limits", f"concurrency={limits[0]} depth={limits[1]}")

    def list_skills():
        with connect(["codex", "app-server"], cwd=CODEX, env=env) as server:
            server.send("initialize", {"clientInfo": {"name": "ai-harness", "version": "1"}})
            server.send("initialized", request=False)
            result = server.send("skills/list", {"cwds": [str(CODEX)], "forceReload": True})
        found = {item["name"] for project in result["data"] for item in project["skills"]
                 if item.get("enabled", True)}
        if missing := set(SKILLS) - found:
            raise RuntimeError(f"missing discoverable skills: {', '.join(sorted(missing))}")
        return ", ".join(SKILLS)

    check("Codex skill discovery", list_skills)
    check("Skill metadata", lambda: parse_skills() or "required frontmatter present")
    check("Non-interactive shell", lambda: output("zsh", "-dfc", "command codex --version", env=env)
          if shutil.which("zsh") else output("codex", "--version", env=env))
    if args.quick:
        report("SKIP", "MCP connectivity", "quick mode")
    else:
        def handshake(name, entry, cwd):
            with connect([entry["command"], *entry.get("args", [])],
                         cwd=entry.get("cwd", cwd), env=dict(env, **entry.get("env", {}))) as server:
                handshake_result = server.initialize_mcp()
                tools = server.send("tools/list")["tools"]
                if not tools:
                    raise RuntimeError(f"{name} returned no tools")
                return f"{handshake_result['serverInfo']['name']}, {len(tools)} tools"
        with tempfile.TemporaryDirectory(prefix="ai-harness-doctor-") as directory:
            run("git", "-C", directory, "init", "-q")
            Path(directory, "probe.py").write_text("def harness_probe():\n    return 17\n")
            for name in SERVERS:
                entry = config.get("mcp_servers", {}).get(name)
                if not entry or not entry.get("enabled", True):
                    report("FAIL", f"MCP {name}", "registration missing or disabled")
                else:
                    check(f"MCP {name}", lambda: handshake(name, entry, directory))
    bm = config.get("mcp_servers", {}).get("basic-memory")
    if bm:
        def memory_projects():
            listing = output(bm["command"], "project", "list", env=dict(env, **bm.get("env", {})))
            for folder in ("global", "projects/lig", "projects/dotfiles-nomad"):
                if not (DATA / folder).is_dir():
                    raise RuntimeError(f"missing project folder {folder}")
            if not all(name in listing for name in ("global", "lig", "dotfiles-nomad")):
                raise RuntimeError("required project registrations missing")
            return "global, lig, dotfiles-nomad"
        check("Basic Memory projects", memory_projects)
    features = output("codex", "features", "list")
    row = next((line for line in features.splitlines() if line.split()[:1] == ["code_mode"]), None)
    report("SKIP", "Native Code Mode", row or "flag unavailable")
    context_plugin = config.get("plugins", {}).get("context-mode@context-mode", {})
    report("WARN" if context_plugin.get("enabled") else "PASS", "Context Mode integration",
           "plugin and manual registration can conflict" if context_plugin.get("enabled") else "MCP-only")
    hook_file = CODEX / "hooks.json"
    if hook_file.exists():
        def check_hooks():
            content = hook_file.read_text()
            json.loads(content)
            if re.search(r"context-mode|\brtk\b", content):
                raise RuntimeError("RTK or Context Mode hook found. Check for duplicate processing.")
            return "valid JSON, no RTK or Context Mode entries"
        check("Hook configuration", check_hooks, status="WARN")
    else:
        report("PASS", "Hook configuration", "no standalone hooks file")
    index = args.repo.resolve() / ".codegraph"
    if index.is_dir():
        check("CodeGraph index", lambda: output(executable_in_env("codegraph"), "status", args.repo,
                                               env=env))
    else:
        report("SKIP", "CodeGraph index", f"no project index in {args.repo.resolve()}")
    report("PASS" if shutil.which("opencode") else "SKIP", "OpenCode",
           shutil.which("opencode") or "client absent, fragment available")
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"{row['status']:4} {row['check']}: {row['detail']}")
    return int(any(row["status"] == "FAIL" for row in rows))


def executable_in_env(name):
    result = shutil.which(name, path=launch_env()["PATH"])
    if not result:
        raise RuntimeError(f"executable missing: {name}")
    return result


def update(args):
    env = launch_env()
    names = ("uv", "rtk", "context-mode", "codegraph", "serena", "basic-memory")

    def versions():
        return {name: output(executable_in_env(name), "--version",
                             env=dict(env, SERENA_HOME=str(RUNTIME / "serena")))
                for name in names}

    if args.dry_run:
        for name in names:
            print(f"Would check upstream and update managed {name}")
        print("Intel Mac Basic Memory stays on the compatible dependency set.")
        return 0
    before = versions()
    install_tools(update=True)
    after = versions()
    for name in names:
        print(f"{name}: {before[name]} -> {after[name]}")
    return doctor(argparse.Namespace(quick=False, json=False, repo=Path.cwd()))


def main():
    os.environ["PATH"] = launch_env()["PATH"]
    name = os.environ.pop("AI_HARNESS_ENTRY", Path(sys.argv[0]).stem)
    if name in ("rtk", "uv", "serena", "basic-memory", "bm", "context-mode", "codegraph"):
        managed_bin = NPM_BIN if name in ("codegraph", "context-mode") else BIN
        command = shutil.which(name, path=str(managed_bin))
        if not command:
            raise RuntimeError(f"managed executable missing: {name}")
        env = launch_env()
        if name == "serena":
            env.setdefault("SERENA_HOME", str(RUNTIME / "serena"))
            for key, value in uv_env().items():
                if key.startswith("UV_"):
                    env.setdefault(key, value)
        if name in ("basic-memory", "bm"):
            env.setdefault("BASIC_MEMORY_CONFIG_DIR", str(DATA / ".state"))
            env.setdefault("BASIC_MEMORY_CLOUD_MODE", "false")
        if name == "context-mode":
            env.setdefault("CONTEXT_MODE_DATA_DIR", str(RUNTIME / "context-mode"))
        if name == "codegraph":
            env.setdefault("CODEGRAPH_NO_DAEMON", "1")
            env.setdefault("CODEGRAPH_TELEMETRY", "0")
        os.execve(command, [command, *sys.argv[1:]], env)
    if name.startswith("codex-") and name[6:] in PROFILES:
        os.execvpe("codex", ["codex", "--profile", name[6:], *sys.argv[1:]],
                   dict(launch_env(), DOTSH_AGENT=os.environ.get("DOTSH_AGENT", "1")))
    action = name.removeprefix("ai-harness-") if name.startswith("ai-harness-") else None
    argv = sys.argv[1:]
    if action is None and argv and argv[0] in MAINTENANCE:
        action, argv = argv[0], argv[1:]
    if action == "benchmark":
        os.execve(sys.executable, [sys.executable, str(ROOT / "benchmark.py"), *argv], launch_env())
    parser = argparse.ArgumentParser(prog=f"ai-harness-{action}" if action else name, description=__doc__)
    if action == "install":
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--bootstrap", action="store_true", help=argparse.SUPPRESS)
        parser.add_argument("--use-installed", action="store_true", help="skip all dependency installation")
        parser.add_argument("--zshrc", type=Path, help="update aliases in this existing Zsh configuration")
        return install(parser.parse_args(argv))
    if action == "update":
        parser.add_argument("--dry-run", action="store_true")
        return update(parser.parse_args(argv))
    if action == "doctor":
        parser.add_argument("--json", action="store_true")
        parser.add_argument("--quick", action="store_true", help="skip MCP handshakes")
        parser.add_argument("--repo", type=Path, default=Path.cwd(), help="repository to check for a CodeGraph index")
        return doctor(parser.parse_args(argv))
    parser.add_argument("action", choices=MAINTENANCE)
    parser.parse_args(argv)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
