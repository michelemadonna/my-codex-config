#!/usr/bin/env python3
"""Report local Codex usage from rollout JSONL and read-only state SQLite."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sqlite3

UTC = timezone.utc
UNKNOWN = "unknown"
FIELDS = (
    "input_tokens", "cached_input_tokens", "cache_write_input_tokens",
    "output_tokens", "reasoning_output_tokens", "total_tokens",
)
UUID_AT_END = re.compile(r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$", re.I)
RELEVANT = ("session_meta", "turn_context", "thread_settings_applied",
            "token_count", "token_usage_record")


def obj(value):
    return value if isinstance(value, dict) else {}


def label(*values):
    return next((v.strip() for v in values if isinstance(v, str) and v.strip()), None)


def timestamp(value):
    """Treat timestamps without an offset as system-local wall time."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return value.astimezone(UTC)
    raise ValueError("expected an ISO 8601 timestamp")


def db_timestamp(row, column):
    millis = row.get(column + "_ms")
    value = millis / 1000 if type(millis) is int else row.get(column)
    if type(value) in (int, float):
        try:
            return datetime.fromtimestamp(value, UTC)
        except (ValueError, OverflowError, OSError):
            pass
    return None


def select_columns(db, table, required, optional=()):
    columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
    if not set(required) <= columns:
        return None
    joined = ", ".join((*required, *(name for name in optional if name in columns)))
    return db.execute(f"SELECT {joined} FROM {table}")


def read_state(home, diagnostics):
    def version(path):
        match = re.fullmatch(r"state_(\d+)", path.stem)
        return (int(match[1]) if match else -1, path.name)

    threads, parents, used = {}, {}, []
    databases = sorted(home.glob("state_*.sqlite"), key=version, reverse=True)
    if not databases:
        diagnostics["state_databases_missing"] += 1
    for path in databases:
        try:
            with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True,
                                         timeout=2)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA query_only = ON")
                rows = select_columns(db, "threads", ("id",), (
                    "rollout_path", "created_at", "created_at_ms",
                    "updated_at", "updated_at_ms", "source",
                    "model", "reasoning_effort", "agent_role",
                ))
                if rows is None:
                    diagnostics["threads_table_missing"] += 1
                else:
                    for row in rows:
                        threads.setdefault(row["id"], dict(row))
                edges = select_columns(db, "thread_spawn_edges",
                                       ("child_thread_id", "parent_thread_id"))
                if edges is None:
                    diagnostics["spawn_edges_table_missing"] += 1
                else:
                    for edge in edges:
                        if edge["child_thread_id"] and edge["parent_thread_id"]:
                            parents.setdefault(edge["child_thread_id"], edge["parent_thread_id"])
                used.append(path.name)
        except (sqlite3.Error, OSError):
            diagnostics["state_databases_unreadable"] += 1
    return threads, parents, used


def read_rollout(path, diagnostics):
    records = []
    try:
        with path.open(encoding="utf-8-sig", errors="replace") as stream:
            for line in stream:
                try:
                    record = obj(json.loads(line))
                except (ValueError, RecursionError):
                    diagnostics["invalid_jsonl_lines"] += 1
                    continue
                kind, payload = record.get("type"), obj(record.get("payload"))
                if kind == "event_msg":
                    kind = payload.get("type")
                if kind not in RELEVANT:
                    continue
                try:
                    moment = timestamp(record.get("timestamp"))
                except (ValueError, OverflowError, OSError):
                    diagnostics["invalid_event_timestamps"] += 1
                    moment = None
                records.append((kind, moment, payload))
    except OSError:
        diagnostics["rollouts_unreadable"] += 1
    return records


def session_id(records, path, by_filename, diagnostics):
    # A fork can contain many session_meta rows. The leading ID is the
    # rollout's thread ID. session_id can be shared with another thread.
    first_meta = next((p for kind, _, p in records if kind == "session_meta"), {})
    match = UUID_AT_END.search(path.stem)
    sid = label(first_meta.get("id"), by_filename.get(path.name),
                match[1] if match else None, first_meta.get("session_id"))
    if sid is None:
        diagnostics["rollouts_without_thread_id"] += 1
        return str(path)
    return sid


