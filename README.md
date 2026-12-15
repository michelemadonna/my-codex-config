# Configurazione Codex stabile

Guide: INSTALL.md, RESTORE.md, VALIDATION.md, TESTS.md e PROJECT-WORKFLOW.md. Configurazione versionata separatamente dai dati privati. `global-agents/skills` contiene lo snapshot delle skill globali; `scripts/sync-skills.sh check|snapshot|restore` confronta o copia file mancanti senza sovrascrivere conflitti. `scripts/backup.sh` e `scripts/backup-verify.sh` gestiscono backup locali privati. Non pubblicare archivi, credenziali o database. I monitor precedenti sono conservati; la loro documentazione originale segue.

# Codex Watch

Read-only live telemetry and historical reports for Codex CLI. Uses the Python standard library. No API calls, model invocations, daemon, or configuration changes.

## Install

Extract the package and keep these three files together:

- `codex-watch.py`: existing CLI, live stream, optional dashboard, historical reports.
- `codex_telemetry.py`: shared registry, SQLite discovery, incremental reader, accounting.
- `codex-metrics.py`: compatible historical metrics CLI and report fields.

Python 3.10+ is recommended. The shared engine also uses Python 3.8-compatible syntax and postponed annotations; older runtimes have not been executed in this validation. On Windows use `py -3` in place of `python3`.

Run from the extracted directory; installation into Codex is unnecessary. To keep scripts elsewhere, copy all three together and invoke their full path. The default home is `CODEX_HOME`, or `~/.codex` when unset/empty. Override with `--home PATH` or `--codex-home PATH`.

## Live use

```bash
# Streaming is the default. Establish a historical baseline, then emit new events.
python3 codex-watch.py live --today

# Optional dashboard; refresh and database polling are independent.
python3 codex-watch.py live --today --dashboard --interval 1 --db-interval 5
python3 codex-watch.py live --today --dashboard --compact

# A complete root tree, or an exact agent.
python3 codex-watch.py live --session FULL_ROOT_UUID
python3 codex-watch.py live --agent FULL_AGENT_UUID

# Filter identities, runtime metadata, or event types.
python3 codex-watch.py live --role reviewer
python3 codex-watch.py live --nickname Laplace
python3 codex-watch.py live --model MODEL_ID --effort high
python3 codex-watch.py live --events spawn,identity,model,model_change,escalation,downgrade,tokens,complete

# One poll or a pipe: no dashboard escape sequences by default.
python3 codex-watch.py live --today --plain --once
```

Agent labels include role/name and the complete UUID. Initial history is accounted but is not replayed as a flood of live events. The initial agent table includes agents that have already finished their turns. Ancestors outside the active filters are marked `[context]` when needed to preserve the tree. There is no automatic model capability ranking: model changes are reported neutrally. An effort change on the same model can be labeled an escalation or downgrade using the explicit effort ordering in the engine.

`--dashboard` redraws within the current terminal dimensions; `--compact` shows the tree only. Redirected output and `TERM=dumb` fall back to streaming. Use `--color auto|always|never`; `NO_COLOR` disables automatic colors. Ctrl+C exits. `--interval`, `--db-interval`, and `--discovery-interval` control independent polling; `--inactive-after` controls the inactivity observation.

## Historical use

```bash
python3 codex-watch.py agents --today
python3 codex-watch.py tree --session FULL_ROOT_UUID
python3 codex-watch.py stats --today --group-by model
python3 codex-watch.py stats --last 2h --group-by agent
python3 codex-watch.py stats --days 7 --group-by root
python3 codex-watch.py stats --since '2026-12-09T10:30:00+01:00' --until '2026-12-09T18:00:00+01:00'
python3 codex-watch.py stats --cwd /path/to/repository
python3 codex-watch.py stats --all --json
python3 codex-watch.py export --today --format csv -o usage.csv
python3 codex-watch.py export --today -o usage.json
python3 codex-watch.py quota --today
python3 codex-watch.py escalations --today
python3 codex-watch.py doctor --today

# Existing metrics arguments and report shape remain available.
python3 codex-metrics.py
python3 codex-metrics.py --since '2026-12-09 10:30:00+01:00'
python3 codex-metrics.py --days 7 --json
python3 codex-metrics.py --codex-home /path/to/.codex --json
```

