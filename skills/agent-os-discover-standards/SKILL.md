---
name: agent-os-discover-standards
description: Discover or document project conventions when explicitly requested, during significant onboarding or architecture work, or for substantial work lacking documented standards.
---

# agent-os-discover-standards

## Upstream and Codex adaptation
Resolve the installation as `${AGENT_OS_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/agent-os}`. When executing this workflow, read `commands/agent-os/discover-standards.md` there as the reference; if missing, report its path and do not invent its contents. These adaptations override incompatible upstream steps. Use only tools available in the current session; replace AskUserQuestion with the supported Codex question mechanism or ordinary conversation. Do not rely on Claude commands, directories, or tools. Respect user instructions and the active collaboration mode.

Review existing standards, documentation and confirmed decisions first; do not rediscover documented conventions. Focus on the relevant area and inspect representative source files. Use Semble for discovery, Serena for symbols and Code Review Graph for relationships when available and useful. Distinguish observed patterns from proposed rules; do not canonize accidental or inconsistent details. Batch related questions where practical. Present concise drafts and obtain user approval before introducing or changing normative standards. After approved writes, maintain the index using agent-os-index-standards. Do not write when the active mode prohibits it.
