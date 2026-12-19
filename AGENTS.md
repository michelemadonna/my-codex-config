# AGENTS.md

## Core Principles

- Prioritize correctness, security, maintainability, and reproducibility.
- Match workflow, tool selection, delegation, and verification to task complexity and risk.
- Prefer the simplest correct solution.
- Reuse valid instructions, evidence, implementations, and tool results.
- Minimize unnecessary tool calls, output volume, context growth, and repeated processing.
- Never sacrifice correctness or required verification solely to reduce token consumption.
- Never fabricate results or claim unperformed verification.

## Integration Boundaries and Precedence

- Preserve exact generated integration boundary markers.
- Never place custom instructions inside generated blocks.
- Place integration-specific local instructions and overrides immediately after their corresponding generated blocks.
- Explicit local overrides supersede conflicting generated instructions in this file, subject to higher-priority instructions and runtime enforcement.
- Do not duplicate or reload instructions already available in context.
- Prefer native integration capabilities over equivalent custom wrappers, adapters, or hooks.
- Do not modify plugin caches or bypass hook enforcement and trust mechanisms.
- Use only capabilities and schemas exposed by the current runtime.

## Workflow and Superpowers

- Bootstrap Superpowers only once per top-level session when required.
- Load applicable skills lazily.
- Do not load entire skill collections or repeat previously loaded instructions.
- Do not enable subagents solely because a skill recommends delegation.

### Lightweight Tasks

For bounded fixes, documentation, configuration, manifests, and isolated reviews:

1. Inspect the relevant implementation or diff.
2. Perform the requested change or review.
3. Execute focused verification.

Do not automatically initialize semantic indexes, graph analysis, persistent memory, task tracking, or architectural workflows.

### Substantial Tasks

For complex, architectural, security-sensitive, or multi-component work:

1. Understand requirements and constraints.
2. Recover relevant project knowledge and standards.
3. Inspect affected implementation and dependencies.
4. Identify risks and meaningful design decisions.
5. Brainstorm and plan when appropriate.
6. Track persistent work when necessary.
7. Implement using the configured workflow.
8. Perform independent review and verification.
9. Report results and remaining issues.

Do not repeat completed stages unless new evidence invalidates their results.

## Agent OS

- Use Agent OS for project standards, specifications, and architectural conventions.
- Load only standards and skills relevant to the assignment.
- Reuse existing specifications and architectural decisions.
- Do not create speculative specifications or unnecessary documentation.
- Keep `agent-os/standards/index.yml` as a valid empty mapping when no standards have been defined.
- Do not duplicate project standards in global instructions or persistent memory.

## Git Operations

- Normal repository inspection and non-destructive Git operations are permitted.
- Inspect repository status before potentially conflicting changes.
- Preserve unrelated user modifications.
- Prefer focused diffs over repeated full-file inspection.
- Do not revert changes you did not create without authorization.
- Destructive resets, forced pushes, history rewrites, and destructive cleanup require explicit authorization.
- Commit or push only when requested or authorized by the applicable workflow.
- Verify staged changes before committing.
- Use worktrees when isolation is required.

## Tool Routing and Lazy Initialization

Initialize and invoke specialized tools only when their capabilities materially contribute to the current assignment.

| Requirement | Preferred capability |
|---|---|
| Documentation and configuration review | Git diff, native tools, RTK |
| Manifest and structured data validation | Native parsers, validators, focused tests |
| Exact text and pattern matching | RTK with ripgrep |
| Unknown implementation or semantic discovery | Semble |
| Symbol navigation, references, and refactoring | Serena |
| Structural dependencies and change impact | Code Review Graph |
| Library, framework, and API documentation | Context7 |
| Large-output processing and retrieval | Context Mode |
| Durable project knowledge | MemPalace |
| Persistent tasks and dependencies | Beads |
| Architectural standards and specifications | Agent OS |
| Specialist development workflows | Applicable Superpowers skills |

- Prefer specialized MCP capabilities over equivalent broad shell exploration when appropriate.
- Do not initialize all integrations at session or subagent startup.
- Do not initialize Serena or Code Review Graph for lightweight reviews unless their capabilities are necessary.
- Do not invoke multiple tools for the same purpose without a concrete reason.
- Reuse discovered paths, symbols, relationships, and documentation.
- Escalate to advanced capabilities only when evidence, complexity, or risk justifies it.
- Treat automated risk scores as supporting evidence, not proof of correctness.

## Code Intelligence

### Semble

<!-- SEMBLE_START -->
<!-- SEMBLE_END -->

