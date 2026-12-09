# Codex engineering harness

The default Codex CLI session uses GPT-6.1 Terra at high reasoning effort. Simple work stays in the root session. Delegation starts with the lowest suitable role and has a ceiling of two concurrent subagents and one level of delegation. Existing sandbox, approvals, authentication, trusted projects, desktop integrations and security-specific settings are preserved.

## Models and roles

| Profile | Root model | Reasoning effort |
| --- | --- | --- |
| `ultra-economy` | `gpt-6-luna` | `high` |
| `economy` (default) | `gpt-6.1-terra` | `high` |
| `balanced` | `gpt-6.2-sol` | `high` |
| `deep` | `gpt-6.2-sol` | `xhigh` |
| `frontier` | `gpt-6.2-astra` | `high` |

| Role | Model and effort | Shell sandbox | Scope |
| --- | --- | --- | --- |
| `explorer` | Luna / medium | Read-only | Targeted discovery and evidence |
| `executor` | Luna / high | Workspace write | Bounded changes and tests |
| `advanced_executor` | Terra / medium | Workspace write | Complex implementation or failed verification |
| `reviewer` | Sol / high | Read-only | Independent correctness and regression review |
| `reasoner` | Sol / xhigh | Read-only | Diagnosis and architecture |
| `deep_reasoner` | Astra / high | Read-only | Exceptional unresolved complexity |

Profiles layer `<name>.config.toml` over the user configuration and affect the root model and reasoning effort. Named agent files keep their own model and reasoning settings. The unqualified spawn defaults are Luna and medium. Codex enforces the configured thread limit, delegation depth, and shell sandbox. Assigned write paths inside a writable workspace and restrictions on MCP writes are instructions to the model. MCP servers run as separate processes with their own permissions.

Escalate after at most two distinct attempts at a tier or when the complexity is clear up front. The root sets the scope, evaluates evidence, and verifies work. Agents brief the root on findings and blockers, then close.

## Install and daily use

Run the installer as the user who will use Codex, from a checkout you intend to keep. It detects macOS Intel, macOS Apple Silicon, or Ubuntu amd64/arm64. It reuses compatible Python, Node.js and Codex CLI installations and provisions missing runtimes under `harness/runtime/`. Existing Codex authentication is reused. On a fresh machine, run `codex login` after installing the CLI if you want to use an authenticated session.

```sh
./harness/install.sh --dry-run
./harness/install.sh

# Ubuntu with missing apt prerequisites, or Intel Mac with missing Homebrew build dependencies.
./harness/install.sh --system-deps

# Existing Zsh wrapper with profile aliases.
./harness/install.sh --zshrc "${ZDOTDIR:-$HOME}/.zshrc"

# Add the launcher directory to this shell if needed.
export PATH="$HOME/.local/bin:$PATH"

codex --profile economy
codex-ultra-economy
codex-economy
codex-balanced
codex-deep
codex-frontier

ai-harness-doctor
ai-harness-doctor --json
ai-harness-doctor --repo /path/to/indexed/repository
ai-harness-update --dry-run
ai-harness-update

python3 harness/smoke.py --tinygrad /path/to/tinygrad
```

On Ubuntu, `--system-deps` uses sudo and apt for missing Git, curl, CA certificates and `libatomic1`. On Intel macOS, the source build of Serena's cryptography dependency requires Xcode Command Line Tools, Rust, pkgconf and OpenSSL. Install the Xcode tools with `xcode-select --install` if needed. If Homebrew is available, `--system-deps` can install the remaining build dependencies. On Apple Silicon under Rosetta, the script restarts in native arm64 mode.

The installer verifies SHA-256 digests for downloaded binaries, uses npm without lifecycle scripts, and installs the Python applications into separate uv environments. Intel macOS uses Basic Memory's compatible Python 3.13 environment. Existing registrations with conflicting commands are reported for a manual merge. `--dry-run` makes no writes and needs no network. Use `--use-installed` when the required runtimes and tools are already present. The lower-level installer remains available as `python3 harness/harness.py install` for pre-provisioned environments.

The installed Zsh wrapper still sets `DOTSH_AGENT=1`. Profile executables also work from a non-interactive process and preserve an inherited value. Managed commands and the three cross-client skills are linked from `~/.local/bin` and `~/.agents/skills`. On Windows use the existing Python command entry points and Codex profiles directly if user symlinks are unavailable.


