#!/usr/bin/env python3
"""Historical Codex metrics; shared accounting with codex-watch.py (Python 3.10+)."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from codex_telemetry import Telemetry
UTC = timezone.utc
UNKNOWN = "unknown"
FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens")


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


def summarize(home, start, end):
    engine = Telemetry(home, start.timestamp(), until=end.timestamp())
    engine.scan()
    total = UsageGroup()
    kinds = {kind: UsageGroup() for kind in ('root', 'child', UNKNOWN)}
    groups = defaultdict(UsageGroup)
    for r in engine.records():
        session = engine.sessions[r['session']]
        kind = 'child' if session.parent or session.source == 'subagent' else 'root' if session.role == 'main' else UNKNOWN
        values = {k: r[k] for k in FIELDS if k in r}
        total.add(session.id, values)
        kinds[kind].add(session.id, values)
        groups[kind, session.role, r['model'], r['effort']].add(session.id, values)
    breakdown = [dict(kind=kind, agent=agent, model=model, reasoning_effort=effort, **group.report())
                 for (kind, agent, model, effort), group in sorted(groups.items())]
    children = [s for s in engine.sessions.values() if s.parent and engine.window(s.started)]
    root_parents = {s.parent for s in children if s.parent in engine.sessions and not engine.sessions[s.parent].parent}
    recursive = Counter(engine.sessions[s.parent].role for s in children
                        if s.parent in engine.sessions and engine.sessions[s.parent].parent)
    active = root_parents & kinds['root'].sessions
    snapshots = [dict(limit_id=key, timestamp=datetime.fromtimestamp(v['timestamp'], UTC).isoformat(),
                      samples=v['samples'], rate_limits=v['rate_limits'])
                 for key, v in engine.quota_snapshots.items()]
    return dict(codex_home=str(home), since=start.astimezone().isoformat(), through=end.astimezone().isoformat(),
                state_databases=list(engine.db_schemas), total=total.report(),
                by_kind={k: v.report() for k, v in kinds.items()},
                child_token_percent=percentage(kinds['child'].sums['total_tokens'], total.sums['total_tokens']),
                by_agent_model_reasoning=breakdown,
                delegation=dict(spawns=len(children), recursive_spawns=sum(recursive.values()),
                                recursive_spawns_by_parent_agent=dict(recursive), roots_with_usage=len(kinds['root'].sessions),
                                root_parents_with_spawns=len(root_parents), roots_with_usage_and_spawns=len(active),
                                active_root_delegation_percent=percentage(len(active), len(kinds['root'].sessions))),
                quota_snapshots=snapshots, diagnostics=dict(engine.diagnostics),
                agents=engine.snapshot()['sessions'], accounting=engine.totals())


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


if __name__ == '__main__':
    main()
