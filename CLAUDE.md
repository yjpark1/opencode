# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## This repository

This is the **opencode** monorepo — the open-source AI coding agent (Bun + TypeScript core/server, SolidJS/opentui TUI). Companion docs already exist and are authoritative; read them, do not duplicate them here:

- `AGENTS.md` — style guide, commit/branch conventions, and the **V2 Session Core** invariants. opencode loads this natively as a Context Source, so its rules apply to all work here.
- `CONTEXT.md` — the canonical vocabulary and relationships for the **Session runtime / System Context** model (System Context, Context Source, Context Epoch, Session Drain, Prompt Promotion, etc.). Use these exact terms.
- `CONTRIBUTING.md` — dev environment, debugging, and PR expectations.

## Project goal (this fork)

This fork is configured (at the `.opencode/` config layer — opencode core under `packages/` is unmodified) to act as a **domain coding + Q&A agent for a production-planning MILP system** (LG Innotek actuator OIS Z/X-carrier pairing optimizer).

Two zones, with a hard read/write boundary:

- **`reference/optimal-production-planning/`** — the original system, added as a **git submodule** (remote `gitlab.lgresearch.ai:yj.park/optimal-production-planning.git`). It is **read-only ground truth**: read it for domain knowledge and as the inheritance base; never edit it.
- **`workspace/`** — the agent's **write zone**. All new code/output goes here: `optimizers/` (new optimizers that *inherit* from `app.planner.policy`, never copy), `backtests/`, `outputs/`. Its `pyproject.toml` editable-installs the submodule so `from app... import` works without touching the original.

**Protection model (defense in depth)** — the original stays pristine even over long sessions via three layers:
1. **opencode permission** — the `opt-plan` agent (`.opencode/agent/opt-plan.md`) sets `edit` to `"*": deny` then `"workspace/**": allow`. Permission paths are project-root-relative and `*` matches across `/` (verified in `packages/core/src/util/wildcard.ts`), and the last matching rule wins (`findLast` in `packages/core/src/permission.ts`), so only `workspace/**` is writable; `reference/**`, `packages/**`, `.opencode/**` are all denied. This is set **per-agent**, not globally, so the normal `build` agent can still develop opencode itself.
2. **git** — the submodule pins a commit; any unwanted change is recoverable (`git submodule update --checkout`). This is the real guarantee.
3. **bash is `ask`** — a backstop, because `bash` can write files outside the `edit` tool's permission.

**Usage:** run opencode here (`bun dev .` or installed `opencode` at repo root) and switch to the **`opt-plan`** agent (Tab). It is grounded by reading the submodule's docs/code directly, plus the `opt-prod-plan` entry in `.opencode/opencode.jsonc` `references`.

Planned next phases: Phase 2 = `.opencode/command/` shortcuts (run planner for a date, run backtests); Phase 3 = RAG/MCP grounding (the submodule already depends on `fastmcp`).

When extending Q&A/agent behavior, the relevant surfaces are the prompt/agent/context layers (see "Where LLM behavior is configured" below) and `.opencode/` config.

## Commands

Requires **Bun 1.3+**. Run from the **repo root** unless noted.

```bash
bun install              # install all workspaces
bun dev                  # run opencode TUI against packages/opencode (default dir)
bun dev .                # run it against the opencode repo itself
bun dev <directory>      # run against another project
bun dev serve            # headless API server (port 4096; --port to change)
bun dev web              # server + web UI
bun run lint             # oxlint over the repo
bun turbo typecheck      # typecheck all packages
```

**Typecheck** — per `AGENTS.md`, always run `bun typecheck` from a *package* directory (it runs `tsgo --noEmit`), never `tsc` directly.

**Tests** — cannot run from the repo root (a guard exits with `do not run tests from root`). Run from a package directory:

```bash
cd packages/opencode && bun test                       # whole package
cd packages/opencode && bun test src/path/to/x.test.ts # single file
cd packages/opencode && bun test -t "name fragment"    # by test name
```

`packages/opencode`'s test script is `bun test --timeout 30000 --only-failures`. Tests avoid mocks and exercise real implementations (see `AGENTS.md` › Testing).