## Tool selection and settings

| Setting or tool | Effect |
| --- | --- |
| Root `model`, `model_reasoning_effort` | Terra, high. Select another root through a profile when needed. |
| `agents.max_concurrent_threads_per_session = 2`, `agents.max_depth = 1` | Caps open subagents and prevents recursive delegation. |
| Agent `sandbox_mode` | Read-only shell for discovery, review and diagnosis. Workspace write for implementation. |
| RTK | Explicit command prefix for supported verbose output. Preserve native commands for structured data, exact errors, interactive rendering and unsupported operations. `rtk gain --format json` reports RTK statistics. |
| Context Mode | One MCP registration. On-demand log indexing and search through `ctx_index` and `ctx_search`. Use a separate source label and narrow queries. Its store is in the managed runtime. |
| Serena | Codex context, project from working directory, dashboard disabled, local uv cache. Use definition and reference lookup, and request only the required language server. In desktop sessions, activate the intended project explicitly when required. |
| CodeGraph | Initialize specific repositories with `codegraph init`. Put `.codegraph/` in `.git/info/exclude` or the project ignore file. Use `codegraph status` and `codegraph sync` after source changes. The MCP watcher, daemon and telemetry are disabled. Verify important graph edges against source. |
| Basic Memory | Local MCP and local SQLite state. Codex and OpenCode read the same Markdown projects. |
| `features.code_mode = false` | Experimental native feature stays off. Use `codex exec --enable code_mode …` for one run and `--disable code_mode` for the control. |
| Superpowers | The upstream verification-before-completion skill is installed for explicit invocation. It has no additional skill dependency. The full bootstrap, automatic hooks and other workflow skills are absent. |

Native search comes first for simple reads. Serena suits language-aware navigation and precise edits. CodeGraph suits structural call paths and change impact. Context Mode and RTK serve different output paths. Apply one reduction mechanism per result and retain exact diagnostics when the reduction could hide useful evidence.

RTK has no rewrite hook. Context Mode uses the standalone MCP route because the native plugin bundles automatic interception and separate trust configuration. Any existing unrelated Codex hooks remain in place. The upstream Context Mode doctor expects its full hook integration and can report missing hooks in this configuration. The harness doctor tests MCP initialization and tool discovery directly. Native Codex memory settings were preserved. Basic Memory is the shared source of truth for durable project knowledge.

## Set up and use the tools in a project

Install the harness once as described above, then open a fresh Codex session in the repository. The MCP servers and skills are registered for the user; you do not need to install or register them again in each repository. Replace the example paths and names below with your own. The managed command launchers are in `~/.local/bin`; ensure that directory is on `PATH` and use those launchers so they select the harness configuration.

```sh
cd /path/to/repository
ai-harness-doctor --repo "$PWD"
codex
```

The doctor checks server initialization and discovery; it does not prove that a particular language server or project query works. An absent CodeGraph index is reported as skipped until it is initialized below.

### Serena: definitions and references

Start Codex from the repository root. Serena normally picks up the working directory; in a desktop session, or if the wrong project is active, ask it to activate the repository by absolute path. No CodeGraph index is required. Serena may create project configuration and may need a language server and its runtime for the language in question. Check the language server status if a lookup fails; see troubleshooting below.

Example prompt:

> Activate `/path/to/repository` in Serena. Find the definition of `function_name` and its references, and report the file paths and lines. Verify a representative reference against the source.

Onboarding and Serena's own project memories are optional; activation and symbol lookup can be used without creating them. The harness uses Basic Memory for shared durable knowledge.

### CodeGraph: call paths and impact

Initialize an index once per selected repository and keep it out of Git. The local-only option keeps the index private to this checkout:

```sh
cd /path/to/repository
codegraph init --local-only
codegraph status
git check-ignore .codegraph/.gitignore

# After source changes, before relying on the graph:
codegraph sync
codegraph status
codegraph callers function_name
codegraph callees function_name
codegraph impact function_name
```

Alternatively, follow the existing project policy for ignoring `.codegraph/`, for example with `.git/info/exclude`. The configured MCP server has its watcher disabled, so sync after changes. Check important edges against the source: the graph is an aid, not proof of runtime behavior.

Example prompt:

> Use CodeGraph for `/path/to/repository` to trace callers of `function_name` and identify potentially affected code. Check the index is current and verify the important edges in the source.