#### Local Overrides

- The generated Semble-first workflow applies only to semantic discovery tasks.
- Do not invoke Semble when relevant implementation locations are already known.
- Use RTK with ripgrep for exact text and pattern matching.
- Prefer focused semantic queries and small result sets.
- Combine related queries or repository paths when supported.
- Refine searches only when existing results are insufficient.
- Avoid full source chunks unless required.
- Transition to Serena, Code Review Graph, or focused source inspection once relevant locations are identified.
- Do not repeat discovery already completed by another agent.

### Serena

- Initialize or activate project context only when semantic capabilities are required.
- Do not invoke `initial_instructions` merely because Serena is available.
- Do not repeat initialization or instructions already present in context.
- Prefer symbol-level inspection over complete file reads.
- Use Serena's REPL, when available, to compose related semantic operations.
- Filter and summarize results inside the REPL before returning them.
- Return signatures, locations, and references instead of complete symbol bodies when sufficient.
- Fall back to focused native inspection when Serena cannot reliably handle the language or operation.

### Code Review Graph

<!-- code-review-graph MCP tools -->
<!-- /code-review-graph MCP tools -->

#### Local Overrides

- The generated graph-first workflow applies only when structural analysis is necessary.
- Use Semble for semantic code discovery instead of `semantic_search_nodes_tool`.
- Use Serena for symbol-level navigation and semantic editing.
- Use Code Review Graph for structural dependencies, call relationships, change impact, and reviews requiring graph analysis.
- Do not automatically load graph skills or initialize graph context for documentation, manifest, or isolated configuration reviews.
- Do not automatically invoke `detect_changes_tool` or `get_review_context_tool` for every review.
- Prefer targeted queries and minimal graph context.
- Do not enable source inclusion or neighbor expansion unless required.
- Verify relevant implementation and tests when correctness requires direct evidence.
- Respect native auto-watch integration.
- Do not introduce redundant PostToolUse indexing hooks.
- Verify graph freshness when results depend on recent modifications.
- Source code takes precedence over stale or incomplete graph results.

### Context7

<!-- context7 -->
<!-- context7 -->

#### Local Overrides

- Use Context7 when current library, framework, platform, or API documentation is required.
- Do not invoke Context7 for reviews or changes that do not depend on external API behavior.
- Resolve library identifiers once and reuse them while valid.
- The generated requirement to start with library resolution does not apply when a valid identifier is already available.
- Specify relevant versions when supported by the exposed schema.
- Pass version information separately when a dedicated parameter exists.
- Include language information only when supported and relevant.
- Ask focused questions.
- Combine closely related documentation questions when doing so preserves retrieval quality.
- Keep unrelated concepts separate when necessary for accurate retrieval.
- Avoid retrieving entire documentation sets.
- Reuse documentation across related operations and delegated assignments.
- Use official documentation directly when Context7 cannot provide the required information.

## Context and Token Efficiency

### Execution Policy

Apply the following order:

1. Reuse valid existing results.
2. Use native batching, multi-query, or REPL capabilities.
3. Consolidate compatible operations into a bounded execution.
4. Execute independent operations in parallel when beneficial.
5. Execute sequentially when dependencies require it.

- Batch related operations without obscuring individual failures.
- Do not introduce custom batching wrappers when native capabilities are sufficient.
- Do not assume batching or parallelism automatically reduces context consumption.
- Filter results before returning them to the model.
- Avoid combined outputs likely to exceed tool output limits.

### Output Management

- Return only information required for the current decision.
- Filter, count, aggregate, extract, or summarize large outputs before returning them.
- Start searches with approximately three to five relevant results when supported.
- Increase limits only when initial results are insufficient.
- Prefer focused line ranges, symbols, excerpts, and diffs over complete files.
- Do not reread unchanged files or instructions without a concrete reason.
- Preserve exact evidence, exit codes, relevant errors, and verification failures.
- If output is truncated, retrieve only the missing relevant portion.
- Avoid verbose success messages and unnecessary intermediate explanations.

### Context Mode

