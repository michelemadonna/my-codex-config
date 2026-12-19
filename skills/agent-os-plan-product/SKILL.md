---
name: agent-os-plan-product
description: Establish or update product mission, roadmap and technology documentation for substantial new products or significant changes in product direction.
---

# agent-os-plan-product

## Upstream and Codex adaptation
Resolve the installation as `${AGENT_OS_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/agent-os}`. When executing this workflow, read `commands/agent-os/plan-product.md` there as the reference; if missing, report its path and do not invent its contents. These adaptations override incompatible upstream steps. Use only tools available in the current session; replace AskUserQuestion with the supported Codex question mechanism or ordinary conversation. Do not rely on Claude commands, directories, or tools. Respect user instructions and the active collaboration mode.

Reuse reliable repository and conversation context; read existing product documents and preserve them, updating only relevant sections. Ask only unresolved questions, and obtain confirmation for significant product decisions. Maintain concise `agent-os/product/mission.md`, `roadmap.md`, and `tech-stack.md` as needed, without assuming a stack or duplicating implementation plans or Beads task lists. Create the product directory only when needed. Respect Codex Plan Mode and its filesystem restrictions; present proposed content when writes are prohibited.
