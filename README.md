# My Codex Config

A native Codex development environment combining specialized agents, semantic code intelligence, persistent project knowledge, structured engineering workflows, and local observability.

The goal is to make Codex effective across real software projects without replacing its native runtime with a third-party orchestration harness. Small changes remain small; substantial engineering work benefits from explicit specifications, task dependencies, specialized delegation, and independent verification.

## Features

- **Native multi-agent orchestration:** six operational roles and one planned role with explicit model, reasoning and sandbox settings.
- **Execution presets:** seven configurations ranging from lightweight direct execution to deeper reasoning and an experimental free provider.
- **Code intelligence:** semantic discovery, symbol navigation, targeted editing, dependency analysis and change-impact assessment.
- **Engineering workflows:** product standards, functional specifications, technical planning, persistent task tracking, debugging and test-driven development.
- **Persistent knowledge:** project memory, historical decisions and session context, with separate responsibilities for each storage system.
- **Context efficiency:** targeted retrieval, command-output reduction and selective delegation instead of indiscriminate tool use.
- **Observability:** local, read-only telemetry for agent activity, model settings, token usage and historical reports.
- **Security engineering:** planned OffSec integration; not implemented.

## Architecture

```mermaid
flowchart TD
    U[Developer] --> C[Native Codex CLI]
    P[Execution presets] --> C
    G[Global policy, skills and hooks] --> C
    C --> A[Native specialized agents]
    C --> T[Tools and plugins]
    A --> T
    T --> I[Code intelligence]
    T --> W[Engineering workflow]
    T --> M[Memory and context]
    T --> R[Documentation and output reduction]
    I --> I1[Serena / Semble / Code Review Graph]
    W --> W1[Agent OS / Superpowers / Beads + Dolt]
    M --> M1[MemPalace / Context Mode]
    R --> R1[Context7 / RTK]
    C -. Local telemetry .-> O[Codex Watch / Metrics]
```

Codex remains responsible for task execution, native delegation, permissions and final verification. The integrations provide complementary capabilities rather than competing orchestration layers. No OpenCodex, Oh My Codex or custom runtime harness is required.

## Integrated tools

| Tool                  | Responsibility                                                              | Integration                               |
| --------------------- | --------------------------------------------------------------------------- | ----------------------------------------- |
| Serena                | Symbol navigation, references, semantic editing and repository orientation  | MCP                                       |
| Semble                | Semantic discovery when relevant files or symbols are unknown               | MCP and skill                             |
| Code Review Graph     | Dependency analysis, change impact, regression risk and test discovery      | MCP                                       |
| Context7              | Current external library and framework documentation                        | Remote MCP with OAuth                     |
| Agent OS              | Product direction, approved standards and functional specifications         | Global skills                             |
| Superpowers           | Brainstorming, implementation planning, debugging, TDD and review workflows | Native plugin, when installed and enabled |
| Beads + Dolt          | Persistent executable tasks, dependencies and operational handoffs          | CLI, skill and hooks                      |
| MemPalace             | Durable project knowledge, decisions and historical context                 | Native plugin and CLI                     |
| Context Mode          | Context-efficient execution, retrieval and session continuity               | Native plugin                             |
| RTK                   | Command-output reduction and usage statistics                               | CLI and hook                              |
| Kali MCP              | Planned security assessment tooling                                         | Disabled; not implemented                 |
| Codex Watch / Metrics | Local agent and token telemetry                                             | Standalone Python utilities               |

The global policy defines ownership boundaries to avoid duplicating specifications, plans, tasks and memory across integrations. Tools are selected according to the task, not invoked simply because they are available.

## Specialized agents