def load_rollouts(home, threads, diagnostics):
    names = defaultdict(set)
    for sid, row in threads.items():
        path = row.get("rollout_path")
        if isinstance(path, str) and path:
            names[path.replace("\\", "/").rsplit("/", 1)[-1]].add(sid)
    by_filename = {name: next(iter(ids)) for name, ids in names.items() if len(ids) == 1}
    selected = {}
    for folder in ("sessions", "archived_sessions"):
        directory = home / folder
        if not directory.is_dir():
            diagnostics[f"{folder}_directory_missing"] += 1
        for path in sorted(directory.rglob("*.jsonl")):
            if not path.is_file():
                continue
            diagnostics["rollouts_scanned"] += 1
            records = read_rollout(path, diagnostics)
            sid = session_id(records, path, by_filename, diagnostics)
            # Favor the most complete history. On a tie favor the newer tail,
            # then the active copy (sessions is scanned first).
            signature = [(k, t, p.get("info") if k == "token_count" else p)
                         for k, t, p in records
                         if (k == "token_count" and p.get("info")) or k == "token_usage_record"]
            last = max((t for _, t, _ in records if t), default=datetime.min.replace(tzinfo=UTC))
            rank = (len(signature), last, len(records))
            if sid in selected:
                diagnostics["duplicate_rollouts"] += 1
                previous_rank, _, previous_signature = selected[sid]
                overlap = min(len(signature), len(previous_signature))
                if signature[:overlap] != previous_signature[:overlap]:
                    diagnostics["divergent_duplicate_rollouts"] += 1
                if rank <= previous_rank:
                    continue
            selected[sid] = (rank, records, signature)
    return {sid: value[1] for sid, value in selected.items()}


def source_details(value):
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
        except (ValueError, RecursionError):
            return value, {}
        value = decoded
    subagent = obj(value).get("subagent")
    if subagent is not None:
        return "subagent", obj(obj(subagent).get("thread_spawn"))
    return None, {}


def session_details(rollouts, threads, parents, diagnostics):
    details = {}
    for sid in threads.keys() | rollouts.keys() | parents.keys():
        records = rollouts.get(sid, ())
        first = next(((moment, p) for kind, moment, p in records if kind == "session_meta"),
                     (None, {}))
        first_time, meta = first
        row = threads.get(sid, {})
        source, spawn = source_details(meta.get("source") or row.get("source"))
        parent = label(spawn.get("parent_thread_id"), meta.get("parent_thread_id"))
        if parent:
            if sid in parents and parents[sid] != parent:
                diagnostics["conflicting_parent_ids"] += 1
            parents.setdefault(sid, parent)
        role = label(meta.get("agent_role"), spawn.get("agent_role"), row.get("agent_role"))
        try:
            created = timestamp(meta.get("timestamp"))
        except (ValueError, OverflowError, OSError):
            created = db_timestamp(row, "created_at") or first_time
        is_child = sid in parents or source == "subagent" or bool(role and role != "main")
        kind = "child" if is_child else "root" if source or meta or row else UNKNOWN
        forked = bool(meta.get("forked_from_id"))
        copied = any(k == "session_meta" and p.get("id") not in (sid, None)
                     for k, _, p in records)
        details[sid] = {
            "kind": kind, "agent": (role or UNKNOWN) if kind != "root" else "main",
            "created": created, "inherited": forked or copied,
            "model": label(meta.get("model"), row.get("model")),
            "effort": label(meta.get("effort"), meta.get("reasoning_effort"),
                            row.get("reasoning_effort")),
        }
    return details


def usage(value):
    raw = obj(value)
    result = {key: raw[key] for key in FIELDS
              if type(raw.get(key)) is int and raw[key] >= 0}
    if "total_tokens" not in result and {"input_tokens", "output_tokens"} <= result.keys():
        result["total_tokens"] = result["input_tokens"] + result["output_tokens"]
    return result if "total_tokens" in result else {}


def difference(current, previous):
    return {key: current[key] - previous[key] for key in current.keys() & previous.keys()}


def equal_usage(left, right):
    return ("total_tokens" in left and "total_tokens" in right
            and all(left[key] == right[key] for key in left.keys() & right.keys()))


