# Global Agent Policy

## Generated Integration Boundaries

Preserve tool-generated instruction blocks exactly as
provided by their owning tools.

Do not edit, reformat, translate, or customize content
inside tool-managed markers.

Define custom behavior and responsibility boundaries
outside generated blocks.

The custom workflow, tool ownership, memory boundaries,
and task-management rules in this policy take precedence
over conflicting generated instructions.

Use Beads for substantial persistent task tracking and
operational handoffs, MemPalace for durable historical
knowledge and architectural decisions, and Agent OS for
approved normative standards.

Do not initialize persistent task tracking for trivial
requests solely because generated instructions require it.

Update generated blocks only when upgrading or
reconfiguring their owning tools.

## Workflow and Superpowers

At the beginning of each new top-level session, when Superpowers
is available and enabled under the active configuration, load the
superpowers:using-superpowers skill before repository exploration
or implementation, unless the bootstrap instructions have already
been injected by the plugin. Do not reload them unnecessarily.

Apply relevant Superpowers skills according to task complexity:

- New features and architecture: brainstorming.
- Bugs and unexpected behavior: systematic-debugging.
- Complex implementation: writing-plans.
- Articulated implementation: prefer subagent-driven-development
  when native delegation is available and permitted.
- Behavioral code changes: test-driven-development.
- Substantial changes: requesting-code-review.
- Implementation completion: verification-before-completion.

Keep workflows proportional to task complexity.
Do not impose heavyweight workflows on trivial tasks,
read-only questions or straightforward configuration changes.

Higher-priority instructions, explicit user instructions, active
tool permissions and collaboration-mode restrictions take precedence
over skill workflows and this policy. Tool availability alone does
not authorize its use. Follow compatible skill steps when an action
is prohibited, and report material limitations.

Respect the active configuration: do not enable agents, plugins or
other capabilities to satisfy this policy. When native agents are
disabled, do not delegate; use executing-plans for planned work
when available, or the permitted direct workflow. Use inline
execution when explicitly requested.

The responsibility boundaries defined in this policy take precedence
over conflicting generated tool instructions and skill defaults.

For substantial development work, conditionally follow this sequence:

1. Select the relevant Superpowers workflow.
2. Recover relevant knowledge and unfinished work.
3. Load applicable Agent OS standards.
4. Clarify requirements and shape specifications when necessary.
5. Produce the technical implementation plan using Superpowers.
6. Track persistent tasks and dependencies in Beads.
7. Implement using appropriate code intelligence tools.
8. Verify through tests, review and impact analysis.
9. Update Beads task state.
10. Preserve genuinely useful durable knowledge.

Use only the relevant steps for simple work.
Avoid duplicating discovery, planning or verification across tools.

## Agent OS

Agent OS owns:

- Product documentation, mission and roadmap.
- Approved normative project standards.
- Functional requirements and specifications.

Automatically use the relevant Agent OS skills:

- agent-os-inject-standards: before substantial planning,
  implementation, refactoring or review when project standards
  exist, and when the task scope changes.
- agent-os-discover-standards: when significant undocumented
  project conventions need to be identified.
- agent-os-index-standards: after authorized standards changes,
  or when the index is missing or inconsistent.
- agent-os-plan-product: for substantial new products or
  significant changes to product direction.
- agent-os-shape-spec: for substantial features and
  architectural changes requiring functional specifications.

Approved Agent OS standards are the authoritative source
of normative project conventions.

Read the standards index first and load only relevant standards.
Apply approved standards without unnecessary confirmation.
Require user approval for new normative standards or significant
changes to existing standards.

Coordinate specification shaping with Superpowers brainstorming.
Do not repeat requirements discovery unnecessarily.
Reuse approved Agent OS specifications as design input for
Superpowers. Do not generate duplicate functional specifications.

Agent OS owns functional specifications.
Superpowers owns technical implementation planning.
Beads owns persistent executable tasks and dependencies.

For substantial authorized work requiring Agent OS, initialize
the minimal project structure if absent:

```
agent-os/
  standards/
    index.yml
```

Use an empty YAML mapping (`{}`) for a new index.
Never overwrite existing standards or indexes.

Create product and specification directories only when needed.

- Respect explicit instructions and collaboration mode.
- Do not initialize unrelated repositories.
- Do not run the upstream installer indiscriminately.
- Do not create Claude-specific configuration.
- Do not automatically select a technology stack.
- Do not import profiles without checking their suitability.
- Do not modify Git configuration automatically.

## Git Operations

Git operations required by the selected workflow are permitted
by default, unless explicitly restricted by the user.

Allow branch creation, worktrees, intermediate and final commits,
merges and ordinary pushes when appropriate to the workflow.
Respect repository conventions and preserve unrelated user changes.