Default range: today, from midnight in the computer's timezone. `--days` means rolling 24-hour periods. ISO timestamps without an offset are local time. Supply an explicit offset around daylight saving transitions. Bounds are inclusive. Pre-range counters establish a baseline and are not added to range totals. Model/settings events after `--until` are excluded from runtime state.

`--session UUID` selects a root's whole tree. `--agent UUID` selects exactly one thread. Legacy session substring matching remains available for IDs, role, nickname, and working directory. `--cwd` matches the recorded working directory text; it does not inspect Git remotes. Other groupings: `effort`, `role`, `project`, `session`. `agent` groups by full UUID; `role` combines agents with the same role.

JSON exports include individual usage entries, per-agent/root/model/effort aggregates, topology, field coverage, current runtime and configured metadata, summaries, quota snapshots, diagnostics, and a bounded recent-event history. `--json`/`--csv` produce one historical snapshot, including when used with `live`; they are not continuous JSONL streams. CSV rows represent usage observations, with `basis` and `requests` distinguishing responses from cumulative intervals. Exported files contain local paths and IDs; review them before sharing.

## Architecture and identity

SQLite provides authoritative identity and topology before rollout events are displayed. Supported state databases are discovered by name and inspected using `PRAGMA table_info`; newer schema versions take precedence for duplicate thread IDs. Connections use `mode=ro`, `query_only=ON`, and a short lock timeout, without `immutable=1`. Missing tables and locked/unavailable databases are tolerated and reported. JSONL can provide identity without SQLite.

The registry uses the full thread UUID. Role, nickname, source, parent, timestamps, configured model/effort, opaque relationship status and available DB token counter are refreshed without resetting runtime telemetry. Parent links come from `thread_spawn_edges` and source metadata. A missing role alone never establishes a main session. SQLite records can discover agents before their first rollout event.

Forked rollout files can contain their parent's `session_meta`, contexts, tools, lifecycle events, and token history. Foreign metadata is ignored for identity. Inherited history is excluded until a thread-owned settings event or explicit owned usage record establishes local activity. A pending turn context can be matched against the owned record's turn ID. In unresolvable legacy forks usage may be incomplete rather than attributed to the wrong agent.

Database rollout paths are canonical. Without one, the first valid discovered copy is used; competing copies are diagnosed instead of combined. Directory modification times provide incremental fallback discovery, including new date directories. Routine polls only read appended JSONL data; unchanged files are not reopened. File offsets, incomplete lines, identities, sizes and short anchors are independent. Detectable replacement/truncation triggers a rebuild of that thread's telemetry from the current file, replacing its previous contribution.

The `session_model_ids` mapping table is inspected but is never treated as an LLM model catalog. In the inspected local database it contained no rows.

## Accounting and evidence

| Metric | Evidence and interpretation |
| --- | --- |
| Role, nickname, parent, DB token count | Observed database or thread-owned JSONL metadata; DB tokens are kept separate from JSONL totals. |
| Model in `token_usage_record` | Runtime identifier reported for that usage entry; `model_source` identifies its evidence. |
| Model/effort in context or applied settings | Runtime requested settings. They do not prove which server model served the request. |
| Configured model/effort | Last saved SQLite settings, shown separately and never used to fill missing runtime attribution. |
| Served model | Only an explicit `served_model` field, or a structured TUI log record matching the full thread and turn. Otherwise `unknown`. |
| Per-response usage | Owned `token_usage_record.usage`, deduplicated by response ID. |
| Legacy usage | Differences between cumulative snapshots; first/reset snapshots can use `last_token_usage` when attributable. |
| Request count | Known per-response records or a legacy interval equal to its reported last request. Multi-request cumulative intervals are counted separately. |
| Uncached input | Derived as input minus cached input only where both fields exist. |
| Cache percentage | Token-weighted cached/input ratio using paired observations; unavailable without the required fields. |
| Tool/MCP calls | Visible top-level rollout calls. Calls nested inside a code-mode script are not inferred. |
| Completion | `turn_complete` records a completed turn. Thread termination is not inferred. |
| Inactive | A running turn with no recent observed activity; this is not proof that its process exited. |
| Failed | An explicit error event. |
| Quota | Raw timestamped rate-limit snapshots; not a token-to-subscription conversion. |