**Build a standalone binary:** `./packages/opencode/script/build.ts --single` → `./packages/opencode/dist/opencode-<platform>/bin/opencode`.

**Codegen (do not hand-edit generated output):**
- After changing the public Protocol or Server `HttpApi`: `bun run generate` from `packages/client` (never edit `src/generated` or `src/generated-effect`).
- After API/SDK changes broadly: `./script/generate.ts`.
- Legacy JS SDK: `./packages/sdk/js/script/build.ts`.

## Architecture (big picture)

opencode is a Bun/Effect monorepo under `packages/`. The hard rule is the **runtime dependency direction** (enforced by convention; see `AGENTS.md`):

```
schema  ──►  core  ──►  server
schema  ──►  protocol ─►  server
client  ──►  schema, protocol        (client NEVER depends on core or server)
sdk-next  composes  client + core + server
```

Key packages:

- **`packages/opencode`** — the product: CLI, server, and most business logic. Its TUI lives in `packages/opencode/src/cli/cmd/tui/` (SolidJS + opentui). This is where sessions, prompts, agents, tools, and the system-context wiring live.
- **`packages/llm`** — provider/protocol layer. `src/providers/*` (anthropic, openai, google, amazon-bedrock, azure, openrouter, xai, github-copilot, openai-compatible) and `src/protocols/*` (anthropic-messages, openai-chat, openai-responses, gemini, bedrock-converse). Adding/altering provider behavior happens here.
- **`packages/core`** — shared domain services (project, config, session, system-context, permission, mcp, skill, catalog/models). Note `packages/core/src/system-context/` (`registry.ts`, `builtins.ts`) is the Context Source machinery described in `CONTEXT.md`.
- **`packages/protocol`**, **`packages/schema`** — wire protocol and shared schemas (the base of the dependency graph).
- **`packages/server`**, **`packages/client`**, **`packages/sdk`** / **`packages/sdk-next`** — HTTP API, generated client, and SDKs.
- **`packages/app`** (SolidJS web UI), **`packages/desktop`** (Electron wrapper around app), **`packages/plugin`** (`@opencode-ai/plugin`), plus `docs`, `console`, `stats`, `slack`, etc.

## Where LLM behavior is configured (relevant to the tuning goal)

- **System prompts per model:** `packages/opencode/src/session/prompt/*.txt` (`default.txt`, `anthropic.txt`, `gpt.txt`, `gemini.txt`, `beast.txt`, `plan.txt`, `plan-mode.txt`, …). These are selected by model/mode.
- **Session runtime & context assembly:** `packages/opencode/src/session/` — `system.ts`, `instruction.ts`, `prompt.ts`, `compaction.ts`, `processor.ts`, and `session/llm/` (request building, ai-sdk vs native runtime). The model for *how* context is built is `CONTEXT.md`; the durable-admission invariants are in `AGENTS.md` › V2 Session Core.
- **Agents & subagents:** `packages/opencode/src/agent/` (`agent.ts`, `agent/prompt/*.txt`) and project agents under `.opencode/agent/*.md`. Built-in agents are `build` (full access), `plan` (read-only), and the `general` subagent.
- **Context Sources / instruction discovery:** `packages/core/src/system-context/` and `instruction-context.ts`; `AGENTS.md` files (global + upward project) are admitted as an ordered Context Source.
- **Config schema & loading:** `packages/core/src/config` and `packages/opencode/src/config`; project-level config in `.opencode/opencode.jsonc`.

## Conventions (summary — full rules in AGENTS.md)

- Default branch is **`dev`**; local `main` may not exist — diff against `dev`/`origin/dev`.
- Branch names: ≤3 hyphenated words, no slashes or `feat/`-style prefixes (e.g. `session-recovery`).
- Conventional commits/PR titles: `type(scope): summary` with types `feat|fix|docs|chore|refactor|test`; scopes like `core`, `opencode`, `tui`, `llm`, `app`, `sdk`, `plugin`.
- Code style: keep logic inline unless genuinely reusable; avoid `try/catch` (prefer `.catch`), `else`, `let`, `any`, star imports, and import aliasing; prefer Bun APIs and type inference; Drizzle columns use snake_case. See `AGENTS.md` for the authoritative version.