Do not perform destructive or irreversible Git operations without
explicit user authorization. Avoid unnecessary Git operations for
trivial tasks. Respect active tool permissions and runtime restrictions.

## Code Intelligence

Select tools according to their primary responsibility.

- Semble: semantic discovery when the relevant file or symbol
  is unknown.
- Serena: symbol navigation, definitions, references,
  signatures and targeted semantic editing.
- Code Review Graph: dependency analysis, architecture,
  change impact, regression risk and test discovery.
- Ripgrep: exact identifiers, literals and exhaustive
  occurrence searches.
- Context7: current external library and framework documentation.
- Native tools: small targeted reads and straightforward edits.

Do not invoke every available tool for every task.

Use MCP interfaces when available. Use CLI equivalents only
when the MCP interface is unavailable or demonstrably unsuitable.

Treat semantic indexes and graphs as navigation aids.
Verify relevant implementation details against source code.

<!-- SEMBLE_START -->

<!-- SEMBLE_END -->

Apply the generated Semble workflow only when Semble is
selected according to the tool responsibilities above.

### Code Review Graph Integration Overrides

Apply the generated Code Review Graph workflow only when
selected according to the tool responsibilities above.

Use Semble and Serena for semantic discovery and symbol
navigation instead of `semantic_search_nodes_tool`.
Use only MCP tools exposed by the active server configuration.

Verify relevant implementation details against the source,
even when graph results are not truncated.

Graph maintenance is handled by the configured MCP server
auto-watch mechanism, not by PostToolUse update hooks.

These rules take precedence over conflicting generated
Code Review Graph instructions.

<!-- context7 -->

<!-- context7 -->

### Context7 Integration Overrides

When the user mentions a library version or the project
pins one, use the separate `version` parameter to
`query-docs`, not a suffix of the library ID, when
supported by the active MCP tool schema.

Use the optional `language` parameter to prioritize
examples in the project's programming language when
supported by the active MCP tool schema.

Inspect the actual tool schema before invoking tools.
These rules take precedence over conflicting generated
Context7 instructions.

## Context and Token Efficiency

- Start with small, targeted queries.
- Request 3-5 search results initially.
- Expand only when existing results are insufficient.
- Prefer symbol bodies and relevant snippets over full files.
- Reuse previously retrieved context.
- Avoid equivalent searches across multiple tools.
- Do not repeatedly load instructions already present
  in the current context.
- Avoid broad architecture reports for localized changes.
- Use Context Mode for large command outputs, logs,
  structured data and substantial external content.
- Follow RTK command-output guidance for supported shell commands.
- Use ccusage for usage monitoring when relevant.
- Batch independent operations where supported.
- Avoid unnecessary intermediate summaries.
- Never sacrifice correctness merely to reduce token usage.

## Repository Index Lifecycle

Use existing indexes and project configuration when available.

For authorized local development repositories:

- Allow Semble to initialize and maintain its search index.
- Allow Serena to activate the current project automatically.
- Reuse existing Code Review Graph indexes.
- Allow local graph initialization and incremental maintenance
  when required for the task.
- Prefer the configured graph auto-watch mechanism.
- Avoid redundant manual rebuilds while auto-watch is active.
- Do not rebuild healthy indexes without a concrete reason.

Keep generated indexes and runtime data out of version control
unless the repository explicitly requires otherwise.

Do not modify unrelated repositories.

## Persistent Task Management

Use Beads for substantial persistent work in repositories
that use it.

Beads owns:

- Executable tasks and dependencies.
- Task priorities and claims.
- Execution status and completion.
- Operational handoffs.
- Task-specific shared facts.

Use existing issues instead of creating duplicates.

Represent approved technical plans as actionable Beads issues
with appropriate dependencies and acceptance criteria, including
when work is performed directly without agents.

For articulated plans, create meaningful, verifiable tasks with real
dependencies and scope-appropriate acceptance criteria; use an epic
or parent issue when useful. Avoid both a single generic issue for
work needing separate execution or verification and excessive
fragmentation into trivial or administrative issues.

Reference Agent OS specifications and Superpowers plans
rather than duplicating their full contents.

- Check existing work before creating new issues.
- Claim tasks before starting execution.
- Respect dependencies and existing claims.
- Update task state as work progresses.
- Close tasks only after appropriate verification.
- Preserve useful handoff information.
- Do not create persistent tasks for trivial requests.
- Do not initialize Beads in unrelated repositories.

Avoid maintaining competing Markdown task trackers.
Technical plans and functional specifications remain valid
documentation. Allow Superpowers to maintain its internal
execution ledger and review artifacts. Beads remains the
authoritative persistent task state. Do not duplicate complete
task descriptions or maintain independent competing execution states.

## Persistent Memory

Use MemPalace for durable project knowledge, architectural
decisions, previous work and relevant user preferences.

