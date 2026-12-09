
#!/usr/bin/env python3
"""
Codex Watch - Live Codex CLI telemetry monitor.
Python 3.10+, standard library only.
"""

import argparse
import csv
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))

TOKEN_KEYS = (
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)

EFFORTS = {
    "none": 0,
    "minimal": 1,
    "low": 2,
    "medium": 3,
    "high": 4,
    "xhigh": 5,
}

COLORS = sys.stdout.isatty() and "NO_COLOR" not in os.environ


def color(value, code):
    return f"\033[{code}m{value}\033[0m" if COLORS else str(value)


def parse_time(value):
    try:
        return datetime.fromisoformat(
            value.replace("Z", "+00:00")
        ).timestamp()
    except (AttributeError, ValueError, TypeError):
        return 0


def fmt_time(value):
    if not value:
        return "-"
    return datetime.fromtimestamp(value).strftime("%H:%M:%S")


def fmt_number(value):
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if value >= 1000:
        return f"{value / 1000:.1f}k"
    return str(value)


def fmt_reset(value):
    try:
        ts = float(value)
    except (TypeError, ValueError):
        ts = parse_time(value)
    if not ts:
        return "-"
    return datetime.fromtimestamp(ts).strftime("%d/%m %H:%M")


def obj(value):
    return value if isinstance(value, dict) else {}


def counters():
    return {key: 0 for key in TOKEN_KEYS}


def normalize_usage(value):
    value = obj(value)
    result = {}
    for key in TOKEN_KEYS:
        try:
            result[key] = max(0, int(value.get(key, 0) or 0))
        except (ValueError, TypeError):
            result[key] = 0

    if "total_tokens" not in value:
        result["total_tokens"] = (
            result["input_tokens"] + result["output_tokens"]
        )
    return result


def add_usage(target, delta):
    for key in TOKEN_KEYS:
        target[key] += delta.get(key, 0)


def cache_hit(usage):
    total = usage.get("input_tokens", 0)
    cached = usage.get("cached_input_tokens", 0)
    return 100 * cached / total if total else 0


@dataclass
class Session:
    id: str
    path: str = ""
    parent: str = ""
    role: str = "main"
    nickname: str = ""
    cwd: str = ""
    provider: str = ""
    model: str = "unknown"
    served_model: str = "unknown"
    effort: str = "unknown"
    turn: str = ""
    status: str = "unknown"
    updated: float = 0
    started: float = 0
    usage: dict = field(default_factory=counters)
    previous_total: dict | None = None
    changes: int = 0
    escalations: int = 0
    baseline_uncertain: bool = False