def usage_events(sid, records, detail, start, end, diagnostics, quotas):
    previous = None
    pending = Counter()
    pending_direct = False
    seen_responses = set()
    inherited = detail["inherited"]
    local = not inherited
    own_turns = {
        p.get("turn_id") for kind, _, p in records
        if kind == "token_usage_record" and p.get("thread_id") == sid
        and isinstance(p.get("turn_id"), str)
    }
    first_local_counter = True
    previous_last_only = {}
    model, effort = None, None
    observed = False
    for kind, moment, payload in records:
        in_window = moment is not None and start <= moment <= end
        if (kind == "thread_settings_applied" and payload.get("thread_id") == sid
                or kind == "turn_context" and label(payload.get("turn_id")) in own_turns):
            if not local:
                model, effort = None, None
            local = True
        if kind in ("turn_context", "thread_settings_applied"):
            if local and payload.get("thread_id") in (None, sid):
                model = label(payload.get("model"), model)
                effort = label(payload.get("effort"), payload.get("reasoning_effort"), effort)
        if kind == "token_usage_record":
            owner = payload.get("thread_id")
            if (owner and owner != sid) or (not local and owner != sid):
                if in_window:
                    diagnostics["inherited_usage_records_ignored"] += 1
                continue
            explicit = usage(payload.get("usage"))
            if not explicit:
                if in_window:
                    diagnostics["invalid_usage_records"] += 1
                continue
            local = True
            response = label(payload.get("response_id"))
            if response and response in seen_responses:
                if in_window:
                    diagnostics["duplicate_response_records"] += 1
                continue
            if response:
                seen_responses.add(response)
            pending.update(explicit)
            pending_direct = True
            observed |= in_window
            if in_window and explicit["total_tokens"] > 0:
                yield (explicit, label(payload.get("model"), model, detail["model"]),
                       label(payload.get("reasoning_effort"), payload.get("effort"),
                             effort, detail["effort"]))
            continue
        if kind != "token_count":
            continue

        limits = obj(payload.get("rate_limits"))
        if in_window and local and limits:
            quotas.add(moment, limits)
        info = obj(payload.get("info"))
        total = usage(info.get("total_token_usage"))
        last = usage(info.get("last_token_usage"))
        if not local:
            if total:
                previous = total
            if in_window and (total or last):
                diagnostics["inherited_or_unattributed_counts_ignored"] += 1
            continue
        if not (total or last):
            if in_window and not limits:
                diagnostics["token_counts_without_usage"] += 1
            continue

        observed |= in_window
        delta = difference(total, previous) if total and previous is not None else {}
        if not total:
            if not pending_direct and not equal_usage(last, previous_last_only):
                pending.update(last)
                if last["total_tokens"] > 0 and in_window:
                    yield last, label(model, detail["model"]), label(effort, detail["effort"])
            elif in_window:
                diagnostics["ambiguous_last_only_samples"] += 1
            previous_last_only = last
            continue
        if previous is not None and equal_usage(total, previous):
            # Codex also emits unchanged counters as context/quota updates.
            if in_window:
                diagnostics["unchanged_counters"] += 1
            continue
        previous = total
        previous_last_only = {}

        value = delta
        if (not delta or any(v < 0 for v in delta.values())
                or inherited and first_local_counter and last and not pending):
            if in_window and not equal_usage(last or total, pending):
                diagnostics["missing_baseline_or_counter_reset"] += 1
            value = last
            if not value and detail["kind"] == "root" and not inherited and not delta and not pending:
                # An initial cumulative-only root sample is attributable if
                # the known creation timestamp is within the report window.
                if detail["created"] is not None and start <= detail["created"] <= end:
                    value = total
            if not value and in_window and not pending:
                diagnostics["unattributed_counter_samples"] += 1
        first_local_counter = False
        if pending:
            if equal_usage(value, pending) or equal_usage(last, pending):
                if in_window and value and not equal_usage(value, pending):
                    diagnostics["counter_disagrees_with_usage_record"] += 1
                value = {}
            elif value and last and delta and equal_usage(last, difference(value, pending)):
                # One legacy response followed previously recorded responses.
                value = last
            elif value:
                if in_window:
                    diagnostics["unreconciled_counter_samples"] += 1
                value = {}
            pending.clear()
            pending_direct = False
        if value.get("total_tokens", 0) > 0 and in_window:
            yield value, label(model, detail["model"]), label(effort, detail["effort"])
    if observed:
        diagnostics["sessions_with_usage_events_in_window"] += 1


