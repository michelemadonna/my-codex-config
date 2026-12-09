# Validation on Intel macOS

Tested with Codex CLI 0.166.0 on 9 December 2026.

| Check | Result |
| --- | --- |
| Configuration | Strict CLI startup validation succeeded. The five profile files parsed, and six named roles matched the local model catalog and supported effort values. |
| Installer | Reinstalled using the same managed binaries and registrations. No duplicate servers, alias block or skill links were created. |
| MCP initialization | Four actual stdio initialize and tools/list calls succeeded. Context Mode advertised 9 tools, Serena 3, CodeGraph 1 and Basic Memory 12. |
| RTK | Native Git status returned 1,021 bytes. RTK returned 974 bytes. RTK gain recorded the run, and the original Git command retained the fatal diagnostic for an invalid revision. |
| Context Mode | Indexed a 628,813-byte synthetic log. Both expected matches agreed with rg. The index and query responses totaled 1,829 bytes. |
| Serena | Activated a local tinygrad checkout at `e4570fcb4`. Pyright found `merge_dicts` in `tinygrad/helpers.py:158` and a reference in `tinygrad/engine/jit.py`. Both agreed with source. |
| CodeGraph | Callers, callees, impact, incremental sync after a controlled edit and the MCP query matched a synthetic repository. The project-local index was Git-excluded. |
| Basic Memory | Wrote a uniquely named temporary Markdown note. A fresh MCP process and separate Codex session read it. The Lig project could not see the global note. Cleanup removed the file. |
| Native Code Mode | Codex accepted the experimental flag and retrieved the same note through the registered MCP tool. The CLI events do not establish that a different execution path was used. The feature remains off by default. |
| Delegation | A fresh persisted session spawned one Explorer. Its rollout confirms GPT-6 Luna at medium effort and a read-only shell. It read the fixture and returned 17. The ephemeral control hit Codex's missing parent rollout error. Other agent roles and forced limit violations were not exercised. |
| Skills | Codex app-server discovered all four installed skills. Live skill invocation and automatic relevance selection were not separately exercised. |
| Shell | Existing Zsh configuration passed syntax validation. Non-interactive Codex and profile launcher execution succeeded. The existing wrapper still sets `DOTSH_AGENT=1`. |
| OpenCode | The generated fragment validated against the published JSON Schema. OpenCode and Slim were absent, so cross-client runtime behavior was not verified. |

## Measured baseline and RTK sample

One fresh Codex session per stage used Terra high, identical synthetic repository contents and the same prompt. Both reported the correct count of 122 changed files. The raw events confirm that the baseline ran Git and the RTK case ran `rtk git log`. The available metrics do not measure subscription quota.

| Stage | Input | Cached input | Uncached input | Output | Reasoning output | Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 67,422 | 55,168 | 12,254 | 108 | 20 | 11.748 s |
| RTK | 39,100 | 31,744 | 7,356 | 49 | 0 | 7.729 s |

A first attempt used raw Git in both stages. Its outputs are excluded from this comparison. The corrected runner injects stage instructions through the CLI configuration layer. Keep the fixture and raw events available when reproducing the measurement. Different prompts and server caching can materially change the result. The full cumulative and isolated matrices are available as dry-runs. The full live suite was not run.

Reports and raw events are under `runtime/validation/live-ab-adapter/`. Live Basic Memory probes are in `runtime/validation/memory-normal.jsonl` and `runtime/validation/memory-code-mode.jsonl`.

## Portable installer

| Target | Installer check |
| --- | --- |
| macOS Intel | Native dry-run and installation into a temporary home using existing harness binaries. Verified the resulting profile and maintenance launchers. |
| macOS Apple Silicon | Simulated the arm64 detection and dry-run on Intel. Checked the upstream arm64 assets and Python wheel availability. A native install was not run. |
| Ubuntu 26.04 amd64 | Installed from a minimal disposable container as a non-root user using `--system-deps`. Provisioned Python, Node.js, Codex CLI and all harness tools. Repeated configuration with `--use-installed`. The profile and maintenance launchers worked and all three local memory projects were present. |
| Ubuntu arm64 | Verified upstream arm64 asset availability. A container or native install was not run. |