class Watcher:
    def __init__(self, home, since=0, session_filter=""):
        self.home = Path(home)
        self.since = since
        self.session_filter = session_filter
        self.sessions = {}
        self.files = {}
        self.events = deque(maxlen=2000)
        self.usage_records = []
        self.quotas = {}
        self.errors = deque(maxlen=20)
        self.live = False
        self.plain = False
        self.log_offset = 0
        self.log_identity = None
        self.db_checked = 0

    def selected(self, session):
        needle = self.session_filter.lower()
        return not needle or needle in " ".join([
            session.id,
            session.parent,
            session.role,
            session.nickname,
            session.cwd,
        ]).lower()

    def emit(self, session, kind, message, ts):
        if ts < self.since:
            return

        event = {
            "timestamp": ts,
            "session": session.id,
            "agent": session.role,
            "type": kind,
            "message": message,
        }

        self.events.append(event)

        if self.live and self.plain and self.selected(session):
            print(
                f"{fmt_time(ts)} "
                f"{kind:13} "
                f"{session.id[-8:]} "
                f"{session.role:14} "
                f"{message}",
                flush=True,
            )

    def metadata(self, session, payload, ts):
        source = obj(
            payload.get("session_source")
            or payload.get("source")
        )

        spawn = obj(
            obj(source.get("subagent")).get("thread_spawn")
        )

        session.parent = (
            spawn.get("parent_thread_id")
            or payload.get("parent_thread_id")
            or session.parent
        )

        session.role = (
            payload.get("agent_role")
            or spawn.get("agent_role")
            or ("subagent" if session.parent else session.role)
        )

        session.nickname = (
            payload.get("agent_nickname")
            or spawn.get("agent_nickname")
            or session.nickname
        )

        session.cwd = payload.get("cwd") or session.cwd
        session.provider = (
            payload.get("model_provider") or session.provider
        )

        if not session.started:
            session.started = ts

            if session.parent:
                self.emit(
                    session, "SPAWN",
                    f"parent={session.parent[-8:]}",
                    ts,
                )

    def context(self, session, payload, ts):
        settings = obj(
            obj(payload.get("collaboration_mode")).get("settings")
        )

        model = (
            payload.get("model")
            or settings.get("model")
            or session.model
        )

        effort = (
            payload.get("effort")
            or payload.get("reasoning_effort")
            or settings.get("reasoning_effort")
            or session.effort
        )

        turn = payload.get("turn_id") or session.turn

        old = (session.model, session.effort)
        new = (model, effort)

        if old != new:
            if old[0] != "unknown":
                if ts >= self.since:
                    session.changes += 1

                # Only classify known effort increases as escalation.
                # Model changes alone do not imply greater capability.
                increased = (
                    old[0] == model
                    and old[1] in EFFORTS
                    and effort in EFFORTS
                    and EFFORTS[effort] > EFFORTS[old[1]]
                )

                kind = "ESCALATION" if increased else "MODEL_CHANGE"

                if increased and ts >= self.since:
                    session.escalations += 1

                self.emit(
                    session, kind,
                    f"{old[0]}/{old[1]} -> {model}/{effort}",
                    ts,
                )
            else:
                self.emit(
                    session, "CONTEXT",
                    f"{model} / {effort}", ts,
                )

        elif turn and turn != session.turn:
            self.emit(
                session, "TURN",
                f"{model} / {effort}", ts,
            )

        if model != session.model or turn != session.turn:
            session.served_model = "unknown"

        session.model = model
        session.effort = effort
        session.turn = turn
        session.cwd = payload.get("cwd") or session.cwd

    def rate_limits(self, payload, ts):
        limits = obj(payload.get("rate_limits"))
        limit_id = limits.get("limit_id") or "default"

        for name in ("primary", "secondary"):
            window = obj(limits.get(name))
            minutes = window.get("window_minutes")
            percent = window.get("used_percent")

            if minutes is None or percent is None:
                continue

            key = (str(limit_id), str(minutes))
            previous = self.quotas.get(key, {})

            if ts >= previous.get("timestamp", 0):
                self.quotas[key] = {
                    "limit_id": limit_id,
                    "minutes": minutes,
                    "used_percent": percent,
                    "resets_at": window.get("resets_at"),
                    "timestamp": ts,
                }

    def token_count(self, session, payload, ts):
        self.rate_limits(payload, ts)

        info = obj(payload.get("info"))
        total_raw = info.get("total_token_usage")
        last_raw = info.get("last_token_usage")

        if not isinstance(total_raw, dict):
            return

        total = normalize_usage(total_raw)
        previous = session.previous_total
        session.previous_total = total

        if previous is None:
            # Child sessions may inherit their parent's history.
            # Do not charge the entire inherited cumulative total.
            if session.parent:
                session.baseline_uncertain = True
                delta = (
                    normalize_usage(last_raw)
                    if isinstance(last_raw, dict)
                    else counters()
                )
            else:
                delta = total.copy()

        elif any(
            total[key] < previous[key]
            for key in TOKEN_KEYS
        ):
            # Counter reset or context-history replacement.
            session.baseline_uncertain = True
            delta = (
                normalize_usage(last_raw)
                if isinstance(last_raw, dict)
                else counters()
            )
        else:
            delta = {
                key: total[key] - previous[key]
                for key in TOKEN_KEYS
            }

        if ts < self.since or not any(delta.values()):
            return

        add_usage(session.usage, delta)

        record = {
            "timestamp": ts,
            "session": session.id,
            "agent": session.role,
            "project": session.cwd,
            "model": session.model,
            "served_model": session.served_model,
            "effort": session.effort,
            "turn": session.turn,
            **delta,
        }

        self.usage_records.append(record)

        self.emit(
            session, "TOKENS",
            f"{session.model}/{session.effort} "
            f"+{fmt_number(delta['total_tokens'])} "
            f"cache={cache_hit(delta):.1f}%",
            ts,
        )

    def process(self, session, event):
        ts = parse_time(event.get("timestamp"))
        payload = obj(event.get("payload"))
        kind = event.get("type")

        session.updated = max(session.updated, ts)

        if kind == "session_meta":
            self.metadata(session, payload, ts)

        elif kind == "turn_context":
            self.context(session, payload, ts)

        elif kind == "event_msg":
            event_type = payload.get("type")

            if event_type == "token_count":
                self.token_count(session, payload, ts)

            elif event_type in ("task_started", "turn_started"):
                session.status = "running"
                session.turn = payload.get("turn_id") or session.turn
                session.served_model = "unknown"

                self.emit(
                    session, "START",
                    f"{session.model}/{session.effort}", ts,
                )

            elif event_type in ("task_complete", "turn_complete"):
                session.status = "done"
                self.emit(session, "DONE", "Turn completed", ts)

            elif event_type in ("turn_aborted", "task_aborted"):
                session.status = "aborted"
                self.emit(session, "ABORT", "Turn aborted", ts)

            elif event_type == "error":
                session.status = "error"
                self.emit(session, "ERROR", "Codex error event", ts)

        # Only accept explicitly identified server model fields.
        # Never assume that the requested model was actually served.
        served = payload.get("served_model")
        if isinstance(served, str) and served:
            session.served_model = served

    def scan_file(self, path):
        try:
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino)

            state = self.files.get(path)

            if state is None:
                if stat.st_mtime < self.since:
                    return

                state = {
                    "offset": 0,
                    "identity": identity,
                    "session": None,
                }
                self.files[path] = state

            if (
                state["identity"] != identity
                or stat.st_size < state["offset"]
            ):
                # Avoid replaying an entire rewritten file and
                # accidentally counting previously observed usage.
                state["identity"] = identity
                state["offset"] = stat.st_size

                self.errors.append(
                    f"Rollout rewritten: {path.name}; "
                    "restart for a complete rescan"
                )
                return

            if stat.st_size == state["offset"]:
                return

            with path.open("rb") as stream:
                stream.seek(state["offset"])

                while True:
                    pos = stream.tell()
                    line = stream.readline()

                    if not line:
                        break

                    if not line.endswith(b"\n"):
                        stream.seek(pos)
                        break

                    try:
                        event = json.loads(line)
                    except (ValueError, UnicodeError):
                        self.errors.append(
                            f"Invalid JSON: {path.name}:{pos}"
                        )
                        continue

                    if not isinstance(event, dict):
                        continue

                    if state["session"] is None:
                        payload = obj(event.get("payload"))
                        sid = (
                            payload.get("id")
                            if event.get("type") == "session_meta"
                            else None
                        ) or path.stem

                        state["session"] = str(sid)

                        # Ignore duplicate copies of a known rollout.
                        existing = self.sessions.get(str(sid))
                        if existing and existing.path != str(path):
                            state["offset"] = stat.st_size
                            return

                        self.sessions.setdefault(
                            str(sid),
                            Session(id=str(sid), path=str(path)),
                        )

                    session = self.sessions[state["session"]]
                    self.process(session, event)

                state["offset"] = stream.tell()

        except OSError as exc:
            self.errors.append(str(exc))

    def scan_sqlite(self):
        if time.monotonic() - self.db_checked < 5:
            return

        self.db_checked = time.monotonic()

        for path in self.home.glob("state_*.sqlite"):
            try:
                uri = path.resolve().as_uri() + "?mode=ro"

                with sqlite3.connect(uri, uri=True, timeout=0.2) as db:
                    db.row_factory = sqlite3.Row
                    db.execute("PRAGMA query_only=ON")

                    columns = {
                        row[1] for row in
                        db.execute("PRAGMA table_info(threads)")
                    }

                    wanted = [
                        name for name in (
                            "id", "cwd", "agent_role",
                            "agent_nickname", "model_provider",
                            "parent_thread_id",
                        )
                        if name in columns
                    ]

                    if "id" not in wanted:
                        continue

                    query = "SELECT " + ",".join(wanted) + " FROM threads"

                    for row in db.execute(query):
                        data = dict(row)
                        session = self.sessions.get(data["id"])

                        if session is None:
                            continue

                        session.cwd = data.get("cwd") or session.cwd
                        session.role = (
                            data.get("agent_role") or session.role
                        )
                        session.nickname = (
                            data.get("agent_nickname")
                            or session.nickname
                        )
                        session.parent = (
                            data.get("parent_thread_id")
                            or session.parent
                        )
                        session.provider = (
                            data.get("model_provider")
                            or session.provider
                        )

                    edges = {
                        row[1] for row in db.execute(
                            "PRAGMA table_info(thread_spawn_edges)"
                        )
                    }

                    if {"parent_thread_id", "child_thread_id"} <= edges:
                        for parent, child in db.execute(
                            "SELECT parent_thread_id, child_thread_id "
                            "FROM thread_spawn_edges"
                        ):
                            if child in self.sessions:
                                self.sessions[child].parent = parent

            except sqlite3.Error as exc:
                self.errors.append(f"SQLite: {exc}")

    def scan_log(self):
        path = self.home / "log" / "codex-tui.log"

        try:
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino)

            if (
                self.log_identity != identity
                or stat.st_size < self.log_offset
            ):
                self.log_identity = identity
                self.log_offset = 0

            with path.open("rb") as stream:
                stream.seek(self.log_offset)

                while True:
                    pos = stream.tell()
                    line = stream.readline()

                    if not line:
                        break

                    if not line.endswith(b"\n"):
                        stream.seek(pos)
                        break

                    # Structured logs only. Do not infer server model
                    # from arbitrary text or request parameters.
                    try:
                        event = json.loads(line)
                    except (ValueError, UnicodeError):
                        continue

                    if not isinstance(event, dict):
                        continue

                    fields = obj(event.get("fields"))
                    sid = (
                        fields.get("thread_id")
                        or fields.get("session_id")
                    )
                    served = fields.get("served_model")
                    turn = fields.get("turn_id")

                    session = self.sessions.get(sid)

                    if (
                        session
                        and isinstance(served, str)
                        and turn
                        and turn == session.turn
                    ):
                        session.served_model = served

                self.log_offset = stream.tell()

        except OSError:
            pass

    def scan(self):
        for directory in ("sessions", "archived_sessions"):
            root = self.home / directory

            if not root.exists():
                continue

            for path in root.rglob("rollout-*.jsonl"):
                self.scan_file(path)

        self.scan_sqlite()
        self.scan_log()

    def rows(self):
        return [
            session for session in self.sessions.values()
            if session.updated >= self.since
            and self.selected(session)
        ]

    def records(self):
        selected = {session.id for session in self.rows()}

        return [
            record for record in self.usage_records
            if record["session"] in selected
        ]

    def totals(self):
        total = counters()
        for record in self.records():
            add_usage(total, record)
        return total

    def groups(self, group_by):
        groups = defaultdict(counters)

        for record in self.records():
            add_usage(groups[record.get(group_by, "unknown")], record)

        return sorted(
            groups.items(),
            key=lambda item: item[1]["total_tokens"],
            reverse=True,
        )

    def print_quota(self):
        print(color("RATE LIMITS", "1;36"))

        if not self.quotas:
            print("  Not exposed in rollout logs.")
            return

        for quota in self.quotas.values():
            used = float(quota["used_percent"])
            minutes = int(quota["minutes"])

            label = {
                300: "5-hour",
                10080: "Weekly",
            }.get(minutes, f"{minutes} min")

            filled = min(20, max(0, int(used / 5)))
            bar = "#" * filled + "-" * (20 - filled)
            code = "31" if used >= 90 else "33" if used >= 70 else "32"

            print(
                f"  {quota['limit_id']} {label:8} "
                f"[{color(bar, code)}] {used:5.1f}% "
                f"reset {fmt_reset(quota['resets_at'])} "
                f"seen {fmt_time(quota['timestamp'])}"
            )

    def print_agents(self):
        rows = self.rows()
        by_id = {session.id: session for session in rows}
        children = defaultdict(list)

        for session in rows:
            children[session.parent].append(session)

        roots = [
            session for session in rows
            if session.parent not in by_id
        ]

        seen = set()

        print(color("SESSIONS / AGENTS", "1;36"))

        def visit(session, depth=0):
            if session.id in seen:
                return

            seen.add(session.id)

            prefix = "  " * depth + ("|- " if depth else "")
            name = prefix + session.role

            print(
                f"{name[:22]:22} "
                f"{session.id[-8:]:8} "
                f"{session.model[:27]:27} "
                f"{session.effort:8} "
                f"{session.status:9} "
                f"{fmt_number(session.usage['total_tokens']):>9}"
            )

            if session.served_model != "unknown":
                print(
                    f"{' ' * (depth * 2 + 3)}"
                    f"served: {session.served_model}"
                )

            for child in children[session.id]:
                visit(child, depth + 1)

        for root in sorted(
            roots, key=lambda session: session.updated, reverse=True
        ):
            visit(root)

        for session in rows:
            if session.id not in seen:
                visit(session)

    def print_stats(self, group_by="model"):
        total = self.totals()

        print(color("TOKEN STATISTICS", "1;36"))
        print(f"  Input:       {total['input_tokens']:>12,}")
        print(f"  Cached:      {total['cached_input_tokens']:>12,}")
        print(f"  Output:      {total['output_tokens']:>12,}")
        print(f"  Reasoning:   {total['reasoning_output_tokens']:>12,}")
        print(f"  Total:       {total['total_tokens']:>12,}")
        print(f"  Cache hit:   {cache_hit(total):>11.1f}%")
        print(f"  Sessions:    {len(self.rows()):>12}")
        print(f"  Subagents:   {sum(bool(s.parent) for s in self.rows()):>12}")
        print(f"  Escalations: {sum(s.escalations for s in self.rows()):>12}")

        print()
        print(color(f"BY {group_by.upper()}", "1;36"))

        for name, usage in self.groups(group_by):
            print(
                f"  {str(name)[-32:]:32} "
                f"{fmt_number(usage['total_tokens']):>10} "
                f"cache={cache_hit(usage):5.1f}%"
            )

    def dashboard(self, group_by):
        print("\033[2J\033[H", end="")
        print(color("CODEX WATCH", "1;36"), end="  ")
        print(color("LIVE", "32"), datetime.now().strftime("%H:%M:%S"))
        print("=" * 90)

        self.print_quota()
        print()
        self.print_agents()
        print()
        self.print_stats(group_by)
        print()
        print(color("RECENT EVENTS", "1;36"))

        selected = {session.id for session in self.rows()}

        events = [
            event for event in self.events
            if event["session"] in selected
        ]

        for event in events[-8:]:
            print(
                f"  {fmt_time(event['timestamp'])} "
                f"{event['type']:13} "
                f"{event['agent']:12} "
                f"{event['message']}"
            )

        if self.errors:
            print()
            print(color(self.errors[-1], "33"))

        uncertain = sum(s.baseline_uncertain for s in self.rows())

        if uncertain:
            print(color(
                f"  Warning: {uncertain} uncertain token baselines.",
                "33",
            ))

        print("\nCtrl+C to quit")
        sys.stdout.flush()

    def export(self, output_format, destination):
        records = self.records()

        stream = (
            open(destination, "w", encoding="utf-8", newline="")
            if destination
            else sys.stdout
        )

        try:
            if output_format == "json":
                json.dump({
                    "sessions": [asdict(s) for s in self.rows()],
                    "usage": records,
                    "totals": self.totals(),
                    "quotas": list(self.quotas.values()),
                    "events": [
                        event for event in self.events
                        if event["session"] in {
                            s.id for s in self.rows()
                        }
                    ],
                    "warnings": list(self.errors),
                }, stream, indent=2)

                stream.write("\n")

            else:
                fields = [
                    "timestamp", "session", "agent", "project",
                    "model", "served_model", "effort", "turn",
                    *TOKEN_KEYS,
                ]

                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(records)

        finally:
            if destination:
                stream.close()

    def doctor(self):
        print(f"CODEX_HOME: {self.home}")
        print(f"Python:     {sys.version.split()[0]}")

        for name in ("sessions", "archived_sessions", "log"):
            path = self.home / name
            print(f"{name:20} {'OK' if path.exists() else 'MISSING'}")

        print("\nSQLite databases:")
        for path in self.home.glob("state_*.sqlite"):
            print(f"  {path.name}")

        print(f"\nParsed sessions: {len(self.sessions)}")
        print(f"Usage records:   {len(self.usage_records)}")
        print(f"Quota windows:   {len(self.quotas)}")

        models = sorted({s.model for s in self.sessions.values()})
        efforts = sorted({s.effort for s in self.sessions.values()})

        print("Models:", ", ".join(models) or "none")
        print("Efforts:", ", ".join(efforts) or "none")

        if self.errors:
            print("\nWarnings:")
            for error in self.errors:
                print(f"  {error}")