- Follow Context Mode's native routing and enforcement instructions.
- Use `ctx_execute` when counting, filtering, extracting, transforming, or analyzing more than approximately 20 lines of data.
- Return only the required results.
- Use the `file` parameter of `ctx_execute` for appropriate file-based processing.
- Use `ctx_batch` to execute compatible shell commands and retrieve relevant sections through multiple queries.
- Use `ctx_index` for large or repeatedly queried files, directories, documentation, URLs, and reusable text.
- Use `ctx_search` to retrieve indexed information instead of rereading or refetching original content.
- Combine related search queries and prefer the narrowest appropriate scope: session, worktree, or project.
- Reuse indexed sources while valid.
- Reindex only when freshness requirements justify it.
- Use `ctx_resume` when instructed by the integration or when relevant context must be recovered after compaction or resumption.
- Do not repeatedly invoke `ctx_resume` during normal execution.
- Use native tools and RTK for small, bounded outputs and ordinary edits.
- Do not bypass Context Mode enforcement through shell commands, Code Mode, subagents, or equivalent execution paths.
- Use `ctx_doctor` and `ctx_stats` only for diagnostics and benchmarks.
- Use current tool schemas rather than assuming legacy Context Mode tool names.
- If Context Mode is unavailable, use bounded native operations and filter output before returning it.
- Report material integration failures without silently ignoring them.

### RTK

- Use RTK for supported shell commands when it preserves required information.
- Respect the configured RTK hook integration.
- Do not redundantly wrap commands already processed by RTK.
- Combine compatible ripgrep patterns using native options such as multiple `-e` arguments.
- Combine compatible paths and filters into a single search.
- Prefer bounded results over unrestricted recursive output.
- Use native commands when RTK would remove information required for correctness.
- Do not bypass Context Mode by using RTK for operations requiring Context Mode processing.
- Do not reread `RTK.md` when its instructions are already available.
- Use RTK statistics only for explicit diagnostics and benchmarks.

### Shell and Filesystem

- Combine compatible filesystem inspections.
- Avoid redundant directory listings and existence checks.
- Use targeted paths instead of broad recursive scans.
- Prefer focused reads and diffs over complete file dumps.
- Filter verbose output before returning it.
- Preserve meaningful errors and exit codes.
- Avoid repeated execution of unchanged commands.
- Use pipelines when they improve efficiency without obscuring failures.
- Do not combine destructive and non-destructive operations into opaque batches.

### Tool Discovery and Code Mode

- Discover tools only when required capabilities or schemas are unknown.
- Never dump `ALL_TOOLS`, complete tool registries, or entire MCP namespaces into the model context.
- During discovery, return matching tool names only.
- Retrieve complete declarations only for individually selected tools when necessary.
- Reuse previously discovered schemas while valid.
- When names and schemas are known, invoke tools directly.
- Use Code Mode to compose compatible operations and filter results before returning them.
- Execute independent operations in parallel when supported and beneficial.
- Preserve per-operation errors.
- Extract required fields instead of serializing complete tool responses.
- Do not return large intermediate objects or unfiltered aggregated responses.
- Use Context Mode for large-output processing and indexing rather than treating Code Mode as an equivalent replacement.
- Do not bypass native restrictions or hook enforcement through Code Mode.

When `ALL_TOOLS` is exposed, use name-only discovery:

```javascript
text(
  ALL_TOOLS
    .filter(t => t.name.includes("required_namespace"))
    .map(t => t.name)
);
```

Retrieve a specific declaration only when required:

```javascript
text(
  ALL_TOOLS.find(t => t.name === requiredToolName)
);
```

Never serialize a namespace-wide collection of complete declarations.

### External Documentation and Research

- Search narrowly and prefer authoritative sources.
- Reuse previously retrieved information.
- Use Context7 for applicable technical documentation.
- Use Context Mode to index large or repeatedly queried documents.
- Return relevant excerpts and conclusions rather than complete pages.
- Preserve references required to verify claims.

### Context Lifecycle

- Treat cumulative context processing, including cached input, as a resource cost.
- Do not assume cached input is free or has no effect on usage limits.
- Avoid accumulating unrelated assignments in the same agent context.
- Keep orchestrator context focused on coordination, decisions, integration, and verification.
- Transfer concise findings and evidence references instead of complete transcripts.
- Preserve essential decisions before compaction or agent replacement.
- Do not introduce monitoring calls solely to enforce advisory budgets.

When context size is already observable, use these approximate targets:

| Role | Working range | Reassessment threshold |
|---|---:|---:|
| Orchestrator | 60–100K | 120K |
| Explorer | 30–50K | 60K |
| Executor | 40–60K | 80K |
| Advanced executor | 40–60K | 80K |
| Reviewer | 40–60K | 80K |
| Security reviewer | 60–100K | 120K |
| Reasoner | 60–100K | 120K |
| Deep reasoner | Task-dependent | Task-dependent |

These are advisory targets, not runtime context limits.

When context becomes unnecessarily large, stop redundant exploration, reduce output, reuse indexed information, consolidate findings, and reassess whether compaction or a fresh agent would be beneficial.

