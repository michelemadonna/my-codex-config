---
name: appsec-audit
description: Defensive application security and code quality audit across backend, frontend, and shell automation.
---

# AppSec & Code Audit Superpower

Perform a structured defensive security review on the current `git diff` or specified target directory:

## 1. Attack Surface Mapping
- Delegate to `explorer` to list all modified entry points (HTTP routes, CLI args, IPC, deserializers, SQL queries, shell invocations, DOM sinks).

## 2. Parallel Defensive Review
- Invoke `reviewer` (`gpt-6.2-sol` high) to inspect the target files specifically for:
  - **Injection:** Command injection in Python (`subprocess`), Bash/Zsh (`eval`, unquoted vars), PowerShell (`Invoke-Expression`), SQLi, SSRF.
  - **Frontend (React/Vue/Angular):** `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrust*`, prototype pollution, token storage in `localStorage`.
  - **Systems/Backend (Rust/Java/Node):** `unsafe` blocks, integer overflow, insecure deserialization, path traversal, broken access control/IDOR, hardcoded secrets.

## 3. Remediation & Regression Lock
1. Fix all Critical and High findings.
2. Add a targeted regression test proving the vulnerability is mitigated.
3. Re-run linters/type-checks and output a prioritized findings table (`Severity | File:Line | Issue | Fix`).