| Role                | Model           | Reasoning | Sandbox         | Responsibility                                          |
| ------------------- | --------------- | --------- | --------------- | ------------------------------------------------------- |
| `explorer`          | `gpt-6-luna`    | medium    | read-only       | Targeted repository discovery                           |
| `executor`          | `gpt-6-luna`    | high      | workspace-write | Bounded implementation and verification                 |
| `advanced_executor` | `gpt-6.1-terra` | medium    | workspace-write | Complex implementation and recovery                     |
| `reviewer`          | `gpt-6.2-sol`   | high      | read-only       | Independent correctness, security and regression review |
| `reasoner`          | `gpt-6.2-sol`   | xhigh     | read-only       | Difficult diagnosis and architectural decisions         |
| `deep_reasoner`     | `gpt-6.2-astra` | high      | read-only       | Exceptional unresolved or high-risk decisions           |
| `offsec`            | `gpt-6.2-sol`   | high      | workspace-write | Planned only; not implemented                           |

Substantial tasks may use sequential or parallel delegation. Independent reviewers must not review their own implementations. Simple tasks are handled directly. Model availability and delegation remain subject to the active Codex runtime and account permissions.

## Execution presets

| Preset          | Model               | Reasoning | Intended use                                                    |
| --------------- | ------------------- | --------- | --------------------------------------------------------------- |
| `minimal`       | `gpt-6-luna`        | low       | Direct, lightweight tasks; agents and Superpowers disabled      |
| `ultra-economy` | `gpt-6-luna`        | high      | Lower-tier model with more reasoning                            |
| `economy`       | `gpt-6.1-terra`     | high      | Routine engineering work                                        |
| `balanced`      | `gpt-6.2-sol`       | high      | Substantial development and analysis                            |
| `deep`          | `gpt-6.2-sol`       | xhigh     | Difficult technical problems                                    |
| `frontier`      | `gpt-6.2-astra`     | high      | Exceptional reasoning-intensive work                            |
| `free`          | `z-ai/glm-5.3:free` | high      | Experimental OpenRouter profile; agents and web search disabled |

These are configured model identifiers, not guarantees of availability, cost or performance. The free profile has not been validated. Agent definitions have their own model settings; selecting an orchestrator preset does not imply that every agent uses that model.

### Model matrix by profile

Each cell shows the configured model and reasoning effort. Agent models are fixed in the role definitions; no profile overrides them. Disabled profiles cannot delegate. OffSec is excluded because it is not implemented.

| Profile       | Orchestrator               | explorer              | executor            | advanced_executor        | reviewer             | reasoner              | deep_reasoner          |
| ------------- | -------------------------- | --------------------- | ------------------- | ------------------------ | -------------------- | --------------------- | ---------------------- |
| minimal       | `gpt-6-luna` / low         | Disabled              | Disabled            | Disabled                 | Disabled             | Disabled              | Disabled               |
| ultra-economy | `gpt-6-luna` / high        | `gpt-6-luna` / medium | `gpt-6-luna` / high | `gpt-6.1-terra` / medium | `gpt-6.2-sol` / high | `gpt-6.2-sol` / xhigh | `gpt-6.2-astra` / high |
| economy       | `gpt-6.1-terra` / high     | `gpt-6-luna` / medium | `gpt-6-luna` / high | `gpt-6.1-terra` / medium | `gpt-6.2-sol` / high | `gpt-6.2-sol` / xhigh | `gpt-6.2-astra` / high |
| balanced      | `gpt-6.2-sol` / high       | `gpt-6-luna` / medium | `gpt-6-luna` / high | `gpt-6.1-terra` / medium | `gpt-6.2-sol` / high | `gpt-6.2-sol` / xhigh | `gpt-6.2-astra` / high |
| deep          | `gpt-6.2-sol` / xhigh      | `gpt-6-luna` / medium | `gpt-6-luna` / high | `gpt-6.1-terra` / medium | `gpt-6.2-sol` / high | `gpt-6.2-sol` / xhigh | `gpt-6.2-astra` / high |
| frontier      | `gpt-6.2-astra` / high     | `gpt-6-luna` / medium | `gpt-6-luna` / high | `gpt-6.1-terra` / medium | `gpt-6.2-sol` / high | `gpt-6.2-sol` / xhigh | `gpt-6.2-astra` / high |
| free          | `z-ai/glm-5.3:free` / high | Disabled              | Disabled            | Disabled                 | Disabled             | Disabled              | Disabled               |

