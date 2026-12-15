#!/usr/bin/env python3
"""
Codex Watch - Live Codex CLI telemetry monitor.
Python 3.10+, standard library only.
"""

import argparse
import csv
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from codex_telemetry import Telemetry, TOKEN_KEYS

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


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


def cache_hit(usage):
    total = usage.get("input_tokens", 0)
    cached = usage.get("cached_input_tokens", 0)
    return 100 * cached / total if total else 0


class Watcher(Telemetry):
    def export(self, output_format, destination):
        stream = open(destination, 'w', encoding='utf-8', newline='') if destination else sys.stdout
        try:
            if output_format == 'json':
                result = self.snapshot()
                result['usage'] = list(self.records())
                result['events'] = [dict(e, agent=self.sessions[e['session']].label) for e in self.events
                                    if self.selected(self.sessions[e['session']], e)
                                    and (not self.filters.get('events') or e['type'].lower() in self.filters['events'])]
                json.dump(result, stream, indent=2)
                stream.write('\n')
            else:
                fields = ['timestamp', 'session', 'root', 'agent', 'nickname', 'project', 'model',
                          'served_model', 'effort', 'turn', 'basis', 'requests', *TOKEN_KEYS]
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(self.records())
        finally:
            if destination:
                stream.close()

    def doctor(self):
        print(f'CODEX_HOME: {self.home}\nPython: {sys.version.split()[0]}')
        for directory in ('sessions', 'archived_sessions'):
            print(f'{directory}: {"OK" if (self.home/directory).is_dir() else "MISSING"}')
        print('SQLite: read-only URI + query_only, no immutable/WAL bypass')
        if not self.db_schemas:
            print('Database unavailable; JSONL-only identity fallback')
        for name, schema in self.db_schemas.items():
            print(name, json.dumps(schema))
        rows = self.rows()
        print(f'Agents: {len(rows)}; unknown roles: {sum(s.role == "unknown" for s in rows)}')
        print('Runtime models:', ', '.join(sorted({s.model for s in rows})))
        print('Reasoning efforts:', ', '.join(sorted({s.effort for s in rows})))
        print('Usage fields:', json.dumps(self.totals()['field_coverage']))
        print('Observed edge status values:', ', '.join(sorted({s.edge_status for s in rows if s.edge_status})))
        print('Edge status is opaque; turn completion does not prove thread termination.')
        print('Served model, exact request counts for cumulative-only intervals, and subscription charges may be unavailable.')
        print('session_model_ids is not interpreted as an LLM model catalog.')
        print('Diagnostics:', json.dumps(dict(self.diagnostics)))
        for warning in self.errors:
            print('Warning:', warning)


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
            bar = "█" * filled + "░" * (20 - filled)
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
        contextual = set()
        for session in list(rows):
            visited = set()
            while session.parent in self.sessions and session.parent not in visited:
                visited.add(session.id)
                session = self.sessions[session.parent]
                if session.id not in by_id:
                    by_id[session.id] = session
                    contextual.add(session.id)
                    rows.append(session)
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
            name = prefix + session.label + (' [context]' if session.id in contextual else '')

            print(
                f"{name:35} "
                f"{session.id:36} "
                f"{session.model[:27]:27} "
                f"{session.effort:8} "
                f"{self.state(session):13} "
                f"{fmt_number(session.usage['total_tokens']):>9} "
                f"req={session.requests} input={fmt_number(session.usage['input_tokens'])} "
                f"cache={str(round(100*session.cache_cached/session.cache_input,1))+chr(37) if session.cache_input else 'unknown'} out={fmt_number(session.usage['output_tokens'])}"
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
        print(f"  Uncached:    {total['uncached_input_tokens']:>12,}")
        print(f"  Cache hit:   {str(round(total['cache_percent'], 2)) + chr(37) if total['cache_percent'] is not None else 'unknown'}")
        print(f"  Requests:    {total['requests']:>12,} (+{total['intervals']} cumulative intervals)")
        print("  Observed log tokens; subscription charges unavailable.")
        print(f"  Sessions:    {len(self.rows()):>12}")
        print(f"  Subagents:   {sum(bool(s.parent) for s in self.rows()):>12}")
        print(f"  Escalations: {sum(s.escalations for s in self.rows()):>12}")

        print()
        print(color(f"BY {group_by.upper()}", "1;36"))

        for name, usage in self.groups(group_by):
            print(
                f"  {str(name)[-32:]:32} "
                f"{fmt_number(usage['total_tokens']):>10} "
                f"cache={str(round(usage['cache_percent'],1))+chr(37) if usage['cache_percent'] is not None else 'unknown'}"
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

        events = [dict(event, agent=self.sessions[event["session"]].label) for event in self.events if event["session"] in selected and (not self.filters.get("events") or event["type"].lower() in self.filters["events"])]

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


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only live and historical Codex telemetry')
    parser.add_argument('command', nargs='?', default='live', choices=[
        'live', 'stats', 'agents', 'tree', 'quota', 'escalations', 'export', 'doctor'])
    parser.add_argument('--home', '--codex-home', type=Path, default=HOME)
    periods = parser.add_mutually_exclusive_group()
    periods.add_argument('--today', action='store_true')
    periods.add_argument('--days', type=int)
    periods.add_argument('--all', action='store_true')
    periods.add_argument('--since')
    periods.add_argument('--last', metavar='2h', help='rolling duration, e.g. 30m, 2h, 7d')
    parser.add_argument('--until', help='inclusive ISO 8601 upper bound')
    parser.add_argument('--session', default='', help='root UUID (whole tree) or legacy substring')
    for flag in ('agent', 'role', 'nickname', 'model', 'effort', 'cwd'):
        parser.add_argument('--'+flag)
    parser.add_argument('--events', help='comma-separated event types')
    parser.add_argument('--plain', action='store_true', help='stream without dashboard')
    parser.add_argument('--dashboard', action='store_true', help='optional terminal dashboard')
    parser.add_argument('--compact', action='store_true')
    parser.add_argument('--tree', action='store_true', help='preserved; agents are shown as a tree')
    parser.add_argument('--interval', type=float, default=1)
    parser.add_argument('--db-interval', type=float, default=5)
    parser.add_argument('--discovery-interval', type=float, default=10)
    parser.add_argument('--inactive-after', type=float, default=120)
    parser.add_argument('--color', choices=['auto', 'always', 'never'], default='auto')
    parser.add_argument('--group-by', choices=['model', 'effort', 'agent', 'role', 'project', 'session', 'root'], default='model')
    parser.add_argument('--format', choices=['json', 'csv'], default='json')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--csv', action='store_true')
    parser.add_argument('--output', '-o')
    parser.add_argument('--once', action='store_true', help='one live poll, useful for scripts')
    args = parser.parse_args(argv)
    now = datetime.now()
    since = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    try:
        if args.all:
            since = 0
        elif args.days is not None:
            if args.days < 1:
                raise ValueError('--days must be at least 1')
            since = (now - timedelta(days=args.days)).timestamp()
        elif args.since:
            since = parse_time(args.since)
            if not since:
                raise ValueError('invalid --since')
        elif args.last:
            import re
            match = re.fullmatch(r'(\d+(?:\.\d+)?)([mhd])', args.last)
            if not match or float(match[1]) <= 0:
                raise ValueError('invalid --last; use 30m, 2h or 7d')
            since = now.timestamp()-float(match[1])*{'m': 60, 'h': 3600, 'd': 86400}[match[2]]
        until = parse_time(args.until) if args.until else float('inf')
        if args.until and not until or until < since:
            raise ValueError('invalid date range')
        if any(not __import__('math').isfinite(x) or x <= 0 for x in (args.interval, args.db_interval, args.discovery_interval, args.inactive_after)):
            raise ValueError('polling and inactivity intervals must be finite and positive')
    except (ValueError, OverflowError) as exc:
        parser.error(str(exc))
    if not args.home.expanduser().is_dir():
        parser.error(f'Codex home not found: {args.home}')
    filters = {k: getattr(args, k) for k in ('agent', 'role', 'nickname', 'model', 'effort', 'cwd')}
    filters['events'] = {v.strip().lower() for v in args.events.split(',')} if args.events else None
    global COLORS
    COLORS = args.color == 'always' or (args.color == 'auto' and sys.stdout.isatty() and 'NO_COLOR' not in os.environ)
    watcher = Watcher(args.home, since, args.session, until=until,
                      db_interval=args.db_interval, discovery_interval=args.discovery_interval, filters=filters)
    watcher.inactive_after = args.inactive_after
    dashboard = args.dashboard and not args.plain and sys.stdout.isatty() and os.environ.get('TERM') != 'dumb'
    watcher.live = args.command == 'live'
    watcher.plain = not dashboard
    # Initial history is accounted, but not replayed as a flood of live events.
    watcher.live = False
    watcher.scan()
    if args.json or args.csv or args.command == 'export':
        watcher.export('csv' if args.csv else args.format, args.output)
    elif args.command == 'doctor':
        watcher.doctor()
    elif args.command in ('agents', 'tree'):
        watcher.print_agents()
    elif args.command == 'stats':
        watcher.print_stats(args.group_by)
        print('Summary:', json.dumps(watcher.snapshot()['summary']))
        print('Diagnostics:', json.dumps(dict(watcher.diagnostics)))
    elif args.command == 'quota':
        watcher.print_quota()
    elif args.command == 'escalations':
        for event in watcher.events:
            session = watcher.sessions[event['session']]
            if watcher.selected(session, event) and event['type'] in ('ESCALATION', 'DOWNGRADE', 'MODEL_CHANGE'):
                print(fmt_time(event['timestamp']), session.label, event['message'])
    else:
        watcher.live = True
        if not dashboard:
            print(f'Watching {watcher.home} | baseline {len(watcher.rows())} agents | Ctrl+C to stop', flush=True)
            watcher.print_agents()
            sys.stdout.flush()
        try:
            while True:
                watcher.scan()
                if dashboard:
                    import io
                    import shutil
                    from contextlib import redirect_stdout
                    buffer = io.StringIO()
                    with redirect_stdout(buffer):
                        if args.compact:
                            watcher.print_agents()
                        else:
                            watcher.dashboard(args.group_by)
                    width, height = shutil.get_terminal_size((100, 30))
                    # Clear once and redraw within current terminal bounds.
                    lines = buffer.getvalue().replace('\033[2J\033[H', '').splitlines()
                    print('\033[2J\033[H' + '\n'.join(line[:max(1, width-1)] for line in lines[:max(1, height-1)]), end='', flush=True)
                if args.once:
                    break
                time.sleep(max(.1, args.interval))
        except KeyboardInterrupt:
            print('\nStopped.')


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        # Avoid a noisy traceback when a downstream pipe closes.
        try:
            sys.stdout.close()
        finally:
            os._exit(0)