### Basic Memory: shared project notes

The installer creates `global`, `lig`, and `dotfiles-nomad`. For another project, register a separate Markdown directory once, using a unique project name:

```sh
basic-memory project list --local
mkdir -p "${XDG_DATA_HOME:-$HOME/.local/share}/ai-memory/projects/my-project"
basic-memory project add my-project "${XDG_DATA_HOME:-$HOME/.local/share}/ai-memory/projects/my-project" --local
basic-memory project list --local
```

Use the harness `basic-memory` launcher to access the same local configuration as the MCP server. Restart a session if it does not see a newly registered project. Specify the memory project explicitly when searching or writing; it is separate from the source checkout. Keep secrets out of notes and check potentially stale findings against the repository. Use a single writer when sharing the store across clients.

Example prompt:

> Search Basic Memory project `my-project` for decisions about authentication, then check relevant claims against this repository. Cite the source files and do not write a new note.

To test a write, explicitly ask for a temporary note in `my-project`, read it back in a fresh session, and ask for its removal after verification.

### Context Mode and RTK: reduce verbose output

Neither requires per-project initialization. Context Mode can index a specific large local log and search it by a distinct source label. RTK is an explicit command prefix; it does not automatically intercept commands. Keep the original log or command output for exact diagnostics, and avoid using reduced output for interactive terminal checks or structured data that must remain intact.

```sh
rtk git status
rtk gain --format json
```

Example prompts:

> Use Context Mode to index `/path/to/build.log` as `my-project-build`, search for the first compiler error and its context, and report the exact diagnostic from the original log.

> Run `rtk git status` in this repository and summarize the changes. Preserve any existing edits.

### Skills and a quick end-to-end check

The shared skills are available after installation; call them explicitly when useful. For example, ask `$code-intelligence` to trace a call path, `$context-management` to investigate a large log, or `$memory-management` to search the project's notes. `$verification-before-completion` is available for an explicit verification pass. Skills guide the assistant; they do not themselves initialize a CodeGraph index or register a Basic Memory project.

For a quick check, choose a real symbol in the repository and run the Serena and CodeGraph prompts above. Confirm the returned paths and references in the source. Use `ai-harness-doctor --repo "$PWD"` for configuration diagnostics; `python3 harness/smoke.py --tinygrad /path/to/tinygrad`, run from the harness checkout, performs the separate functional checks described in [VALIDATION.md](VALIDATION.md). These examples do not establish that every language or client integration has been tested.

## Shared memory and skills

Projects live under `${XDG_DATA_HOME:-~/.local/share}/ai-memory/`.

- `global/` contains preferences, conventions, lessons and architecture folders.
- `projects/lig/` and `projects/dotfiles-nomad/` contain repository-specific notes.
- `.state/` contains Basic Memory project configuration, logs and its local database.

Use the project explicitly. Search project memory and consult global notes as needed. Check stale claims against source. Root writes durable, verified knowledge after checking for duplicates. Subagents retrieve and propose updates. Use one writer across Codex and OpenCode. Simultaneous independent writes have not been validated. Avoid placing the active SQLite files on a network share. A future NAS-hosted server can import or index the Markdown project folders and expose the same projects through its supported MCP transport.

The custom skills are `$context-management`, `$memory-management`, and `$code-intelligence`. Their descriptions enable relevance-based selection. Use `$verification-before-completion` for explicit Superpowers verification.

## OpenCode and oh-my-opencode-slim

Installation generates `opencode.fragment.json` in this directory using the actual executable paths and Basic Memory state directory. Merge its `mcp` entries by server name into the existing OpenCode v1 configuration. Keep existing provider authentication and Slim plugin configuration. If a server name already exists, reconcile it with the fragment instead of registering another copy. The shared skill directories are available to OpenCode v1. The Superpowers implicit-invocation policy is Codex-specific.

Run `opencode mcp list` after merging. From sessions in each client, read the same known note by explicit project and identifier. If using a dedicated smoke note, have one client write it, validate the same contents in the second, and remove it from the writer. OpenCode was absent from the test host, so the fragment is delivered for integration and live interoperability remains pending.

## Benchmarks

```sh
ai-harness-benchmark --repo /path/to/repo --revision HEAD \
  --mode isolated --stages all --workloads search --dry-run

ai-harness-benchmark --repo /path/to/repo --revision HEAD \
  --mode cumulative --stages baseline,rtk --model gpt-6.1-terra \
  --effort high --repeat 2 --output /tmp/harness-ab-01
```