## Installation

### Platform status

| Platform            | Status                                                                       |
| ------------------- | ---------------------------------------------------------------------------- |
| macOS Intel         | Recorded validation baseline (Codex 0.177.4, December 15, 2026)              |
| macOS Apple Silicon | Intended target; not independently validated                                 |
| Ubuntu / Linux      | CLI 0.178.0 and ChatGPT login verified; integration installation in progress |

### Prerequisites

The recorded setup uses Git, curl, tar, zstd, lsof, Python, uv, Node.js/npm and Bun, plus the native tools listed above. Consult [INSTALL.md](INSTALL.md) for the recorded versions and integration setup.

Mise is a supported runtime management approach, not an architectural requirement. Compatible existing runtimes, native package managers and standalone installers are valid alternatives. The installation guide provides alternative runtime paths. Linux and Apple Silicon execution still require validation.

### Quick start

1. Obtain a local copy of this repository in a staging directory, separate from your active Codex home.
2. Follow [INSTALL.md](INSTALL.md) to install Codex, runtime dependencies, tools and plugins. Do not blindly copy the macOS configuration to Linux.
3. Adapt machine-specific executable paths, environment variables, desktop integrations, project trust entries and hook configuration. Preserve existing configuration and data before merging changes.
4. Authenticate Codex and any required external providers or MCP services.
5. Follow [TESTS.md](TESTS.md) to verify integrations before using production repositories.
6. Prepare your first repository using [PROJECT-WORKFLOW.md](PROJECT-WORKFLOW.md).

After installation and configuration deployment, start with the lightweight profile:

```bash
codex --version
codex login status
codex --no-daemon -p minimal
```

For substantial development work, select an appropriate profile, for example:

```bash
codex --no-daemon -p economy
```

> **Installation limitation:** this snapshot is not a self-contained reproducible distribution. Exact reconstruction of the original private environment requires its backup. The installation guide describes a clean deployment without that backup; the MemPalace patch must be retrieved, checksum-verified and applied before memory hooks are enabled. The checked-in configuration also contains machine-specific paths. Do not overwrite an existing Codex home with this repository.

## Required MemPalace compatibility fix

MemPalace 3.12.0 requires the recorded PR #3001 patch for reliable Codex checkpoint message counting and extraction from `response_item` records. The fix is pinned to commit `8e7f6ead3975200597dbe551f751ad57bff2e98a`. See [INSTALL.md](INSTALL.md) for the checksum, backup, application procedure and regression acceptance criteria. The patch was downloaded on Ubuntu but is not yet tracked in the source commit or validated on that machine.

## Working with projects

This configuration is intended for both new and existing repositories. Project onboarding is separate from application scaffolding: installing a Java, Python or Node.js runtime does not initialize Codex's project integrations.

Before substantial work, inspect the repository and its existing configuration. Prepare the applicable code intelligence indexes, project memory, task tracking and engineering standards. Reuse existing state rather than recreating it, and verify each integration independently. Not every project needs every integration.

The engineering workflow is proportional to the task:

| Task                             | Workflow                                                                                            |
| -------------------------------- | --------------------------------------------------------------------------------------------------- |
| Small edit or read-only question | Direct execution and focused verification                                                           |
| Bug fix                          | Evidence-driven debugging, targeted implementation and regression checks                            |
| Substantial feature              | Requirements and standards, technical plan, persistent tasks, implementation and independent review |
| Architectural change             | Specification, impact analysis, explicit decisions, implementation and verification                 |
| Authorized security assessment   | Planned; not implemented                                                                            |

For substantial work, Agent OS owns functional specifications, Superpowers owns technical implementation planning, and Beads owns executable task state. MemPalace retains durable knowledge; Serena retains repository orientation. The orchestrator integrates results and verifies completion.