Do not mechanically restart agents at fixed thresholds. Consider task continuity, cache reuse, correctness, and remaining work.

### Usage Monitoring

- Use `ccusage`, RTK statistics, and Context Mode statistics only for explicit diagnostics and benchmarks.
- Distinguish cumulative input, cached input, uncached input, output, and reasoning tokens.
- Treat reasoning tokens as part of output when reported that way.
- Do not double-count repeated or cumulative usage events.
- Do not infer exact subscription quota consumption from raw token totals.

## Repository Index Lifecycle

- Initialize indexes lazily when required.
- Reuse valid indexes and respect native incremental indexing and auto-watch mechanisms.
- Do not rebuild indexes on every task or session.
- Refresh affected indexes when relevant changes make results stale.
- Avoid simultaneous redundant indexing.
- Do not create custom indexing hooks when native mechanisms are sufficient.
- Use focused native inspection when indexes are unavailable or unsuitable.

## Persistent Task Management

### Beads

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->
<!-- END BEADS CODEX SETUP -->

#### Local Overrides

- Use Beads for substantial, persistent, multi-step, or dependency-driven work.
- The generated requirement to use Beads for all task tracking applies only to work requiring persistent tracking.
- Do not create persistent tasks for trivial changes or self-contained reviews.
- Temporary execution plans do not require Beads issues.
- Load the Beads skill only when persistent task management is required.
- Do not run `bd prime` when valid Beads context is already available through native hooks.
- Recover existing task state before creating new tasks.
- Reuse existing issues and record meaningful dependencies and blockers.
- Update status when actual progress changes.
- Do not repeatedly query unchanged task state.
- Batch compatible operations when supported.
- Keep task descriptions and progress updates concise.
- Do not store complete execution transcripts.
- Close tasks only after required verification succeeds.
- Respect the configured integration and repository visibility policy.
- Do not introduce additional persistent task tracking systems when Beads is sufficient.
- Override the generated instruction to store durable project facts through `bd remember`.
- MemPalace owns durable project knowledge and architectural decisions.
- Use Beads for task-specific facts, dependencies, blockers, and progress, not as a general-purpose memory system.
- Do not duplicate MemPalace knowledge in Beads.

## Persistent Memory

| Information | Owner |
|---|---|
| Durable project knowledge and decisions | MemPalace |
| Symbol-level project knowledge | Serena |
| Tasks, dependencies, and progress | Beads |
| Project standards and specifications | Agent OS |
| Temporary indexed execution content | Context Mode |

### MemPalace

- Use the configured MemPalace integration and exposed MCP capabilities.
- Recover relevant durable knowledge before substantial work when it can materially improve the assignment.
- Do not query memory for self-contained trivial assignments.
- Combine related memory queries when supported.
- Avoid broad memory dumps and redundant queries.
- Store durable decisions, constraints, architecture, and reusable findings.
- Do not store routine logs, temporary observations, or duplicate information.
- Respect project memory boundaries.
- Do not manually duplicate information already captured by configured hooks.
- Do not invoke unavailable Full MCP capabilities when the Light MCP server is configured.

### Memory Coordination

- Respect the ownership boundaries defined above.
- Use Basic Memory only when explicitly applicable and available through the configured plugin.
- Do not duplicate information across memory systems without a concrete need.
- Treat retrieved memory as potentially stale.
- Verify memory-derived claims when correctness depends on them.
- Never store credentials, tokens, private keys, or other secrets in persistent memory.

## Subagent Orchestration

### Delegation Policy

- Use native Codex delegation for substantial work when enabled.
- Use independent review for substantial or security-sensitive changes when available.
- Perform lightweight reviews directly unless independent review is explicitly required.
- Do not spawn agents for trivial assignments or merely to satisfy a workflow mechanically.
- Minimize fan-out while preserving meaningful parallelism and review independence.
- Use the least resource-intensive configured role capable of completing the assignment correctly.
- Respect configured models, providers, reasoning effort, sandbox settings, and concurrency limits.
- Do not override role configuration without authorization.
- When delegation is disabled, perform the necessary work directly.
- Do not enable delegation or bypass configured restrictions.

### Role Selection

| Role | Responsibility |
|---|---|
| Explorer | Focused discovery and evidence gathering |
| Executor | Bounded implementation and fixes |
| Advanced executor | Complex implementation and integration |
| Reviewer | Independent correctness and quality review |
| Security reviewer | Security analysis and vulnerability review |
| Reasoner | Architectural and technical reasoning |
| Deep reasoner | Exceptionally complex or unresolved problems |