Each run uses a separate local clone pinned to the same resolved commit, one model, one reasoning effort and the same workload prompt. A stage adds tool registration or tool-use instructions. The baseline uses `--ignore-user-config` and passes no optional MCP registrations. Codex built-ins, home-scoped discovery and host caching can still affect results. CodeGraph indexing time is recorded separately when its stage is used. Use `--log-file` with the large-log workload, or `--prompt-file` for one controlled workload with known expected output. `--check-command` runs an explicit local correctness check after each completed session. Keep source and raw logs private and use trusted repositories for checks.

The output directory must be empty. It receives JSON, CSV, raw events, stderr and implementation changes for review. Reports distinguish cached and uncached input, output and reasoning tokens when emitted, tool calls, observed delegations and elapsed time. Missing usage fields remain null. Runtime event counts reflect only visible events. The default uses ephemeral sessions without delegation. Use `--allow-delegation` to create fresh persisted Codex sessions and collect delegation events. Six or fewer runs can be started directly. Larger suites require `--confirm-large`. Dry-run consumes no subscription usage. Use multiple repeats, check actual tool invocation and compare correctness before drawing conclusions. Subscription quota is not a token counter.

## Tested versions and evidence

Codex CLI 0.166.0, Node 26.8.1, npm 11.19.0, uv 0.13.13, RTK 1.3.0 OSS, Context Mode 2.2.11, Serena 2.1.0, CodeGraph 1.6.7, Basic Memory 1.0.0, and the Superpowers skill from v7.0.2. Basic Memory 1.1.0 requires a FastEmbed dependency range with no compatible ONNX Runtime wheel for Intel macOS. This host uses local Python 3.13, FastEmbed 0.9.0 and ONNX Runtime 1.23.2. It does not configure cloud or paid embedding providers.

The local tool tests and subscription test artifacts are in `harness/runtime/validation/`. The native doctor validates configuration and the local entitlement catalog. A catalog entry confirms availability advertised to the client. Successful live use is separate evidence. See [VALIDATION.md](VALIDATION.md) for individual results.

## Troubleshooting and rollback

- If Node disappears after an upgrade, regenerate the managed MCP command paths using the current Node install. The installer reports an existing command mismatch so external or user-managed servers are never silently taken over.
- If Serena finds a project but its language server fails, check `harness/runtime/serena/logs`. A project can require extra runtimes, package downloads or language-server setup. Python was tested with Pyright. Java, Rust, JavaScript and TypeScript language servers were not exercised.
- If a mutable memory command fails from an outer managed sandbox, run the diagnostic from a user shell whose permissions allow the configured store. Keep the Codex approval and sandbox settings.
- The legacy offsec agent file lacks metadata required by Codex's standalone role scanner. The existing explicit role and disabled Kali configuration were preserved. The scanner can emit a warning when a session loads the legacy file.
- The original pre-change backup is `../harness-backup.0MihhpOG/`. Restore `config.toml`, `AGENTS.md`, and the four existing agent TOMLs from it after reviewing changes made since the backup. The first install backup `../harness-backup.hhm_4eak/` contains a manifest and the original Zsh file. Copy from the manifest entry that names the Zsh file back to that path.
- To fully remove the harness, also remove the two newly added agent TOMLs, the five profile overlays and the launcher and skill symlinks that point into this harness. Preserve the shared Markdown store and its state unless you separately decide to remove it. Start a fresh Codex session after restoring settings.

## Upstream references

- [Codex configuration](https://developers.openai.com/codex/config-reference), [subagents](https://developers.openai.com/codex/subagents), and [skill discovery](https://developers.openai.com/codex/skills)
- [RTK source](https://github.com/rtk-ai/rtk) and [uv releases](https://github.com/astral-sh/uv/releases)
- [Context Mode Codex integration](https://github.com/mksglu/context-mode/blob/main/docs/install/codex.md)
- [Serena](https://github.com/oraios/serena) and [CodeGraph](https://github.com/colbymchenry/codegraph)
- [Basic Memory](https://github.com/basicmachines-co/basic-memory) and [Superpowers](https://github.com/obra/superpowers)
- [OpenCode v1 MCP](https://opencode.ai/v1/docs/mcp-servers/) and [skills](https://opencode.ai/v1/docs/skills/)
