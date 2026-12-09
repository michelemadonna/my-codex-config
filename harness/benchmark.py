#!/usr/bin/env python3
"""Run independent, revision-pinned Codex comparisons and retain raw events."""

import argparse
import csv
from datetime import datetime, timedelta, timezone
import itertools
import json
import os
import shlex
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib


COMPONENTS = ("rtk", "context-mode", "serena", "codegraph", "basic-memory", "code-mode", "superpowers")
WORKLOADS = {
    "search": "Identify where the main entry point is implemented. Cite the source file and explain how you found it.",
    "architecture": "Explain the architecture of this repository and the main cross-file call paths. Cite relevant source files.",
    "implementation": "Choose a small, useful implementation improvement spanning at least two source files. Implement it and run focused checks. Explain the behavior change and verification.",
    "debugging": "Find a concrete correctness defect in this repository, trace its cause, and propose a minimal fix with evidence. If none is established, explain what you checked.",
    "large-log": "Analyze the log at .benchmark-input/build.log. Identify the first meaningful failure, its context, and supporting line numbers.",
    "memory": "Retrieve previously established knowledge relevant to this repository from the available shared memory. Cite the relevant notes and distinguish retrieved facts from unverified assumptions. Report if no relevant knowledge is available.",
}


def shell(command, **kwargs):
    return subprocess.run(command, check=True, text=True, **kwargs)


def quote_toml(value):
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(quote_toml(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{json.dumps(k)} = {quote_toml(v)}" for k, v in value.items()) + " }"
    raise ValueError(f"Unsupported config value type {type(value).__name__}")


def configurations(mode):
    yield "baseline", ()
    for i, component in enumerate(COMPONENTS):
        yield component, COMPONENTS[: i + 1] if mode == "cumulative" else (component,)


def usage_from(events):
    # turn.completed is the CLI's observed root aggregate. Other events are kept
    # verbatim because their accounting relationship to that aggregate can vary.
    root = [event.get("usage", {}) for event in events if event.get("type") == "turn.completed"]
    totals = {}
    for key in ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens"):
        fields = ("reasoning_output_tokens", "reasoning_tokens") if key == "reasoning_tokens" else (key,)
        values = []
        for usage in root:
            data = next((usage[field] for field in fields if isinstance(usage.get(field), int)), None)
            if data is not None:
                values.append(data)
        totals[key] = sum(values) if values else None
    if totals["input_tokens"] is not None and totals["cached_input_tokens"] is not None:
        totals["uncached_input_tokens"] = totals["input_tokens"] - totals["cached_input_tokens"]
    else:
        totals["uncached_input_tokens"] = None
    return totals


def read_events(path):
    events, malformed = [], 0
    for line in path.read_text(errors="replace").splitlines():
        try:
            event = json.loads(line)
            if isinstance(event, dict):
                events.append(event)
        except json.JSONDecodeError:
            malformed += 1
    return events, malformed


def summarize(events):
    items = [e.get("item", {}) for e in events if e.get("type") == "item.completed"]
    # Counts reflect only event types explicitly emitted by the CLI.
    tool_types = {"command_execution", "mcp_tool_call", "web_search"}
    tool_calls = sum(item.get("type") in tool_types for item in items)
    errors = sum(e.get("type") in ("error", "turn.failed") for e in events)
    delegates = sum(item.get("type") == "collab_tool_call" and item.get("tool") in ("spawn_agent", "spawn_agents") for item in items)
    return {
        **usage_from(events),
        "tool_calls_observed": tool_calls,
        "delegations_observed": delegates,
        "errors_observed": errors,
        "retry_count": None,
        "subagent_usage": None,
        "correctness": "not assessed",
    }


def remove_workspace_trust(config, checkout):
    """Remove only a trust-only stanza for this disposable checkout."""
    if not config.is_file():
        return
    from harness import atomic
    original = config.read_text()
    table = "[projects." + json.dumps(str(checkout.resolve()), ensure_ascii=False) + "]"
    pattern = r"(?m)^" + re.escape(table) + r'\ntrust_level = "trusted"\n(?:\n|$)'
    cleaned = re.sub(pattern, "", original, count=1)
    if cleaned != original:
        tomllib.loads(cleaned)
        atomic(config, cleaned.encode())


def persisted_subagents(events, codex_home, started_at):
    """Read only final accounting and identity from this run's child rollouts."""
    thread = next((event.get("thread_id") for event in events
                   if event.get("type") == "thread.started"), None)
    if not thread:
        return None
    now = datetime.now(timezone.utc)
    dates = {date.strftime("%Y/%m/%d") for date in (now, now - timedelta(days=1), now + timedelta(days=1))}
    found = []
    for date in dates:
        for path in (codex_home / "sessions" / date).glob("rollout-*.jsonl"):
            try:
                if path.stat().st_mtime < started_at:
                    continue
                with path.open() as handle:
                    meta = json.loads(next(handle))["payload"]
                    source = meta.get("source")
                    if not isinstance(source, dict):
                        continue
                    spawn = source.get("subagent", {}).get("thread_spawn", {})
                    if spawn.get("parent_thread_id") != thread:
                        continue
                    row = {"thread_id": meta.get("id"), "role": spawn.get("agent_role"), "usage": None}
                    for line in handle:
                        event = json.loads(line)
                        payload = event.get("payload", {})
                        if event.get("type") == "turn_context":
                            row.update(model=payload.get("model"), effort=payload.get("effort"))
                        if event.get("type") == "event_msg" and payload.get("type") == "token_count":
                            total = (payload.get("info") or {}).get("total_token_usage")
                            if isinstance(total, dict):
                                row["usage"] = {key: value for key, value in total.items()
                                                if isinstance(value, int)}
                    found.append(row)
            except (OSError, ValueError, KeyError, StopIteration):
                continue
    return found or None


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True, type=Path, help="Git repository to clone locally for each run")
    p.add_argument("--revision", default="HEAD", help="Git revision pinned before the first run")
    p.add_argument("--mode", choices=("cumulative", "isolated"), default="cumulative")
    p.add_argument("--stages", default="baseline", help="Comma-separated baseline or component stages, or all")
    p.add_argument("--workloads", default="search", help="Comma-separated workload names, or all")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--model", default="gpt-6.1-terra")
    p.add_argument("--effort", default="high")
    p.add_argument("--codex", default="codex", help="Codex executable")
    p.add_argument("--config", type=Path, default=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "config.toml")
    p.add_argument("--log-file", type=Path, help="Fixed large-log input copied into every checkout")
    p.add_argument("--prompt-file", type=Path, help="override the prompt for a single selected workload")
    p.add_argument("--check-command", help="optional correctness command, run directly without a shell")
    p.add_argument("--output", type=Path, default=Path("benchmark-results"))
    p.add_argument("--dry-run", action="store_true", help="Print the run matrix without running Codex")
    p.add_argument("--allow-delegation", action="store_true",
                   help="use fresh persisted Codex sessions so subagents can start")
    p.add_argument("--confirm-large", action="store_true", help="Explicitly authorize more than six Codex runs")
    return p


