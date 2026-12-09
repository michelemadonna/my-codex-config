"""Local functional checks. Supply an existing public Python checkout for Serena."""
import argparse
import json
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

from harness import DATA, commands, executable_in_env, launch_env, output, run
from protocol import connect


def expect(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def as_text(result):
    return "\n".join(item.get("text", "") for item in result.get("content", []))


def local_server(name, cwd, extra=None):
    command, env = commands()[name]
    return connect(command, cwd=cwd, env=dict(launch_env(), **(env | (extra or {}))))


def context_mode(root):
    logfile = root / "build.log"
    rows = [f"[build] Step {i}: compiling fixture dependency with standard options"
            for i in range(9000)]
    rows[247] = rows[4041] = "[build] ERROR HARNESSSIGNATURE"
    logfile.write_text("\n".join(rows) + "\n")
    with local_server("context-mode", root, {"CONTEXT_MODE_DATA_DIR": str(root / "ctx-data")}) as mcp:
        mcp.initialize_mcp()
        indexed = as_text(mcp.tool("ctx_index", {"path": str(logfile), "source": "harness-smoke"}))
        found = as_text(mcp.tool("ctx_search", {"queries": ["HARNESSSIGNATURE"],
                                                "source": "harness-smoke", "scope": "session"}))
    count = int(output("rg", "-c", "HARNESSSIGNATURE", logfile))
    expect(count == found.count("ERROR HARNESSSIGNATURE"), "Context Mode result count differs from rg")
    expect(len(indexed.encode()) + len(found.encode()) < logfile.stat().st_size / 10,
           "Context Mode returned too much of the original log")
    return f"{count} matches, {logfile.stat().st_size} input bytes, {len(indexed.encode()) + len(found.encode())} response bytes"


def graph(root):
    repo = root / "graph"
    repo.mkdir()
    run("git", "-C", repo, "init", "-q")
    (repo / ".git/info/exclude").write_text(".codegraph/\n")
    source = repo / "fixture.py"
    source.write_text("def calculate_seed():\n    return 17\n\n"
                      "def first_caller():\n    return calculate_seed()\n")
    tool = executable_in_env("codegraph")
    env = dict(launch_env(), CODEGRAPH_NO_DAEMON="1", CODEGRAPH_TELEMETRY="0")
    output(tool, "init", "--help", env=env)
    output(tool, "init", repo, cwd=repo, env=env)
    expect(output("git", "-C", repo, "check-ignore", ".codegraph/foo"), "index should be ignored")
    caller = output(tool, "callers", "calculate_seed", cwd=repo, env=env)
    callee = output(tool, "callees", "first_caller", cwd=repo, env=env)
    impact = output(tool, "impact", "calculate_seed", cwd=repo, env=env)
    expect("first_caller" in caller and "calculate_seed" in callee and "first_caller" in impact,
           "CodeGraph call path or impact differs from source")
    with source.open("a") as handle:
        handle.write("\ndef added_caller():\n    return calculate_seed()\n")
    output(tool, "sync", repo, cwd=repo, env=env)
    expect("added_caller" in output(tool, "callers", "calculate_seed", cwd=repo, env=env),
           "CodeGraph index did not refresh")
    with local_server("codegraph", repo) as mcp:
        mcp.initialize_mcp()
        result = as_text(mcp.tool("codegraph_explore",
                                  {"query": "calculate_seed", "projectPath": str(repo)}))
        expect("calculate_seed" in result and "added_caller" in result, "unexpected CodeGraph MCP result")
    return "caller, callee, impact, incremental sync and MCP query"


def semantic(root, source_repo):
    repo = root / "serena"
    output("git", "clone", "--quiet", "--shared", source_repo, repo)
    name = "merge_dicts"
    target = "tinygrad/helpers.py"
    rg = output("rg", "-n", "^def getenv\\(", repo / target)
    expect(rg, "tinygrad helper fixture changed")
    with local_server("serena", repo) as mcp:
        mcp.initialize_mcp()
        instructions = as_text(mcp.tool("initial_instructions", {}))
        session = re.search(r"Your Serena session id is `([^`]+)`", instructions).group(1)
        activation = mcp.tool("activate_project", {"project": str(repo), "session": session}, timeout=60)
        expect("activated" in as_text(activation).lower(), "Serena did not activate the repository")
        definition = as_text(mcp.tool("serena_repl", {"session": session, "code":
            f"s.lsp.find_symbol({name!r}, relative_path={target!r}, include_body=True)"}, timeout=60))
        references = as_text(mcp.tool("serena_repl", {"session": session, "code":
            f"s.lsp.find_referencing_symbols({name!r}, relative_path={target!r})"}, timeout=70))
    expect(f"def {name}(" in definition and target in definition, "Serena definition does not match source")
    expected_caller = "tinygrad/engine/jit.py"
    expect(expected_caller in references and output("rg", "-n", r"\bmerge_dicts\(", repo / expected_caller),
           "Serena references do not match the known caller in source")
    return f"tinygrad {output('git', '-C', repo, 'rev-parse', '--short', 'HEAD')}: {target}:{rg.split(':')[0]} and references"


def memory(root, live_codex=False):
    suffix = uuid.uuid4().hex[:12]
    identifier = f"harness-ephemeral-smoke-{suffix}.md"
    marker = f"durable-round-trip-{suffix}"
    folder = DATA / "global"
    written = False
    try:
        with local_server("basic-memory", root) as first:
            first.initialize_mcp()
            result = first.tool("bm_write", {"identifier": identifier, "content": marker,
                                           "project": "global", "overwrite": False})
            written = True
            expect(not result.get("isError"), "Basic Memory rejected note creation")
        paths = list(folder.rglob(f"*{suffix}*.md"))
        expect(len(paths) == 1 and marker in paths[0].read_text(), "Markdown note missing from storage")
        relative = paths[0].relative_to(folder).as_posix()
        with local_server("basic-memory", root) as second:
            second.initialize_mcp()
            read = as_text(second.tool("bm_read", {"identifier": relative, "project": "global"}))
            other = second.send("tools/call", {"name": "bm_read",
                "arguments": {"identifier": relative, "project": "lig"}})
            expect(marker in read and marker not in as_text(other), "Basic Memory project isolation failed")
        if live_codex:
            command, env = commands()["basic-memory"]
            server = {"command": command[0], "args": command[1:], "env": env,
                      "enabled_tools": ["bm_read"]}
            from benchmark import quote_toml
            from harness import RUNTIME
            reports = RUNTIME / "validation"
            reports.mkdir(parents=True, exist_ok=True)
            run("git", "-C", root, "init", "-q")
            prompt = (f"Using the Basic Memory MCP server, call bm_read once for identifier {relative!r} "
                      "in project global. Reply with the one-line note body.")
            for label, flags in (("normal", []), ("code-mode", ["--enable", "code_mode"])):
                args = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--json",
                        "-C", str(root), "-m", "gpt-6-luna", "-c", 'model_reasoning_effort="medium"',
                        "-c", f'mcp_servers.basic-memory={quote_toml(server)}', *flags, prompt]
                result = subprocess.run(args, text=True, capture_output=True, timeout=100)
                (reports / f"memory-{label}.jsonl").write_text(result.stdout)
                (reports / f"memory-{label}.stderr").write_text(result.stderr)
                events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
                messages = [event.get("item", {}) for event in events if event.get("type") == "item.completed"]
                answered = any(msg.get("type") == "agent_message" and marker in msg.get("text", "")
                               for msg in messages)
                expect(result.returncode == 0 and answered, f"Codex {label} could not retrieve the temporary note")

    finally:
        if written:
            with local_server("basic-memory", root) as cleanup:
                cleanup.initialize_mcp()
                cleanup.tool("bm_delete", {"identifier": identifier, "project": "global"})
    expect(not list(folder.rglob(f"*{suffix}*.md")), "temporary Basic Memory note was not removed")
    return ("MCP write, separate MCP process read, Markdown, isolation and cleanup"
            + (", plus Codex MCP and Code Mode retrieval" if live_codex else ""))