Cached input is included in input; reasoning output is included in output in the inspected data. Total is input plus output: these subsets are never added again. Cache-write counters are retained separately. Missing fields are omitted from usage entries and listed in coverage; aggregate zeroes mean a sum of available observations, not proof of a measured zero.

Explicit responses are reconciled with subsequent cumulative snapshots so both representations are not charged twice. Repeated cumulative snapshots are ignored. Counter resets use the last request when available; ambiguous baselines and unreconciled samples are diagnosed. The inspected modern schema writes response records before their companion cumulative snapshots. Arbitrary reordered or conflicting streams are not a supported reconstruction format. Last-only legacy samples without a response identity cannot distinguish an identical repeated snapshot from two identical requests; conservative deduplication can undercount and is diagnosed.

`usage`, request counts and tool counters in each session describe its selected time window. `filtered_usage` and `by_agent` apply model/effort filters; an agent's current model may differ from one used earlier in the range. Recent event history is bounded to 2,000 entries. Request telemetry and deduplication identities stay in memory, but complete rollout contents and prompt text do not.

Observed tokens are not subscription quota charges. A high cache percentage does not establish that tokens were free or that subscription usage fell by that percentage.

## Compatibility and limitations

Validated on this macOS host with Python 3.15.2 and existing Codex logs from CLI 0.166.0, 0.167.1 and 0.175.0. Linux and Windows use portable standard-library APIs but have not been executed in this validation. There is no stable external Codex telemetry schema guarantee: unknown events are ignored, malformed lines are counted, and `doctor` exposes inspected columns and coverage.

- Raw JSONL is supported. Compressed archived rollouts are diagnosed as unavailable; compressed history is not decompressed. Metadata may still be listed without usage.
- Missing/deleted rollout files, unresolved forks, conflicting copies, missing baseline samples or response IDs can make totals partial. Check diagnostics.
- Historical per-request attribution never falls back to the current DB model/effort.
- TUI served-model lookup begins at the last 1 MiB and then tails incrementally. Unstructured TUI messages are ignored. TUI evidence is not retroactively assigned to older requests.
- Known DB edge status `open` is opaque; it does not establish whether an agent is currently running or finished.
- No exact per-request quota cost, price, hidden provider routing, nested code-mode tool inventory, process CPU, or unseen thread termination can be derived from these logs.
- Replacement detection covers inode changes, shrinkage, same-size rewrites with a modified timestamp, and changes near the previous read boundary. Arbitrary in-place historical edits preserving these signals are outside the incremental reader's contract. Restart for a complete authoritative rescan.
- The full-history scan gathers more telemetry than the original implementation and can take longer. Live polling is incremental; benchmark your own data volume.

## Troubleshooting and validation

Start with `python3 codex-watch.py doctor --today`. Confirm `CODEX_HOME`, directory availability, thread columns, roles, runtime models, usage coverage and warnings. For missed fresh files reduce `--discovery-interval`; for delayed identity reduce `--db-interval`. A metadata-only agent with zero usage can mean that its rollout is missing or compressed.

```bash
# Sanitized synthetic fixtures derived from the inspected schema.
python3 -m unittest discover -s tests -v

# Opt-in local comparison against independently summed owned response records.
python3 tests/validate_local.py --home /path/to/.codex

# Warm-cache timing, idle CPU, Python allocation peak, synthetic large logs.
python3 tests/benchmark.py --today --home /path/to/.codex
python3 tests/benchmark.py --home /path/to/.codex --baseline /path/to/original/codex-watch.py
```

Fixtures include no private prompts, credentials, repository contents, or complete personal logs. Benchmarks create only temporary synthetic logs. See `VALIDATION.md` for measured results and remaining validation limits.