class Quotas:
    def __init__(self):
        self.latest = {}
        self.counts = Counter()

    def add(self, moment, limits):
        key = label(limits.get("limit_id"), limits.get("limit_name")) or "default"
        self.counts[key] += 1
        if key not in self.latest or moment >= self.latest[key][0]:
            self.latest[key] = moment, limits

    def report(self):
        return [
            {"limit_id": key, "timestamp": moment.isoformat(), "samples": self.counts[key],
             "rate_limits": limits}
            for key, (moment, limits) in sorted(self.latest.items())
        ]


class UsageGroup:
    def __init__(self):
        self.sums = Counter()
        self.sessions = set()
        self.events = 0

    def add(self, sid, usage_values):
        self.events += 1
        self.sessions.add(sid)
        self.sums.update(usage_values)
        if {"input_tokens", "cached_input_tokens"} <= usage_values.keys():
            self.sums["uncached_input_tokens"] += max(
                0, usage_values["input_tokens"] - usage_values["cached_input_tokens"])

    def report(self):
        return {
            "sessions": len(self.sessions), "events": self.events,
            **{key: self.sums[key] for key in (*FIELDS, "uncached_input_tokens")},
        }


def percentage(part, whole):
    return round(100 * part / whole, 2) if whole else None


def delegation_report(details, parents, roots_with_usage, start, end, diagnostics):
    new_children = {}
    for child, parent in parents.items():
        created = details.get(child, {}).get("created")
        if created is None:
            diagnostics["spawn_edges_without_creation_time"] += 1
        elif start <= created <= end:
            new_children[child] = parent
    recursive = Counter()
    roots = set()
    for parent in new_children.values():
        if details.get(parent, {}).get("kind") == "child" or parent in parents:
            recursive[details.get(parent, {}).get("agent", UNKNOWN)] += 1
        else:
            roots.add(parent)
    active_delegators = len(roots & roots_with_usage)
    return {
        "spawns": len(new_children), "recursive_spawns": sum(recursive.values()),
        "recursive_spawns_by_parent_agent": dict(sorted(recursive.items())),
        "roots_with_usage": len(roots_with_usage), "root_parents_with_spawns": len(roots),
        "roots_with_usage_and_spawns": active_delegators,
        "active_root_delegation_percent": percentage(active_delegators, len(roots_with_usage)),
    }


def summarize(home, start, end):
    diagnostics = Counter()
    threads, parents, db_names = read_state(home, diagnostics)
    rollouts = load_rollouts(home, threads, diagnostics)
    details = session_details(rollouts, threads, parents, diagnostics)
    diagnostics["unique_rollouts"] = len(rollouts)
    for sid, row in threads.items():
        if sid not in rollouts:
            activity = db_timestamp(row, "updated_at") or details[sid]["created"]
            if activity and start <= activity <= end:
                diagnostics["recent_state_threads_without_rollout"] += 1
    total = UsageGroup()
    kinds = {kind: UsageGroup() for kind in ("root", "child", UNKNOWN)}
    groups = defaultdict(UsageGroup)
    quotas = Quotas()
    for sid, records in rollouts.items():
        detail = details[sid]
        if sid not in threads:
            diagnostics["rollouts_without_state_metadata"] += 1
        for values, model, effort in usage_events(sid, records, detail, start, end,
                                                  diagnostics, quotas):
            if not model or not effort or detail["agent"] == UNKNOWN:
                diagnostics["usage_events_with_unknown_attribution"] += 1
            if not (set(FIELDS) - {"cache_write_input_tokens"}) <= values.keys():
                diagnostics["usage_events_with_partial_fields"] += 1
            if values.get("cached_input_tokens", 0) > values.get("input_tokens", float("inf")):
                diagnostics["cached_input_exceeds_input"] += 1
            total.add(sid, values)
            kinds[detail["kind"]].add(sid, values)
            groups[detail["kind"], detail["agent"], model or UNKNOWN, effort or UNKNOWN].add(
                sid, values)
    breakdown = [
        {"kind": kind, "agent": agent, "model": model, "reasoning_effort": effort,
         **group.report()}
        for (kind, agent, model, effort), group in sorted(
            groups.items(), key=lambda item: (-item[1].sums["total_tokens"], item[0]))
    ]
    delegation = delegation_report(details, parents, kinds["root"].sessions, start, end,
                                   diagnostics)
    quota_report = quotas.report()
    if not quota_report:
        diagnostics["no_quota_snapshots_in_window"] += 1
    if not total.events:
        diagnostics["no_attributed_usage_in_window"] += 1
    return {
        "codex_home": str(home), "since": start.astimezone().isoformat(),
        "through": end.astimezone().isoformat(), "state_databases": db_names,
        "total": total.report(), "by_kind": {key: value.report() for key, value in kinds.items()},
        "child_token_percent": percentage(kinds["child"].sums["total_tokens"],
                                          total.sums["total_tokens"]),
        "by_agent_model_reasoning": breakdown, "delegation": delegation,
        "quota_snapshots": quota_report, "diagnostics": dict(sorted(diagnostics.items())),
    }


