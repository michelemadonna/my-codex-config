"""Read-only Codex telemetry engine. Python 3.8+, standard library only."""
from __future__ import annotations
from collections import Counter, defaultdict, deque
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import time

TOKEN_KEYS = ('input_tokens', 'cached_input_tokens', 'output_tokens',
              'reasoning_output_tokens', 'total_tokens', 'cache_write_input_tokens')
UUID = re.compile(r'([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$', re.I)
EFFORTS = {v: i for i, v in enumerate(('none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max', 'ultra'))}


def obj(value):
    return value if isinstance(value, dict) else {}


def label(value, fallback=''):
    return value if isinstance(value, str) and value else fallback


def counters():
    return dict.fromkeys(TOKEN_KEYS, 0)


def usage(value):
    result = {k: v for k, v in obj(value).items()
              if k in TOKEN_KEYS and type(v) is int and v >= 0}
    if 'total_tokens' not in result and {'input_tokens', 'output_tokens'} <= result.keys():
        result['total_tokens'] = result['input_tokens'] + result['output_tokens']
    return result if 'total_tokens' in result else {}


def equal(a, b):
    return bool(a and b and 'total_tokens' in a and 'total_tokens' in b
                and all(a[k] == b[k] for k in a.keys() & b.keys()))


def parse_time(value):
    if type(value) in (float, int):
        return value
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()
    except (ValueError, TypeError, AttributeError, OverflowError, OSError):
        return 0