def main():
    parser = argparse.ArgumentParser(
        description="Live Codex CLI telemetry monitor"
    )

    parser.add_argument(
        "command",
        nargs="?",
        default="live",
        choices=[
            "live", "stats", "agents", "quota",
            "escalations", "export", "doctor",
        ],
    )

    parser.add_argument("--home", type=Path, default=HOME)
    parser.add_argument("--today", action="store_true")
    parser.add_argument("--days", type=int)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--session", default="")
    parser.add_argument("--plain", action="store_true")
    parser.add_argument("--tree", action="store_true")
    parser.add_argument("--interval", type=float, default=1.0)

    parser.add_argument(
        "--group-by",
        choices=["model", "effort", "agent", "project", "session"],
        default="model",
    )

    parser.add_argument(
        "--format", choices=["json", "csv"], default="json"
    )

    parser.add_argument("--output", "-o")
    args = parser.parse_args()

    now = datetime.now()

    if args.all:
        since = 0
    elif args.days is not None:
        since = (now - timedelta(days=max(0, args.days))).timestamp()
    else:
        since = now.replace(
            hour=0, minute=0, second=0, microsecond=0
        ).timestamp()

    watcher = Watcher(args.home, since, args.session)

    if not args.home.exists():
        parser.error(f"Codex home not found: {args.home}")

    watcher.scan()

    if args.command == "doctor":
        watcher.doctor()

    elif args.command == "stats":
        watcher.print_stats(args.group_by)

    elif args.command == "agents":
        watcher.print_agents()

    elif args.command == "quota":
        watcher.print_quota()

    elif args.command == "escalations":
        selected = {s.id for s in watcher.rows()}

        for event in watcher.events:
            if (
                event["session"] in selected
                and event["type"] in ("ESCALATION", "MODEL_CHANGE")
            ):
                print(
                    fmt_time(event["timestamp"]),
                    event["agent"],
                    event["type"],
                    event["message"],
                )

    elif args.command == "export":
        watcher.export(args.format, args.output)

    elif args.command == "live":
        watcher.live = True
        watcher.plain = args.plain or not sys.stdout.isatty()

        if watcher.plain:
            print(f"Watching {args.home}", flush=True)

        try:
            while True:
                watcher.scan()

                if not watcher.plain:
                    watcher.dashboard(args.group_by)

                time.sleep(max(0.2, args.interval))

        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