def print_text(report):
    print(f"Codex metrics | {report['since']} to {report['through']}")
    print(f"CODEX_HOME  {report['codex_home']}")
    print("State DB    " + (", ".join(report["state_databases"]) or "unavailable"))
    print()
    columns = (
        ("Sessions", "sessions"), ("Events", "events"), ("Input", "input_tokens"),
        ("Cached", "cached_input_tokens"), ("Uncached", "uncached_input_tokens"),
        ("Output", "output_tokens"), ("Reasoning", "reasoning_output_tokens"),
        ("Total", "total_tokens"),
    )
    rows = [("all", report["total"]), *report["by_kind"].items()]
    rows += [(f"{row['kind']}/{row['agent']}  {row['model']}  {row['reasoning_effort']}", row)
             for row in report["by_agent_model_reasoning"]]
    width = max(len(name) for name, _ in rows)
    print(f"{'Usage':<{width}} " + " ".join(f"{name:>12}" for name, _ in columns))
    for name, entry in rows:
        print(f"{name:<{width}} " + " ".join(f"{entry[key]:>12,}" for _, key in columns))
    share = report["child_token_percent"]
    print(f"Child share  {f'{share:.2f}%' if share is not None else 'unavailable'}")
    delegation = report["delegation"]
    print(f"Delegation   {delegation['spawns']} spawns, {delegation['recursive_spawns']} recursive, "
          f"{delegation['roots_with_usage_and_spawns']}/{delegation['roots_with_usage']} "
          "roots with usage spawned children")
    print()
    print("Latest quota snapshots in window")
    for snapshot in report["quota_snapshots"]:
        limits = snapshot["rate_limits"]
        print(f"  {snapshot['limit_id']}  {snapshot['timestamp']}  ({snapshot['samples']} samples)")
        for name in ("primary", "secondary"):
            window = obj(limits.get(name))
            if window:
                used = window.get("used_percent", "?")
                length = window.get("window_minutes", "?")
                reset = window.get("resets_at")
                if type(reset) in (int, float):
                    try:
                        reset = datetime.fromtimestamp(reset, UTC).astimezone().isoformat()
                    except (ValueError, OverflowError, OSError):
                        pass
                print(f"    {name}  {used}% used  window {length} min  reset {reset or '?'}")
    if not report["quota_snapshots"]:
        print("  unavailable")
    print()
    print("Diagnostics")
    for key, count in report["diagnostics"].items():
        print(f"  {key.replace('_', ' ')}  {count:,}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    periods = parser.add_mutually_exclusive_group()
    periods.add_argument("--since", metavar="TIMESTAMP",
                         help="inclusive ISO 8601 start, local time if no offset (default: midnight)")
    periods.add_argument("--days", metavar="N", type=int, help="last N rolling 24-hour periods")
    parser.add_argument("--codex-home", type=Path, metavar="PATH",
                        help="Codex directory (default: CODEX_HOME or ~/.codex)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args()
    end = datetime.now(UTC)
    try:
        if args.since is not None:
            start = timestamp(args.since)
        elif args.days is not None:
            if args.days < 1:
                parser.error("--days must be at least 1")
            start = end - timedelta(days=args.days)
        else:
            start = datetime.combine(end.astimezone().date(), datetime.min.time()).astimezone(UTC)
    except (ValueError, OverflowError, OSError):
        parser.error("invalid time range (example: --since '2026-12-09 10:30:00+01:00')")
    if start > end:
        parser.error("--since is in the future")
    home = (args.codex_home or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"))
    home = home.expanduser().resolve()
    if not home.is_dir():
        parser.error(f"Codex directory does not exist: {home}")
    report = summarize(home, start, end)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_text(report)


if __name__ == "__main__":
    main()
