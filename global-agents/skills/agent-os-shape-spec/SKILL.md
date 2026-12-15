---
name: agent-os-shape-spec
description: Shape functional requirements and acceptance criteria for substantial features or architectural changes, or when a specification is requested.
---

# agent-os-shape-spec

## Upstream and Codex adaptation
Resolve the installation as `${AGENT_OS_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/agent-os}`. When executing this workflow, read `commands/agent-os/shape-spec.md` there as the reference; if missing, report its path and do not invent its contents. These adaptations override incompatible upstream steps. Use only tools available in the current session; replace AskUserQuestion with the supported Codex question mechanism or ordinary conversation. Do not rely on Claude commands, directories, or tools. Respect user instructions and the active collaboration mode.

Coordinate with Superpowers brainstorming and reuse its discovery, existing specs for the same work, relevant product documents, standards, and reference implementations. Clarify scope, requirements, constraints, acceptance criteria and relevant references; include visuals only when useful. Obtain approval of the specification before saving it, and respect Codex Plan Mode: defer spec writes until the mode permits them. When appropriate use upstream `agent-os/specs/YYYY-MM-DD-HHMM-feature-slug/` with concise `shape.md` and references to standards and implementations; create visuals only when needed. Reference standards rather than copying them. Delegate technical implementation planning to Superpowers and durable executable tasks and dependencies to Beads; do not create a second independent implementation checklist. Upstream's mandatory Plan Mode and plan-file instructions do not override the active Codex mode.
