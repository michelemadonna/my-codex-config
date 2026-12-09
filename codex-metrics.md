# codex-metrics

Keep `codex-metrics.py` beside `codex_telemetry.py`. The command-line arguments and original JSON report fields are preserved. Accounting and thread ownership now use the same engine as the live monitor. Full usage, evidence, compatibility, and limitation notes are in [README.md](README.md).

```bash
python3 codex-metrics.py
python3 codex-metrics.py --since '2026-12-09 10:30:00+01:00'
python3 codex-metrics.py --days 7 --json
python3 codex-metrics.py --codex-home /path/to/.codex --json
```

The default range starts at local midnight. Earlier events provide cumulative baselines without contributing tokens. Cached input is a subset of input, and reasoning is a subset of output. Missing fields are not evidence of zero consumption. Exact quota charges are unavailable.

The report retains role/model/effort groups and adds complete per-agent identities, parents, runtime evidence and field coverage. Current database settings are separate from runtime attribution. Ambiguous fork history is excluded; compressed historical rollouts are not decoded. Inspect diagnostics when comparing runs.

Windows: replace `python3` with `py -3`. Python 3.10+ recommended. Current executable validation was performed on macOS only.