def source_details(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            return value, {}
    source = obj(value)
    if 'subagent' in source:
        return 'subagent', obj(obj(source.get('subagent')).get('thread_spawn'))
    return '', {}


@dataclass
class Session:
    id: str
    path: str = ''
    parent: str = ''
    role: str = 'unknown'
    nickname: str = ''
    cwd: str = ''
    provider: str = ''
    model: str = 'unknown'
    served_model: str = 'unknown'
    configured_model: str = 'unknown'
    configured_effort: str = 'unknown'
    requested_model: str = 'unknown'
    model_source: str = 'unknown'
    effort: str = 'unknown'
    turn: str = ''
    status: str = 'unknown'
    edge_status: str = ''
    updated: float = 0
    started: float = 0
    db_tokens: int | None = None
    usage: dict = field(default_factory=counters)
    usage_coverage: dict = field(default_factory=dict)
    cache_input: int = 0
    cache_cached: int = 0
    uncached_input: int = 0
    previous_total: dict | None = None
    changes: int = 0
    escalations: int = 0
    baseline_uncertain: bool = False
    source: str = ''
    local: bool = True
    inherited: bool = False
    pending: dict = field(default_factory=dict)
    pending_direct: bool = False
    seen_responses: set = field(default_factory=set, repr=False)
    last_only: dict = field(default_factory=dict)
    requests: int = 0
    intervals: int = 0
    tools: int = 0
    mcp: int = 0
    failures: int = 0
    compactions: int = 0
    tool_names: dict = field(default_factory=dict)
    pending_context: dict = field(default_factory=dict, repr=False)
    pending_context_ts: float = 0
    announced: bool = False

    @property
    def label(self):
        value = self.role + ('/' + self.nickname if self.nickname else '')
        return ''.join(c for c in value if c.isprintable())


class Telemetry:
    def __init__(self, home, since=0, session_filter='', *, until=float('inf'),
                 db_interval=5, discovery_interval=10, filters=None):
        self.home = Path(home).expanduser().resolve()
        self.since, self.until = since, until
        self.session_filter = session_filter
        self.filters = filters or {}
        self.db_interval, self.discovery_interval = db_interval, discovery_interval
        self.sessions, self.files = {}, {}
        self.events = deque(maxlen=2000)
        self.usage_records = []
        self.quotas, self.db_schemas = {}, {}
        self.quota_snapshots = {}
        self.errors = deque(maxlen=20)
        self.diagnostics = Counter()
        self.live = self.plain = False
        self.db_checked = self.discovery_checked = float('-inf')
        self.directories, self.discovered = {}, set()
        self.identity_authority = {}
        self.started_clock = time.monotonic()
        self.changed = False
        self.log_state = None
        self.inactive_after = 120

    def window(self, ts):
        return self.since <= ts <= self.until

    def root(self, session):
        seen = set()
        while session.parent and session.parent not in seen:
            seen.add(session.id)
            parent = self.sessions.get(session.parent)
            if parent is None:
                return session.parent
            session = parent
        return session.id

    def depth(self, session):
        seen, depth = set(), 0
        while session.parent and session.id not in seen:
            seen.add(session.id)
            depth += 1
            if session.parent not in self.sessions:
                break
            session = self.sessions[session.parent]
        return depth

    def selected(self, session, record=None):
        if self.session_filter:
            # UUID selects a whole root tree. Preserve legacy substring matching.
            needle = self.session_filter.lower()
            values = (session.id, session.parent, self.root(session), session.role,
                      session.nickname, session.cwd)
            if not any(needle in v.lower() for v in values):
                return False
        for flag, attr in (('agent', 'id'), ('role', 'role'), ('nickname', 'nickname')):
            if self.filters.get(flag) and getattr(session, attr) != self.filters[flag]:
                return False
        for flag in ('model', 'effort'):
            value = record.get(flag) if record is not None else getattr(session, flag)
            if self.filters.get(flag) and value != self.filters[flag]:
                return False
        cwd = self.filters.get('cwd')
        if cwd and cwd not in session.cwd:
            return False
        return True

    def emit(self, session, kind, message, ts):
        if not self.window(ts):
            return
        event = dict(timestamp=ts, session=session.id, agent=session.label,
                     type=kind, message=message, model=session.model, effort=session.effort)
        self.events.append(event)
        allowed = self.filters.get('events')
        if self.live and self.plain and self.selected(session) and (not allowed or kind.lower() in allowed):
            stamp = datetime.fromtimestamp(ts).strftime('%H:%M:%S')
            line = f'{stamp} {kind:13} {session.label} [{session.id}] {message}'
            # Strip control characters supplied by external metadata.
            print(''.join(c for c in line if c.isprintable()), flush=True)

    def metadata(self, session, payload, ts, authority='jsonl'):
        if payload.get('id') not in (None, session.id):
            self.diagnostics['foreign_session_metadata_ignored'] += 1
            session.local = False
            session.inherited = True
            return
        source, spawn = source_details(payload.get('source') or payload.get('session_source'))
        old_label = session.label
        parent = payload.get('parent_thread_id') or spawn.get('parent_thread_id')
        session.parent = label(parent, session.parent)
        for name, value in (('role', payload.get('agent_role') or spawn.get('agent_role')),
                            ('nickname', payload.get('agent_nickname') or spawn.get('agent_nickname'))):
            # SQLite identities take precedence; delayed metadata can refine JSONL.
            if isinstance(value, str) and value and (authority == 'db' or (session.id, name) not in self.identity_authority):
                setattr(session, name, value)
                if authority == 'db':
                    self.identity_authority[session.id, name] = True
        session.source = source or label(payload.get('thread_source'), session.source)
        if session.role in ('main', 'unknown', 'subagent'):
            if session.parent or session.source == 'subagent':
                session.role = 'subagent' if session.role in ('main', 'unknown') else session.role
            elif session.source in ('user', 'vscode', 'cli', 'exec', 'app', 'tui'):
                session.role = 'main'
        session.cwd = label(payload.get('cwd'), session.cwd)
        session.provider = label(payload.get('model_provider'), session.provider)
        created = parse_time(payload.get('timestamp')) or ts
        if not session.started:
            session.started = created
        if payload.get('forked_from_id') or payload.get('subagent_history_start_ordinal') is not None:
            session.inherited = True
            session.local = False
        if old_label != session.label and authority == 'db' and session.updated:
            self.emit(session, 'IDENTITY', f'{old_label} -> {session.label}', max(ts, session.updated))
        if session.parent and not session.announced:
            self.emit(session, 'SPAWN', f'parent={session.parent}', created)
            session.announced = True

    def context(self, session, payload, ts, evidence='turn_context'):
        settings = obj(obj(payload.get('collaboration_mode')).get('settings'))
        model = label(payload.get('model'), label(settings.get('model'), session.model))
        effort = label(payload.get('effort'), label(payload.get('reasoning_effort'), label(settings.get('reasoning_effort'), session.effort)))
        old, new = (session.model, session.effort), (model, effort)
        session.requested_model = model
        session.model_source = evidence
        if old != new:
            session.model, session.effort = new
            session.served_model = 'unknown'
            if old[0] == 'unknown':
                self.emit(session, 'MODEL', f'{model}/{effort} evidence={evidence}', ts)
            else:
                increased = old[0] == model and EFFORTS.get(effort, -1) > EFFORTS.get(old[1], 100)
                decreased = old[0] == model and EFFORTS.get(effort, 100) < EFFORTS.get(old[1], -1)
                if self.window(ts):
                    session.changes += 1
                    session.escalations += int(increased)
                kind = 'ESCALATION' if increased else 'DOWNGRADE' if decreased else 'MODEL_CHANGE'
                self.emit(session, kind, f'{old[0]}/{old[1]} -> {model}/{effort} evidence={evidence}', ts)
        session.turn = label(payload.get('turn_id'), session.turn)
        session.cwd = label(payload.get('cwd'), session.cwd)

    def rate_limits(self, payload, ts):
        if not self.window(ts):
            return
        limits = obj(payload.get('rate_limits'))
        limit_id = str(limits.get('limit_id') or 'default')
        if limits:
            previous = self.quota_snapshots.get(limit_id)
            if previous is None or ts >= previous['timestamp']:
                self.quota_snapshots[limit_id] = dict(timestamp=ts, rate_limits=limits,
                                                     samples=(previous or {}).get('samples', 0)+1)
        for name in ('primary', 'secondary'):
            window = obj(limits.get(name))
            minutes, percent = window.get('window_minutes'), window.get('used_percent')
            if type(minutes) not in (int, float) or type(percent) not in (int, float):
                continue
            key = (limit_id, str(minutes))
            if ts >= self.quotas.get(key, {}).get('timestamp', 0):
                self.quotas[key] = dict(limit_id=limit_id, minutes=minutes,
                                        used_percent=percent, resets_at=window.get('resets_at'), timestamp=ts)

    def add_usage(self, session, values, ts, basis, requests=1):
        if not values or not values.get('total_tokens') or not self.window(ts):
            return
        if values.get('cached_input_tokens', 0) > values.get('input_tokens', float('inf')):
            self.diagnostics['cached_exceeds_input'] += 1
        record = dict(timestamp=ts, session=session.id, agent=session.role,
                      nickname=session.nickname, project=session.cwd, model=session.model,
                      served_model=session.served_model, effort=session.effort, turn=session.turn,
                      basis=basis, requests=requests, **values)
        self.usage_records.append(record)
        for k, v in values.items():
            session.usage[k] += v
            session.usage_coverage[k] = session.usage_coverage.get(k, 0) + 1
        if {'input_tokens', 'cached_input_tokens'} <= values.keys():
            session.cache_input += values['input_tokens']
            session.cache_cached += values['cached_input_tokens']
            session.uncached_input += max(0, values['input_tokens']-values['cached_input_tokens'])
        session.requests += requests
        session.intervals += int(requests == 0)
        cached = values.get('cached_input_tokens')
        inp = values.get('input_tokens')
        ratio = f'{100*cached/inp:.1f}%' if cached is not None and inp else 'unknown'
        label = 'req' if requests else 'interval'
        self.emit(session, 'TOKENS', f'{session.model}/{session.effort} {label}={values["total_tokens"]:,} cached={ratio} observed_sum={session.usage["total_tokens"]:,}', ts)

    def token_record(self, session, payload, ts):
        owner = payload.get('thread_id')
        if owner and owner != session.id or not session.local and owner != session.id:
            self.diagnostics['inherited_usage_ignored'] += 1
            return
        values = usage(payload.get('usage'))
        if not values:
            self.diagnostics['invalid_usage_records'] += 1
            return
        session.local = True
        context = session.pending_context
        if context and context.get('turn_id') == payload.get('turn_id'):
            self.context(session, context, session.pending_context_ts)
            session.pending_context = {}
        response = payload.get('response_id')
        if response:
            key = hashlib.sha256(str(response).encode()).digest()[:20]
            if key in session.seen_responses:
                self.diagnostics['duplicate_response_records'] += 1
                return
            session.seen_responses.add(key)
        else:
            self.diagnostics['usage_records_without_response_id'] += 1
            # Without an ID identical legitimate responses cannot be deduplicated.
        if payload.get('model'):
            self.context(session, payload, ts, 'token_usage_record')
        elif payload.get('reasoning_effort') or payload.get('effort'):
            self.context(session, payload, ts, 'token_usage_record')
        for k, v in values.items():
            session.pending[k] = session.pending.get(k, 0) + v
        session.pending_direct = True
        if isinstance(payload.get('served_model'), str):
            session.served_model = payload['served_model']
        self.add_usage(session, values, ts, 'response_record')

    def token_count(self, session, payload, ts):
        info = obj(payload.get('info'))
        total, last = usage(info.get('total_token_usage')), usage(info.get('last_token_usage'))
        if not session.local:
            self.diagnostics['inherited_counts_ignored'] += int(bool(total or last))
            return
        self.rate_limits(payload, ts)
        if not (total or last):
            return
        previous = session.previous_total
        if total:
            session.previous_total = total
            if equal(total, previous):
                self.diagnostics['unchanged_counters'] += 1
                # Direct records may have arrived after the preceding snapshot.
                if equal(last, session.pending):
                    session.pending.clear()
                    session.pending_direct = False
                return
            delta = {k: total[k] - previous[k] for k in total.keys() & previous.keys()} if previous else {}
            if not delta or any(v < 0 for v in delta.values()):
                values = last
                if not values and not session.inherited and self.window(session.started):
                    values = total
                session.baseline_uncertain |= not equal(values, total) if previous is None else True
                if not equal(values, total) or previous:
                    self.diagnostics['missing_baseline_or_reset'] += 1
            else:
                values = delta
        else:
            if equal(last, session.last_only):
                self.diagnostics['ambiguous_repeated_last_only'] += 1
                return
            values = last
            session.last_only = last
            self.diagnostics['last_only_samples'] += 1
        if session.pending_direct:
            pending = session.pending
            if equal(values, pending) or equal(last, pending):
                values = {}
            elif values and last and equal(last, {k: values[k]-pending.get(k, 0) for k in values}):
                values = last
            else:
                self.diagnostics['unreconciled_counter_samples'] += 1
                values = {}
            session.pending.clear()
            session.pending_direct = False
        if values:
            requests = int(bool(last and equal(values, last)))
            self.add_usage(session, values, ts, 'last_usage' if requests else 'cumulative_interval', requests)

    def process(self, session, event):
        if not isinstance(event, dict):
            return
        ts = parse_time(event.get('timestamp'))
        if not math.isfinite(ts) or ts <= 0:
            self.diagnostics['invalid_event_timestamps'] += 1
            return
        payload = obj(event.get('payload'))
        kind = event.get('type')
        if kind == 'session_meta':
            self.metadata(session, payload, ts)
            return
        if ts > self.until:
            return
        if kind in ('event_msg', 'response_item'):
            kind = payload.get('type')
        if not isinstance(kind, str):
            return
        if kind == 'thread_settings_applied':
            if payload.get('thread_id') != session.id:
                return
            if not session.local:
                session.previous_total = None
                session.local = True
                session.model, session.effort = 'unknown', 'unknown'
            self.context(session, obj(payload.get('thread_settings')) or payload, ts, 'thread_settings_applied')
        elif kind == 'turn_context':
            session.pending_context = payload
            session.pending_context_ts = ts
            if session.local and payload.get('thread_id') in (None, session.id):
                self.context(session, payload, ts)
            else:
                return
        elif kind == 'token_usage_record':
            self.token_record(session, payload, ts)
            if payload.get('thread_id') not in (None, session.id):
                return
        elif not session.local:
            return
        elif kind == 'token_count':
            self.token_count(session, payload, ts)
        elif kind in ('task_started', 'turn_started') and self.window(ts):
            session.status = 'running'
            session.turn = label(payload.get('turn_id'), session.turn)
            session.served_model = 'unknown'
            self.emit(session, 'START', f'{session.model}/{session.effort}', ts)
        elif kind in ('task_complete', 'task_completed', 'turn_complete', 'turn_completed') and self.window(ts):
            session.status = 'turn_complete'
            self.emit(session, 'COMPLETE', 'Turn completed; thread termination unknown', ts)
        elif kind in ('turn_aborted', 'task_aborted') and self.window(ts):
            session.status = 'inactive'
            self.emit(session, 'ABORT', 'Turn aborted', ts)
        elif kind == 'error' and self.window(ts):
            session.status = 'failed'
            session.failures += 1
            self.emit(session, 'ERROR', 'Error event observed', ts)
        elif kind in ('context_compacted', 'compacted', 'context_compaction') and self.window(ts):
            session.compactions += 1
            self.emit(session, 'COMPACTION', 'Context compacted', ts)
        elif event.get('type') == 'response_item' and kind in ('function_call', 'custom_tool_call') and self.window(ts):
            name = label(payload.get('name'), 'unknown')
            session.tools += 1
            session.mcp += int(str(name).startswith(('mcp__', 'mcp.')))
            session.tool_names[name] = session.tool_names.get(name, 0) + 1
            # Tool arguments and outputs are deliberately excluded.
            self.emit(session, 'MCP' if str(name).startswith(('mcp__', 'mcp.')) else 'TOOL', str(name), ts)
        if session.local and ts <= self.until:
            session.updated = max(session.updated, ts)
        served = payload.get('served_model')
        if session.local and isinstance(served, str) and served:
            session.served_model = served

    def scan_sqlite(self, force=False):
        now = time.monotonic()
        if not force and now - self.db_checked < self.db_interval:
            return
        self.db_checked = now
        def version(p):
            m = re.search(r'_(\d+)$', p.stem)
            return int(m[1]) if m else -1
        found = set()
        for path in sorted(self.home.glob('state*.sqlite'), key=version, reverse=True):
            try:
                with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=.05)) as db:
                    db.row_factory = sqlite3.Row
                    db.execute('PRAGMA query_only=ON')
                    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    schema = {t: [r[1] for r in db.execute(f'PRAGMA table_info({t})')]
                              for t in ('threads', 'thread_spawn_edges', 'session_model_ids')}
                    self.db_schemas[path.name] = schema
                    if 'id' not in schema['threads']:
                        self.diagnostics['threads_table_missing'] += 1
                        continue
                    wanted = [k for k in ('id', 'rollout_path', 'source', 'thread_source',
                              'agent_role', 'agent_nickname', 'model_provider', 'cwd', 'created_at',
                              'created_at_ms', 'updated_at', 'updated_at_ms', 'tokens_used', 'model',
                              'reasoning_effort', 'parent_thread_id') if k in schema['threads']]
                    for row in db.execute('SELECT '+','.join(wanted)+' FROM threads'):
                        row = dict(row)
                        sid = row['id']
                        if not isinstance(sid, str) or sid in found:
                            continue
                        found.add(sid)
                        session = self.sessions.setdefault(sid, Session(sid))
                        created = row.get('created_at_ms', 0) or 0
                        created = created / 1000 if created else parse_time(row.get('created_at'))
                        self.metadata(session, row, created, 'db')
                        updated = row.get('updated_at_ms', 0) or 0
                        updated = updated/1000 if updated else parse_time(row.get('updated_at'))
                        # DB activity is discovery metadata, never a lifecycle assertion.
                        session.updated = max(session.updated, min(updated, self.until))
                        session.path = row.get('rollout_path') or session.path
                        session.db_tokens = row.get('tokens_used')
                        session.configured_model = row.get('model') or 'unknown'
                        session.configured_effort = row.get('reasoning_effort') or 'unknown'
                    edges = set(schema['thread_spawn_edges'])
                    if {'child_thread_id', 'parent_thread_id'} <= edges:
                        cols = ['child_thread_id', 'parent_thread_id'] + (['status'] if 'status' in edges else [])
                        for edge in db.execute('SELECT '+','.join(cols)+' FROM thread_spawn_edges'):
                            child = self.sessions.setdefault(edge[0], Session(edge[0]))
                            child.parent = child.parent or edge[1]
                            if len(edge) > 2:
                                child.edge_status = edge[2] or ''
                            if child.role in ('main', 'unknown'):
                                child.role = 'subagent'
                            if child.parent and not child.announced:
                                self.emit(child, 'SPAWN', f'parent={child.parent}', child.started)
                                child.announced = True
                    if 'session_model_ids' in tables:
                        # Mapping table is inspected, never interpreted as an LLM catalog.
                        self.diagnostics['session_model_ids_rows'] = db.execute('SELECT count(*) FROM session_model_ids').fetchone()[0]
            except (sqlite3.Error, OSError) as exc:
                self.diagnostics['sqlite_unavailable'] += 1
                self.errors.append(f'SQLite {path.name}: {exc}')

    def discover(self, force=False):
        now = time.monotonic()
        if not force and now-self.discovery_checked < self.discovery_interval:
            return
        self.discovery_checked = now
        pending = [self.home/'sessions', self.home/'archived_sessions', *self.directories]
        seen = set()
        while pending:
            directory = pending.pop()
            if directory in seen:
                continue
            seen.add(directory)
            try:
                stamp = directory.stat().st_mtime_ns
                if self.directories.get(directory) == stamp:
                    continue
                self.directories[directory] = stamp
                with os.scandir(directory) as entries:
                    for entry in entries:
                        if entry.is_dir(follow_symlinks=False):
                            pending.append(Path(entry.path))
                        elif entry.name.startswith('rollout-') and entry.name.endswith('.jsonl'):
                            self.discovered.add(Path(entry.path))
            except OSError:
                pass

    def reset_file(self, path, state):
        sid = state.get('session')
        if sid in self.sessions:
            old = self.sessions[sid]
            keep = {k: getattr(old, k) for k in ('id', 'path', 'parent', 'role', 'nickname', 'cwd',
                    'provider', 'source', 'started', 'configured_model', 'configured_effort', 'db_tokens', 'edge_status')}
            self.sessions[sid] = Session(**keep)
            self.usage_records[:] = [r for r in self.usage_records if r['session'] != sid]
            self.events = deque((e for e in self.events if e['session'] != sid), maxlen=2000)
        self.diagnostics['rollout_replayed_after_replacement'] += 1
        self.errors.append(f'Rollout replaced/truncated: {path.name}; reparsed current file')

    def scan_file(self, path, sid=None):
        path = Path(path)
        try:
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino)
            state = self.files.get(path)
            if state is None:
                if stat.st_mtime < self.since:
                    return
                state = dict(offset=0, identity=identity, session=sid, anchor=b'')
                self.files[path] = state
            elif (state['identity'] == identity and state.get('mtime') == stat.st_mtime_ns
                  and state.get('size') == stat.st_size):
                # No open/read for unchanged files, including an incomplete final line.
                return
            with path.open('rb') as stream:
                rewritten = identity != state['identity'] or stat.st_size < state['offset']
                rewritten |= (stat.st_size == state['offset'] and state.get('mtime') is not None
                              and state['mtime'] != stat.st_mtime_ns)
                if state['offset'] and not rewritten:
                    stream.seek(max(0, state['offset']-len(state['anchor'])))
                    rewritten = stream.read(len(state['anchor'])) != state['anchor']
                if rewritten:
                    self.reset_file(path, state)
                    state.update(offset=0, identity=identity, anchor=b'')
                if stat.st_size == state['offset']:
                    state.update(mtime=stat.st_mtime_ns, size=stat.st_size)
                    return
                if state['offset'] == 0:
                    stream.seek(0)
                    if stream.read(4) in (b'\x28\xb5\x2f\xfd', b'\x1f\x8b\x08\x00'):
                        if not state.get('unsupported'):
                            self.diagnostics['compressed_rollouts_unsupported'] += 1
                            self.errors.append(f'Compressed rollout unavailable: {path.name}')
                        state['unsupported'] = True
                        state.update(mtime=stat.st_mtime_ns, size=stat.st_size)
                        return
                stream.seek(state['offset'])
                while True:
                    pos = stream.tell()
                    line = stream.readline()
                    if not line or not line.endswith(b'\n'):
                        stream.seek(pos)
                        break
                    try:
                        event = json.loads(line)
                    except (ValueError, UnicodeError, RecursionError):
                        self.diagnostics['malformed_jsonl_lines'] += 1
                        continue
                    if not isinstance(event, dict):
                        continue
                    if state['session'] is None:
                        match = UUID.search(path.stem)
                        meta = obj(event.get('payload')) if event.get('type') == 'session_meta' else {}
                        state['session'] = meta.get('id') or (match[1] if match else None)
                        if not isinstance(state['session'], str):
                            self.diagnostics['events_without_thread_id'] += 1
                            continue
                    session = self.sessions.setdefault(state['session'], Session(state['session']))
                    if session.path and Path(session.path) != path and Path(session.path).is_file():
                        # The database's rollout_path is canonical; report duplicates.
                        self.diagnostics['duplicate_rollout_copies_skipped'] += 1
                        state['offset'] = stat.st_size
                        return
                    session.path = str(path)
                    self.process(session, event)
                    self.diagnostics['parsed_events'] += 1
                state['offset'] = stream.tell()
                stream.seek(max(0, state['offset']-64))
                state['anchor'] = stream.read(min(64, state['offset']))
                state.update(mtime=stat.st_mtime_ns, size=stat.st_size)
        except OSError as exc:
            self.diagnostics['rollout_unavailable'] += 1
            self.errors.append(f'{path.name}: {exc}')

    def scan(self):
        before = len(self.events), len(self.usage_records)
        self.scan_sqlite()
        self.discover()
        paths = {Path(s.path): s.id for s in self.sessions.values()
                 if s.path and s.updated >= self.since}
        for path in self.discovered:
            paths.setdefault(path, None)
        for path, sid in paths.items():
            if sid and self.session_filter:
                session = self.sessions[sid]
                # Select before parsing only for exact UUID filters, avoiding unrelated logs.
                if UUID.fullmatch(self.session_filter) and self.session_filter not in (session.id, self.root(session)):
                    continue
            self.scan_file(path, sid)
        self.scan_log()
        self.changed = before != (len(self.events), len(self.usage_records))

    def scan_log(self):
        """Best-effort structured served_model support, bounded initial TUI log tail."""
        path = self.home/'log'/'codex-tui.log'
        try:
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino)
            state = self.log_state
            if state is None or state['identity'] != identity or stat.st_size < state['offset']:
                state = dict(identity=identity, offset=max(0, stat.st_size-1024*1024))
                self.log_state = state
                initial = True
            else:
                initial = False
            if stat.st_size == state['offset']:
                return
            with path.open('rb') as stream:
                stream.seek(state['offset'])
                if initial and state['offset']:
                    stream.readline()
                while True:
                    offset = stream.tell()
                    line = stream.readline()
                    if not line or not line.endswith(b'\n'):
                        stream.seek(offset)
                        break
                    try:
                        event = obj(json.loads(line))
                    except (ValueError, UnicodeError, RecursionError):
                        continue
                    fields = obj(event.get('fields'))
                    sid = fields.get('thread_id') or fields.get('session_id')
                    if not isinstance(sid, str):
                        continue
                    session = self.sessions.get(sid)
                    if (session and fields.get('turn_id') and fields['turn_id'] == session.turn
                            and isinstance(fields.get('served_model'), str)):
                        session.served_model = fields['served_model']
                state['offset'] = stream.tell()
        except OSError:
            pass

    def rows(self):
        matching = {r['session'] for r in self.usage_records
                    if self.selected(self.sessions[r['session']], r)}
        return [s for s in self.sessions.values() if s.updated >= self.since
                and s.started <= self.until
                and (self.selected(s) or s.id in matching)]

    def state(self, session):
        if session.status == 'running' and time.time()-session.updated > self.inactive_after:
            return 'inactive'
        return session.status

    def records(self):
        for r in self.usage_records:
            session = self.sessions[r['session']]
            if self.selected(session, r):
                # Resolve delayed identities at presentation time.
                yield dict(r, agent=session.role, nickname=session.nickname, root=self.root(session))

    def totals(self):
        total = counters()
        total.update(uncached_input_tokens=0, paired_input_tokens=0, paired_cached_input_tokens=0,
                     requests=0, intervals=0)
        coverage = Counter()
        for r in self.records():
            for k in TOKEN_KEYS:
                if k in r:
                    total[k] += r[k]
                    coverage[k] += 1
            total['requests'] += r['requests']
            total['intervals'] += int(not r['requests'])
            if {'input_tokens', 'cached_input_tokens'} <= r.keys():
                total['uncached_input_tokens'] += max(0, r['input_tokens']-r['cached_input_tokens'])
                total['paired_input_tokens'] += r['input_tokens']
                total['paired_cached_input_tokens'] += r['cached_input_tokens']
        total['field_coverage'] = dict(coverage)
        total['cache_percent'] = (100*total['paired_cached_input_tokens']/total['paired_input_tokens']
                                  if total['paired_input_tokens'] else None)
        return total

    def groups(self, group_by):
        groups = defaultdict(counters)
        for r in self.records():
            key = r['session'] if group_by == 'agent' else r['agent'] if group_by == 'role' else r.get(group_by, 'unknown')
            for k in TOKEN_KEYS:
                groups[key][k] += r.get(k, 0)
            group = groups[key]
            group['requests'] = group.get('requests', 0)+r['requests']
            group['intervals'] = group.get('intervals', 0)+int(not r['requests'])
            if {'input_tokens', 'cached_input_tokens'} <= r.keys():
                group['paired_input_tokens'] = group.get('paired_input_tokens', 0)+r['input_tokens']
                group['paired_cached_input_tokens'] = group.get('paired_cached_input_tokens', 0)+r['cached_input_tokens']
                group['uncached_input_tokens'] = group.get('uncached_input_tokens', 0)+max(0,r['input_tokens']-r['cached_input_tokens'])
        for group in groups.values():
            group['cache_percent'] = 100*group.get('paired_cached_input_tokens',0)/group['paired_input_tokens'] if group.get('paired_input_tokens') else None
        return sorted(groups.items(), key=lambda item: item[1]['total_tokens'], reverse=True)

    def snapshot(self):
        # Explicit public fields only: internal response hashes are never serialized.
        fields = ('id', 'parent', 'role', 'nickname', 'cwd', 'provider', 'path', 'model',
                  'requested_model', 'served_model', 'model_source', 'effort', 'configured_model',
                  'configured_effort', 'status', 'edge_status', 'started', 'updated', 'db_tokens',
                  'usage', 'usage_coverage', 'requests', 'intervals', 'tools', 'mcp', 'failures', 'compactions',
                  'tool_names', 'changes', 'escalations', 'baseline_uncertain')
        rows = self.rows()
        agent_groups = dict(self.groups('agent'))
        return dict(sessions=[dict({k: getattr(s, k) for k in fields}, root=self.root(s), depth=self.depth(s),
                                  display_state=self.state(s),
                                  filtered_usage=agent_groups.get(s.id, {}),
                                  cache_percent=100*s.cache_cached/s.cache_input if s.cache_input else None,
                                  uncached_input_tokens=s.uncached_input,
                                  children=[c.id for c in self.sessions.values() if c.parent == s.id]) for s in rows],
                    totals=self.totals(), quotas=list(self.quotas.values()),
                    by_model=dict(self.groups('model')), by_effort=dict(self.groups('effort')),
                    by_agent=agent_groups, by_root=dict(self.groups('root')),
                    summary=dict(root_sessions=len({self.root(s) for s in rows if s.role == 'main' or s.parent}),
                                 spawned_agents=sum(bool(s.parent) for s in rows),
                                 max_depth=max((self.depth(s) for s in rows), default=0),
                                 roles=dict(Counter(s.role for s in rows)),
                                 models=dict(Counter(s.model for s in rows)),
                                 efforts=dict(Counter(s.effort for s in rows)),
                                 tools=sum(s.tools for s in rows), mcp=sum(s.mcp for s in rows),
                                 errors=sum(s.failures for s in rows), compactions=sum(s.compactions for s in rows)),
                    diagnostics=dict(self.diagnostics), warnings=list(self.errors),
                    semantics='Observed log tokens; cached is part of input, reasoning is part of output. Not subscription quota charges.')
