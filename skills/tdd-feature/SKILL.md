---
name: tdd-feature
description: End-to-end feature implementation enforcing Plan -> Red -> Green -> Refactor -> Review across Rust, Java, Python, Node, Frontend, and Shell.
---

# TDD Feature Superpower

Execute these 5 gates in strict order. Do not skip steps.

## Gate 1: Plan & Scope
1. If >3 files are involved, delegate codebase discovery to `explorer` (`gpt-6-luna`).
2. Output a concise plan: target files, interface contracts, edge cases, and the exact single-file test command.

## Gate 2: Red (Write Failing Test First)
1. Write or update a targeted unit/integration test covering the new behavior and edge cases.
2. Run the targeted test command (`cargo test`, `mvn test -Dtest=`, `pytest`, `vitest run`) and confirm it **fails** for the expected reason.

## Gate 3: Green (Minimal Implementation)
1. Write the minimal production code required to pass the test.
2. Re-run the targeted test and type-checker/linter (`cargo check`, `tsc --noEmit`, `ruff`, `shellcheck`, `zsh -n`, `Invoke-ScriptAnalyzer`).
3. If the test fails twice on the same issue, escalate to `reasoner` (`gpt-6.2-astra`) before editing again.

## Gate 4: Refactor & Hygiene
1. Clean up duplication, enforce strict types, and verify error handling.
2. Re-run targeted tests to confirm zero regressions.

## Gate 5: Independent Audit
1. Delegate the `git diff` to `reviewer` (`gpt-6.2-sol` high).
2. Fix any Critical/High findings, verify `git status` is clean, and report a concise summary.
