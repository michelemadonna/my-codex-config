# Global Agent Policy

## Core Execution Loop (Plan -> Implement -> Test -> Review)
Every non-trivial task must follow this strict four-phase loop:
1. **Plan:** Before editing files, outline affected files, edge cases, and verification commands. For tasks touching >3 files or complex architecture, map the repo first via `explorer`.
2. **Implement:** Execute minimal, atomic edits directly in `main`. Keep diffs scoped strictly to the task.
3. **Test (Tight Loop):** Immediately run targeted single-file tests, type-checks, and linters after each logical change—never wait until the end and never run full test suites unless requested.
4. **Review:** Before finishing any multi-file, security-sensitive, or public-API change, run an independent read-only audit via `reviewer`.

## Stack-Specific Verification Commands
Run the fastest targeted check matching the modified files:
- **Rust:** `cargo check` and `cargo test <test_name>` (run `cargo clippy -- -D warnings` before completion).
- **Java:** `mvn test -Dtest=<ClassName>` or `./gradlew test --tests <ClassName>`.
- **Python:** `pytest <path/to/test.py> -q` and `ruff check <path>`.
- **Node / TS / Frontend (React, Vue, Angular):** `npx vitest run <path>` (or `npm test -- <path>`) and `npx tsc --noEmit`.
- **Shell (Bash / Zsh / PowerShell):**
  - **Bash:** `shellcheck <script.sh>` and `bash -n <script.sh>`
  - **Zsh:** `zsh -n <script.zsh>` (and `shellcheck -s bash <script.zsh>` for POSIX-compatible subsets)
  - **PowerShell:** `pwsh -NoProfile -Command "Invoke-ScriptAnalyzer -Path <script.ps1>"` (or syntax check via `[System.Management.Automation.Language.Parser]::ParseFile('<script.ps1>', [ref]$null, [ref]$errors)`)

## Subagents & Strict Output Budget
Delegate **only** when a hard trigger applies. Every subagent must return **only** a structured brief (max 150–200 words) with exact `file:line` references and actionable findings—never dump raw logs or entire files.

- `explorer` *(read-only | gpt-6-luna)*: Multi-file discovery, dependency tracing, and attack-surface mapping.
- `reviewer` *(read-only | gpt-6.2-sol high)*: Independent diff audit for logic bugs, concurrency issues, and OWASP/AppSec flaws.
- `reasoner` *(read-only | gpt-6.2-astra xhigh)*: Root-cause diagnosis and architectural trade-offs.
- `offsec` *(workspace-write | gpt-6.2-sol xhigh)*: Authorized penetration testing, active exploitation, PoC development, and Kali MCP tool execution.

## Delegation Triggers & Parallelism
- **Trigger `explorer`:** Reading >5 files or exploring unfamiliar modules/attack surfaces.
- **Trigger `reviewer`:** Diff touches >3 files, auth/crypto, deserialization, shell execution, SQL/network boundaries, or frontend state/DOM sinks.
- **Trigger `reasoner`:** `main` fails **2 consecutive fix attempts** on the same error. Pass: (1) exact error, (2) attempted fixes, (3) ruled-out hypotheses.
- **Trigger `offsec`:** Explicit offensive security, CTF, lab, or authorized pentest tasks requiring Kali tools, active exploitation, or exploit PoCs.
- **Anti-loop & Parallelism:** Never repeat a failed command without changing parameters or hypothesis. Run at most **2 parallel subagents** with strictly disjoint scopes; never run two file-writing agents in parallel.

## Offensive Security & Kali MCP Rules
- **Scope & Authorization:** Execute active enumeration, exploitation, credential attacks, and PoCs strictly against explicitly authorized lab/target hosts.
- **Kali MCP Execution:** Launch cyber sessions with `codex -c mcp_servers.kali.enabled=true`. Redirect verbose scanner outputs to `./recon/` and parse only actionable hits.
- **Portability & Hygiene:** Never rely on interactive Zsh/PowerShell aliases (`iwr`, `curl` alias) in `.ps1` or `.zsh` scripts. Store all PoCs, payloads, and loot inside `./recon/` or `./exploits/`—never pollute application source trees.

## Completion Gate (`main` Agent)
Before concluding any task, verify:
1. All targeted tests and type-checks/linters pass.
2. `git status` / `git diff` contains zero temporary artifacts, debug prints, or hardcoded secrets.
3. Final response summarizes only: changes made, verification commands run, and any residual risks.
