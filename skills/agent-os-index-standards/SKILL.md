---
name: agent-os-index-standards
description: Maintain the Agent OS standards index after standards change, when it is missing or stale, or when explicitly asked to rebuild it.
---

# agent-os-index-standards

## Upstream and Codex adaptation
Resolve the installation as `${AGENT_OS_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/agent-os}`. When executing this workflow, read `commands/agent-os/index-standards.md` there as the reference; if missing, report its path and do not invent its contents. These adaptations override incompatible upstream steps. Use only tools available in the current session; replace AskUserQuestion with the supported Codex question mechanism or ordinary conversation. Do not rely on Claude commands, directories, or tools. Respect user instructions and the active collaboration mode.

Maintain `agent-os/standards/index.yml` using upstream's mapping: folder, filename without `.md`, then `description`; root-level files map to reserved `root`. Sort root first, then folders and filenames alphabetically. Inspect standards files and existing index; preserve accurate descriptions, write concise descriptions for new or materially changed files, remove stale entries without deleting standards. Exclude backups and temporary files. Detect ambiguous nested paths, actual `root` directories, and naming collisions; report and resolve ambiguity before writing rather than silently dropping entries. Make repeated updates idempotent and avoid confirmation for mechanical maintenance. If the active collaboration mode prohibits writes, report the needed changes without modifying the filesystem.