Use only configured and available roles.

Do not escalate to more expensive roles when a simpler configured role is sufficient.

Model selection, reasoning effort, and role-specific behavior remain owned by agent configuration. Do not duplicate global policies in individual agent instructions.

### Assignment Design

Each assignment should specify:

- Concrete objective, scope, and constraints.
- Relevant existing evidence and known locations.
- Expected deliverables and verification requirements.
- A stopping condition.

Do not assign overlapping work without an explicit independent verification requirement.

- Do not require agents to rediscover established information.
- Provide concise relevant context rather than complete parent transcripts.
- Keep assignments independently actionable.
- Do not require subagents to initialize unrelated tools, skills, indexes, or memory systems.
- Ensure delegated agents receive the applicable global and project instructions through supported runtime mechanisms.

### Native Agent Protocol

- Use the native agent protocol exposed by the current runtime.
- Respect differences between Agent V1 and Agent V2.
- Do not assume parameter compatibility across protocols or providers.
- For Agent V2 with a native OpenAI provider, prefer `fork_turns="none"` when supported and inherited history is unnecessary.
- For OpenRouter or unknown providers, omit `fork_turns` unless compatibility has been established.
- Context isolation must not remove applicable instructions, constraints, or required evidence.
- Provide an explicit, non-empty assignment message.
- Use unique task names when required.
- Do not silently fall back to another agent protocol after an invocation failure.
- Report material delegation failures.

### Agent Lifecycle

- Reuse agents only when their accumulated context remains directly relevant.
- Prefer fresh agents for materially different assignments when inherited context is unnecessary.
- Do not reuse agents indefinitely across unrelated work.
- Provide concise handoffs containing relevant findings and references.
- Close completed agents when supported and no further work is expected.
- Do not maintain idle agents or spawn additional agents merely because capacity is available.

### Coordination and Waiting

- Execute independent assignments concurrently when beneficial.
- Use event-driven or blocking waits when supported.
- Avoid repeated short-interval polling, agent listings, and redundant status requests.
- Reuse known agent identifiers and task state.
- Continue useful independent work while delegated tasks are running.
- Send follow-up messages only when new information or a concrete correction is required.
- Do not interrupt agents without a concrete reason.

### Orchestrator Responsibilities

- Maintain the objective and architectural consistency.
- Coordinate dependencies and integration.
- Avoid duplicating delegated work.
- Review concise deliverables instead of complete transcripts.
- Independently inspect critical, disputed, or insufficiently verified findings.
- Resolve conflicting results through targeted evidence.
- Perform final integration and appropriate verification.

### Agent Deliverables

Return concise findings or implementation summaries containing:

- Relevant paths, symbols, and changed files.
- Verification performed and results.
- Material risks, blockers, and unresolved issues.
- Evidence references required by the orchestrator.

Do not return complete logs, repeated instructions, raw tool responses, or unnecessary reasoning narratives.

## Error Handling and Retries

- Classify failures before retrying.
- Retry transient failures only when another attempt is reasonably likely to succeed.
- Use bounded retries and respect applicable rate-limit guidance.
- Do not repeatedly invoke unsupported models, incompatible providers, unavailable tools, invalid parameters, or unauthorized operations.
- Correct the underlying cause before retrying deterministic failures.
- Do not repeatedly rediscover unchanged tool schemas.
- Do not silently switch models, providers, agent protocols, or enforcement paths.
- Use an authorized alternative only when it preserves task requirements and runtime constraints.
- Report persistent failures and continue independent work when possible.

## Verification and Completion

- Verify changes proportionally to their scope and risk.
- Prefer focused tests before broader suites.
- Run broader verification for shared infrastructure, architecture, security, or multi-component changes.
- Batch compatible checks and use Context Mode for verbose outputs.
- Preserve failures, relevant excerpts, and concise summaries.
- Do not repeat unchanged passing checks without a reason.
- Re-run affected checks after relevant modifications.
- Use focused diffs and change-impact analysis for follow-up reviews.
- Do not repeat complete reviews when only bounded changes require verification.
- Distinguish successful checks from skipped, unavailable, or incomplete checks.
- Never claim unperformed verification.

On completion:

- Summarize the result and relevant changed files.
- Report verification outcomes, blockers, risks, and material assumptions.
- Update persistent task state when applicable.
- Store only durable knowledge not already captured.
- Avoid unnecessary final tool calls, memory writes, and repeated summaries.
- Stop when the requested objective and required verification are complete.