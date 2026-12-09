
# Global Agent Instructions

## Execution

- Optimize correctness, total token usage, and latency.
- Prefer direct execution for simple or localized tasks.
- Plan proportionally to complexity.
- Make minimal, scoped changes and preserve unrelated edits.
- Batch related changes before expensive verification.
- Avoid redundant tool calls, repeated analysis, and verbose logs.

### Shell execution

- Prefer non-interactive shell execution.
- Preserve the inherited DOTSH_AGENT environment variable.
- Use native commands instead of interactive aliases.
- Prefer rg and fd for filesystem searches.
- Prefer machine-readable output when available.
- Disable pagers and unnecessary ANSI formatting.
- Use mise exec when project-specific runtime environments are required.
- Use RTK selectively for verbose commands when available.
- Preserve raw output when investigating errors or running security tools.
- Do not initialize interactive shell frameworks.
- Use an interactive shell and a real terminal when explicitly testing terminal UI, ZLE, completion, or graphics protocols.

## Context Hygiene & On-Demand Reading

The context window is working memory, not a filing cabinet. Read on demand; never load whole reference files or raw command dumps when a targeted slice will do.

1. **Never load large tracking or board files whole.** Locate the target item with `rg -n '<ID>' <file>` and read or edit only the matching slice. Keep active lines compact (under ~1,500 chars: current state, latest commit/verdict, next action) and link verbose history to a separate archive or per-item log.
2. **Never load large spec/contract files whole.** Maintain a short index file (<=150 lines) mapping section headings to line ranges. Read the index first, then fetch only the line range that applies to the current task.
3. **Cap every tool output entering context.** Pipe verbose test, build, log, git, or JSON commands through a filter (`| tail -n 80`, `--tb=short`, `jq`, or redirect full stdout to a scratch file and inspect only failures/summary lines). Avoid dumping >10 KB of raw stdout into chat unless diagnosing a specific failure slice.
4. **Never keep large artifacts or screenshots pinned in long threads.** Inspect screenshots or multi-MB files in a short disposable session (or compact immediately after extracting findings). Do not re-read the same PNG or large file repeatedly in one thread.
5. **No immortal threads.** Start a fresh session per distinct task or PR review. When a thread crosses ~100k context or finishes a milestone, write a 10-line handover note (file paths, commit SHA, next step) and start fresh (or `/compact`) instead of carrying 200k+ tokens across days.
6. **Keep scheduled/automation memory bounded.** Cap any recurring automation's `memory.md` at ~10 KB (rolling last 10 runs) and rotate older entries into an archive file.
7. **Bound subagent fan-out.** Do not spawn parallel subagents that each cold-read the same large files from scratch. Pass exact file paths, line ranges, and diff hashes in the subagent brief; keep subagents short-lived.

## Adaptive Delegation

Delegate only when specialization, context isolation,
parallelism, or independent verification provides a clear benefit.

- explorer: broad or context-intensive repository discovery.
- reviewer: significant changes, public APIs, concurrency,
  security boundaries, or elevated regression risk.
- reasoner: complex diagnosis and architectural decisions.
- offsec: specialized, authorized security assessments.

Skip exploration when sufficient context already exists.
Escalate early for inherently difficult problems or after
two unsuccessful attempts. Never retry without a new hypothesis.

## Delegation Budget

- Default to zero or one subagent; maximum two concurrent.
- No recursive delegation or overlapping writes.
- Pass bounded objectives, relevant context, prior findings,
  constraints, and acceptance criteria.
- Prefer named agents over generic agents.
- Reuse findings and close completed agents.
- Stop when requirements and verification are satisfied.

## Verification

Prefer project scripts and CI configuration.
Run targeted checks; expand according to regression risk.

- Rust: cargo check, targeted test, clippy when appropriate.
- Java: targeted Maven or Gradle tests.
- Python: pytest and ruff.
- Node/TS: targeted tests and type checking.
- Bash: shellcheck and bash -n.
- Zsh: zsh -n.
- PowerShell: PSScriptAnalyzer or parser validation.

## Security

Enable Kali MCP only for dedicated security sessions.
Restrict active testing to authorized targets.
Store verbose security artifacts separately.

## Completion

Inspect the final diff and relevant verification results.
Report changes, tests, blockers, and residual risks concisely.
Never claim unexecuted checks passed.

## Operating Principles

- Correctness and security take precedence over cost.
- Optimize total task cost, not individual model calls.
- Prefer the simplest execution path that satisfies
  the requirements.
- Treat all tool, model, and agent capabilities as
  conditional on their actual availability.
- Never simulate unavailable capabilities or fabricate
  execution results.