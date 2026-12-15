---
name: agent-os-inject-standards
description: Load relevant approved project standards before substantial planning, implementation, refactoring or review, when scope changes, or on request.
---

# agent-os-inject-standards

## Upstream and Codex adaptation
Resolve the installation as `${AGENT_OS_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/agent-os}`. When executing this workflow, read `commands/agent-os/inject-standards.md` there as the reference; if missing, report its path and do not invent its contents. These adaptations override incompatible upstream steps. Use only tools available in the current session; replace AskUserQuestion with the supported Codex question mechanism or ordinary conversation. Do not rely on Claude commands, directories, or tools. Respect user instructions and the active collaboration mode.

Read `agent-os/standards/index.yml` first; select only relevant entries, normally two to five, then read the actual files. Apply approved standards without confirmation; reuse those already in context and reload selectively when scope changes. Do not print full contents unless requested. Reference standards in plans and documentation, and pass relevant paths to delegated agents. Ask only for conflicts, ambiguity or significant exceptions. If the index is missing or stale and standards exist, use agent-os-index-standards when writes are allowed; otherwise inspect only relevant candidates and report the limitation. If none exist, continue without inventing standards; do not initialize for trivial work.