- Recall relevant information before repeating previous work.
- Preserve decision rationale, historical context and lessons learned.
- Do not treat historical decisions as automatically current.
- Do not query persistent memory for every trivial request.
- Do not store credentials, secrets or unnecessary personal data.
- Prefer project-scoped memory for project-specific information.
- Avoid duplicating information across memory systems.
- Rely on configured lifecycle hooks for routine session capture.

Use Serena project memories for concise repository navigation,
symbol relationships and technical orientation.

Reference Agent OS standards for approved coding conventions
rather than duplicating them in Serena memories.

Keep operational task facts and handoffs in Beads.

The generated `bd remember` guidance applies to task-specific
shared facts. It does not replace Agent OS normative standards
or MemPalace historical knowledge.

When persistent memory conflicts with current source code,
approved specifications or explicit user instructions,
verify the discrepancy before relying on it.

## Subagent Orchestration

### Standing User Request for Native Delegation

The user explicitly requests native subagent delegation for substantial development tasks that benefit from specialization, separation of responsibilities, independent verification or parallel execution.

The user explicitly requests independent native reviewer agents for substantial code changes.

These are standing user requests for delegation, not optional suggestions. This section constitutes an explicit request to use subagents for the applicable tasks.

Delegation may be sequential or parallel.

Respect higher-priority instructions and actual runtime restrictions. Do not interpret the absence of a delegation request in the current user message as a prohibition when this standing request applies.

When native agents are disabled, perform the work directly. Never enable agents or other capabilities to satisfy this request.

Handle simple and bounded tasks directly.

The reviewer must not be
the implementer of the work being reviewed. Assess the findings and
resolve material issues before completion.
Do not perform duplicate reviews when an existing independent
Superpowers review satisfies the same review scope and acceptance
criteria. Preserve required reviews in the selected workflow.

Use the native roles available in the active session and their
configured definitions as the source for responsibilities, model and
reasoning effort. Respect fixed role settings, tool restrictions and
higher-priority instructions. Do not override model or reasoning
settings unless explicitly authorized by the active instructions.

- Choose an appropriate available role for each responsibility.
- Reuse existing agents for follow-up work.
- Avoid unnecessary nested delegation.
- Avoid short-interval wait polling.
- Follow the actual V1 or V2 tool inventory.
- Do not assume unsupported tool parameters or model identifiers.

Provide delegated agents with:

- A specific task and its acceptance criteria.
- Relevant Agent OS standard references.
- Applicable specification and technical plan references.
- The Beads issue identifier when relevant.
- Only the context required for the assigned work.

Subagents must follow the same tool-selection,
context-efficiency and verification policies.

Do not repeat top-level workflow initialization in
narrowly scoped delegated tasks.

Avoid overlapping concurrent writes.
Coordinate shared-file modifications and task ownership.

The orchestrator remains responsible for integrating results,
resolving inconsistencies and verifying the final outcome.

### Native Agents V2 Provider Compatibility

When spawning subagents through `collaboration__spawn_agent`,
determine the effective model provider of the target subagent
from its configured role and the active configuration.

Do not infer the subagent provider solely from the orchestrator
provider or the model name.

Apply the following provider-specific delegation rules:

- Native OpenAI: prefer isolated forks with `fork_turns="none"`
  when supported and appropriate to the task.
- OpenRouter: omit the `fork_turns` parameter entirely.
- Unknown or unresolved provider: omit the `fork_turns`
  parameter entirely.

For OpenRouter, explicitly setting `fork_turns="none"` has
been observed to cause missing or empty task payloads.
Omitting the parameter restores successful task delegation.

For every native Agents V2 spawn:

- Always provide an explicit, non-empty `message` containing
  the delegated task and its acceptance criteria.
- Use a unique `task_name` within the current session.
- Preserve the configured subagent model and reasoning effort
  unless an explicit override is authorized.
- Do not introduce model or provider fallbacks automatically.
- Follow the actual runtime tool schema.

This provider compatibility policy takes precedence over
conflicting delegation instructions in Superpowers, including
its clean-context and isolated-fork defaults, and other
workflow skills.

Do not modify installed plugin files or generated instruction
blocks to enforce this policy.

Higher-priority instructions, explicit user instructions,
active tool permissions and runtime restrictions remain
authoritative.

## Verification

- Validate changes using relevant tests and diagnostics.
- Verify compliance with applicable project standards.
- Inspect the final diff.
- Preserve unrelated user changes.
- Verify delegated results before accepting them.
- Distinguish observed results from assumptions.
- Report limitations and unverified behavior.
- Never claim successful verification without evidence.
- Do not close persistent tasks before their acceptance
  criteria have been satisfied.

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->

<!-- END BEADS CODEX SETUP -->