See [PROJECT-WORKFLOW.md](PROJECT-WORKFLOW.md) for the current project procedures. The guide still requires a dedicated, complete onboarding section covering every applicable integration.

## Monitoring

The optional monitoring utilities read local Codex telemetry without invoking models or modifying configuration. They can report agent trees, token usage, runtime model settings, quota observations and historical statistics.

From the repository root:

```bash
python3 other_tools/codex-watch.py live --today --dashboard
python3 other_tools/codex-watch.py stats --today --group-by model
python3 other_tools/codex-metrics.py --days 7
```

Keep the Python utilities together because they share a telemetry engine. Runtime model settings are not proof of the model actually serving a request; the monitor distinguishes available evidence from unknown attribution.

See [metrics documentation](other_tools/codex-metrics.md) for additional information. Detailed Codex Watch documentation is preserved separately in [CODEX-WATCH.md](CODEX-WATCH.md).

## Repository layout

```text
.
├── README.md                 # Project overview
├── AGENTS.md                 # Global engineering and orchestration policy
├── config.toml               # Native Codex configuration snapshot
├── *.config.toml              # Execution presets
├── hooks.json                # Lifecycle and tool hooks
├── agents/                   # Specialized native agent definitions
├── skills/                   # Local workflow skills
├── global-agents/skills/     # Global skill snapshot
├── rules/                    # Command execution rules
├── scripts/                  # Skill synchronization and backup utilities
├── other_tools/              # Standalone telemetry and auditing tools
├── INSTALL.md                # Installation and integration setup
├── PROJECT-WORKFLOW.md       # Project procedures and development workflow
├── TESTS.md                  # Manual acceptance scenarios
├── VALIDATION.md             # Recorded validation evidence and limitations
├── RESTORE.md                # Private backup restoration
├── RTK.md                    # RTK operational guidance
└── CODEX-WATCH.md            # Detailed telemetry reference
```

## Documentation

| Guide                                   | Purpose                                                                 |
| --------------------------------------- | ----------------------------------------------------------------------- |
| [Installation](INSTALL.md)              | Runtime dependencies, tools, plugins and configuration deployment       |
| [Project workflow](PROJECT-WORKFLOW.md) | Project preparation and engineering procedures                          |
| [Global agent policy](AGENTS.md)        | Tool ownership, delegation, memory and verification rules               |
| [Testing](TESTS.md)                     | Current manual integration and acceptance scenarios                     |
| [Validation](VALIDATION.md)             | Observed results and known verification gaps                            |
| [Backup and restoration](RESTORE.md)    | Recovering a private environment without overwriting incompatible state |
| [RTK](RTK.md)                           | Command-output reduction guidance                                       |
| [Codex Watch](CODEX-WATCH.md)           | Live telemetry and historical reporting reference                       |

## Validation and limitations

The recorded Intel macOS baseline reports successful functional checks for several MCP integrations, memory recall, sequential and parallel delegation, and an integrated development workflow. These are historical observations documented in [VALIDATION.md](VALIDATION.md), not newly executed tests of this repository snapshot.

Outstanding work includes clean Linux and Apple Silicon installation, portable configuration deployment, project onboarding documentation, automated regression tests, free-provider validation and independent restore testing. The recorded workflow did not fully demonstrate every approval gate or red/green TDD sequence.

## Privacy and configuration safety

Keep credentials, OAuth tokens, private backups, session transcripts, memory databases and personal project data out of version control. Review configuration snapshots and telemetry exports for machine-specific paths and identifiers before sharing them.

Preserve existing data when migrating. Do not restore incompatible plugin caches, overwrite real directories with symbolic links, or reuse machine-specific hook trust records without verification. Respect Codex sandbox and approval settings.

## Project status

This repository is an evolving configuration reference, not yet a fully portable installer. Its objective is a reproducible native Codex environment with documented integration boundaries, predictable workflows and evidence-based verification across supported platforms.