def selection(value, choices, label):
    values = list(choices) if value == "all" else value.split(",")
    invalid = set(values) - set(choices)
    if invalid:
        raise ValueError(f"Unknown {label}: {', '.join(sorted(invalid))}")
    if len(set(values)) != len(values):
        raise ValueError(f"Duplicate {label}")
    return values


def stage_problem(components, servers, log_file, workload):
    for component in components:
        if component in ("context-mode", "serena", "codegraph", "basic-memory"):
            server = servers.get(component)
            if not isinstance(server, dict) or server.get("enabled", True) is False:
                return f"MCP server {component} is missing or disabled"
        if component == "rtk" and not shutil.which("rtk"):
            return "rtk is not in PATH"
        if component == "superpowers" and not (Path(__file__).resolve().parent / "skills/verification-before-completion/SKILL.md").is_file():
            return "verification-before-completion skill is not installed"
    if workload == "large-log" and (not log_file or not log_file.is_file()):
        return "provide --log-file for the large-log workload"
    return None


def run():
    args = parser().parse_args()
    if args.repeat < 1:
        raise ValueError("--repeat must be positive")
    repo = args.repo.resolve()
    revision = shell(["git", "-C", str(repo), "rev-parse", "--verify", f"{args.revision}^{{commit}}"], capture_output=True).stdout.strip()
    configs = dict(configurations(args.mode))
    stages = selection(args.stages, configs, "stage")
    workloads = selection(args.workloads, WORKLOADS, "workload")
    if args.prompt_file and len(workloads) != 1:
        raise ValueError("--prompt-file requires one selected workload")
    prompt_override = args.prompt_file.read_text() if args.prompt_file else None
    correctness_check = shlex.split(args.check_command) if args.check_command else None
    matrix = list(itertools.product(stages, workloads, range(1, args.repeat + 1)))
    if len(matrix) > 6 and not (args.confirm_large or args.dry_run):
        raise ValueError(f"{len(matrix)} runs requested. Pass --confirm-large to authorize subscription usage")
    config = tomllib.loads(args.config.read_text()) if args.config.is_file() else {}
    servers = config.get("mcp_servers", {})
    plans = []
    for stage, workload, repeat in matrix:
        components = configs[stage]
        plans.append({"stage": stage, "components": list(components), "workload": workload, "repeat": repeat,
                      "revision": revision, "model": args.model, "effort": args.effort,
                      "delegation_enabled": args.allow_delegation,
                      "skip_reason": stage_problem(components, servers, args.log_file, workload)})
    if args.dry_run:
        print(json.dumps(plans, indent=2))
        return 0
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("use an empty output directory to preserve previous reports")
    args.output.mkdir(parents=True, exist_ok=True)
    reports = []
    for index, plan in enumerate(plans, 1):
        result = dict(plan)
        if plan["skip_reason"]:
            result["status"] = "skipped"
            reports.append(result)
            continue
        label = f"{index:03d}-{plan['stage']}-{plan['workload']}-{plan['repeat']}"
        with tempfile.TemporaryDirectory(prefix="codex-benchmark-") as temp:
            checkout = Path(temp) / "repo"
            shell(["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", str(repo), str(checkout)], capture_output=True)
            shell(["git", "-C", str(checkout), "checkout", "--quiet", "--detach", revision], capture_output=True)
            env = dict(os.environ, RTK_DB_PATH=str(Path(temp) / "rtk-stats.db"),
                       CODEGRAPH_NO_DAEMON="1", CODEGRAPH_TELEMETRY="0")
            if "codegraph" in plan["components"]:
                start_setup = time.monotonic()
                graph = subprocess.run(["codegraph", "init"], cwd=checkout, env=env,
                                       capture_output=True, text=True)
                result["index_setup_seconds"] = round(time.monotonic() - start_setup, 3)
                if graph.returncode:
                    result.update(status="failed", exit_code=graph.returncode,
                                  launch_error="CodeGraph index preparation failed")
                    (args.output / f"{label}.index-stderr").write_text(graph.stderr)
                    reports.append(result)
                    continue
                with (checkout / ".git/info/exclude").open("a") as exclude:
                    exclude.write("\n.codegraph/\n")
            if plan["workload"] == "large-log":
                log_target = checkout / ".benchmark-input/build.log"
                log_target.parent.mkdir()
                shutil.copyfile(args.log_file, log_target)
            # Keep the task prompt identical. Put stage-specific instructions on the
            # CLI config layer so checkout trust settings cannot hide them.
            available = ", ".join(plan["components"]) or "none"
            instructions = (f"Optional benchmark components available: {available}. "
                            "Use only the optional components listed here. ")
            if "rtk" in plan["components"]:
                instructions += "Run supported verbose shell commands through the rtk executable. "
            if "superpowers" in plan["components"]:
                skill = Path(__file__).resolve().parent / "skills/verification-before-completion/SKILL.md"
                instructions += "\nApply this verification skill:\n" + skill.read_text()
            trust = {str(checkout.resolve()): {"trust_level": "untrusted"}}
            command = [args.codex, "exec", "--json", "--ignore-user-config", "--color", "never",
                       "--sandbox", "workspace-write", "-m", args.model, "-c", f"model_reasoning_effort={quote_toml(args.effort)}",
                       "-c", f"developer_instructions={quote_toml(instructions)}",
                       "-c", f"projects={quote_toml(trust)}"]
            if args.allow_delegation:
                command.extend(["-c", "agents.enabled=true", "-c", "agents.max_depth=1",
                                "-c", "agents.max_concurrent_threads_per_session=2"])
            else:
                command.extend(["--ephemeral", "-c", "agents.enabled=false"])
            for name in ("context-mode", "serena", "codegraph", "basic-memory"):
                if name in plan["components"]:
                    settings = dict(servers[name])
                    if name == "context-mode":
                        settings["env"] = dict(settings.get("env", {}), CONTEXT_MODE_DATA_DIR=str(Path(temp) / "ctx"))
                    if name == "basic-memory":
                        settings["enabled_tools"] = ["bm_context", "bm_find", "bm_list", "bm_read", "bm_search"]
                    command.extend(["-c", f"mcp_servers.{name}={quote_toml(settings)}"])
            if "code-mode" in plan["components"]:
                command.extend(["--enable", "code_mode"])
            command.append(prompt_override if prompt_override is not None else WORKLOADS[plan["workload"]])
            event_path = args.output.resolve() / f"{label}.jsonl"
            error_path = args.output.resolve() / f"{label}.stderr"
            start = time.monotonic()
            started_at = time.time()
            try:
                with event_path.open("w") as stdout, error_path.open("w") as stderr:
                    try:
                        proc = subprocess.run(command, cwd=checkout, stdout=stdout, stderr=stderr,
                                              text=True, env=env, timeout=900)
                        result["exit_code"] = proc.returncode
                    except (OSError, subprocess.TimeoutExpired) as exc:
                        stderr.write(str(exc) + "\n")
                        result["exit_code"] = None
                        result["launch_error"] = str(exc)
            finally:
                codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
                remove_workspace_trust(codex_home / "config.toml", checkout)
            result["duration_seconds"] = round(time.monotonic() - start, 3)
            events, malformed = read_events(event_path)
            result.update(summarize(events))
            if args.allow_delegation:
                codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
                children = persisted_subagents(events, codex_home, started_at)
                if children:
                    result["subagent_usage"] = children
                    result["delegations_observed"] = max(result["delegations_observed"], len(children))
            result["malformed_event_lines"] = malformed
            result["events_file"] = event_path.name
            result["stderr_file"] = error_path.name
            result["status"] = "completed" if result["exit_code"] == 0 else "failed"
            if correctness_check and result["status"] == "completed":
                check_path = args.output.resolve() / f"{label}.check"
                with check_path.open("w") as log:
                    try:
                        actual = subprocess.run(correctness_check, cwd=checkout, env=env,
                                                stdout=log, stderr=subprocess.STDOUT, timeout=120)
                        result["correctness"] = "passed" if actual.returncode == 0 else "failed"
                    except (OSError, subprocess.TimeoutExpired) as error:
                        log.write(str(error) + "\n")
                        result["correctness"] = "check_error"
                result["check_file"] = check_path.name
            if plan["workload"] == "implementation":
                diff_path = args.output.resolve() / f"{label}.diff"
                diff = shell(["git", "-C", str(checkout), "diff", "--binary", "--", ".", ":(exclude).benchmark-input"], capture_output=True)
                diff_path.write_text(diff.stdout)
                result["diff_file"] = diff_path.name
                untracked = shell(["git", "-C", str(checkout), "ls-files", "--others", "--exclude-standard", "-z"], capture_output=True)
                paths = [name for name in untracked.stdout.split("\0") if name]
                result["untracked_paths"] = paths
                if paths:
                    archive_path = args.output.resolve() / f"{label}-untracked.tar"
                    with tarfile.open(archive_path, "w") as archive:
                        for name in paths:
                            archive.add(checkout / name, arcname=name, recursive=False)
                    result["untracked_archive"] = archive_path.name
        reports.append(result)
        print(f"{label}: {result['status']}", file=sys.stderr)
    output = args.output.resolve()
    (output / "report.json").write_text(json.dumps({"schema_version": 1, "runs": reports}, indent=2) + "\n")
    fields = sorted({key for row in reports for key in row})
    with (output / "report.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in reports:
            writer.writerow({key: json.dumps(value) if isinstance(value, (dict, list)) else value for key, value in row.items()})
    print(f"Reports: {output / 'report.json'} and {output / 'report.csv'}")
    return int(any(row["status"] == "failed" or row.get("correctness") in ("failed", "check_error")
                   for row in reports))


if __name__ == "__main__":
    try:
        sys.exit(run())
    except (ValueError, OSError, subprocess.CalledProcessError, tomllib.TOMLDecodeError) as error:
        print(f"benchmark: {error}", file=sys.stderr)
        sys.exit(2)