def rtk(root):
    repo = root / "rtk"
    repo.mkdir()
    run("git", "-C", repo, "init", "-q")
    for number in range(60):
        (repo / f"source{number}.txt").write_text(f"{number}\n")
    tool = executable_in_env("rtk")
    env = dict(launch_env(), RTK_DB_PATH=str(root / "rtk-stats.db"))
    raw = output("git", "status", cwd=repo, env=env)
    reduced = output(tool, "git", "status", cwd=repo, env=env)
    expect(len(reduced.encode()) < len(raw.encode()), "RTK did not compress the selected command")
    stats = json.loads(output(tool, "gain", "--format", "json", cwd=repo, env=env))
    expect(stats, "RTK gain did not produce JSON statistics")
    broken = subprocess.run(["git", "rev-parse", "--verify", "missing_harness_revision"],
                            cwd=repo, capture_output=True, text=True)
    expect(broken.returncode and "fatal:" in broken.stderr, "native diagnostic fallback failed")
    return f"{len(raw.encode())} → {len(reduced.encode())} output bytes, native fatal diagnostic and RTK gain"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tinygrad", type=Path)
    parser.add_argument("--memory", action="store_true", help="write and remove a temporary note in global")
    parser.add_argument("--live-codex", action="store_true", help="compare two live subscription sessions")
    parser.add_argument("--only", choices=("rtk", "context-mode", "codegraph", "serena", "basic-memory"))
    args = parser.parse_args()
    checks = {"rtk": rtk, "context-mode": context_mode, "codegraph": graph}
    if args.tinygrad:
        checks["serena"] = lambda root: semantic(root, args.tinygrad.resolve())
    if args.memory:
        checks["basic-memory"] = lambda root: memory(root, args.live_codex)
    if args.only:
        checks = {args.only: checks[args.only]}
    failures = 0
    with tempfile.TemporaryDirectory(prefix="ai-harness-smoke-") as directory:
        for name, check in checks.items():
            try:
                print(f"PASS {name}: {check(Path(directory))}", flush=True)
            except Exception as error:
                failures += 1
                print(f"FAIL {name}: {error}", flush=True)
    raise SystemExit(bool(failures))
