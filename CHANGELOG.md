# Changelog

All notable changes to the Idun SDK are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this project adheres
to semantic versioning (`MAJOR.MINOR.PATCH`).

## [Unreleased]

### Added: `idun graph call` CLI subcommand

- `idun graph call <method> <path>` matches the Semantics Console command
  (`idun graph call {method} {path}`) and calls
  `https://graph.microsoft.com/<version><path>`.
- Token order: `--token`, `GRAPH_TOKEN`, `MS_GRAPH_TOKEN`, `~/.idun/graph.token`.
- Supports `--api-version` / `--version` (`v1.0` default, `beta`), `--data` /
  `--body` (JSON or `@file`), repeatable `--header`, and `--raw` / `--json`.

## [1.0.35] — 2026-12-19

### Fixed: `idun --version` and dynamic vision support footer

- `idun --version` now prints the package version (`idun 1.0.35`).
- `idun-multi support` derives the vision line from `_SUPPORT_VISION`
  (openai + anthropic) instead of hardcoding "not wired into complete() for
  any provider yet".
- Updated the provider registry comment from 12 to 17 providers.
- Regression tests cover the `--version` flag and the derived footer.

### Fixed: PEP 639 license metadata and Python 3.9+ minimum

- `license = "MIT"` SPDX string; build backend `setuptools>=77.0.1`.
- Removed duplicated `setup.py` metadata (extras, classifiers, license,
  authors, keywords); project metadata now lives in `pyproject.toml`.
- `python -m build` is warning-free. Python 3.8 is dropped (EOL); minimum is
  3.9.

### Added: LICENSE file and license-files metadata

- Standard MIT `LICENSE` with `Copyright (c) 2026 Alexander Kleine`.
- `license-files = ["LICENSE"]` ships the license text in wheel and sdist.

### Added: L3 guardrails for IDUN ONE (`idun.guardrails`)

First code contribution of the IDUN ONE agent-device concept: action
guardrails so an agent can *act* on a device without ever mutating
anything unconfirmed.

- `run_action(name, fn, kind=...)`: read-only actions always execute;
  mutations default to **dry-run** — `fn` is not even called without
  confirmation (explicit flag, `confirm_callback` for the future
  physical button, or `IDUN_ALLOW_MUTATIONS=1` headless policy).
- Append-only JSONL audit trail (`~/.idun/.actions.jsonl`, 0600):
  every attempt recorded — executed, dry-run, or error — with the error
  *type* only, never the message (provider bodies can echo secrets).
- 12 offline tests (`tests/test_guardrails.py`); verified native and
  under emulated Debian/ARM64 (the Flipper-OS userspace stand-in).

### Added: L0 watcher link — RP2350 protocol, host side (`idun.watcher`)

First code for the IDUN ONE hardware layer (HER-6): the host side of the
low-power MCU link plus a PTY-backed `FakeMCU`, so the whole wake → agent
→ sleep loop is testable on x86 before any hardware exists.

- Wire format: one JSON object per line (UTF-8, `\n`-terminated). MCU →
  host: `wake` (button/mic/rtc), `sleep`, `power` (mw, batt_pct), `ping`.
  Host → MCU: automatic `pong` on every ping, `sleep_ack` on sleep.
- `AgentSupervisor`: a wake starts a session (any object with
  `terminate()` — `subprocess.Popen` qualifies, so "wake starts the agent
  process" is literally `Popen([...]); sleep` terminates it); a bouncing
  second wake is logged and ignored; sleep terminates cleanly and ACKs
  the MCU; power telemetry is sampled and audited.
- `FakeMCU`: PTY stub of the RP2350 with `emit_wake/emit_sleep/emit_power/
  emit_ping` and `recv_line` for the host's replies; the full loop runs
  against a real PTY, no hardware needed.
- 11 offline tests (`tests/test_watcher.py`) covering the protocol, the
  link, the HER-6 acceptance criteria (wake starts, sleep stops cleanly,
  telemetry in the JSONL) and a `Popen` session.
- Audit goes through the shared `guardrails.append_audit_log`
  (0600, one JSON object per line, no secrets); CLI:
  `python -m idun.watcher --device … --log … --max-events N --idle-timeout S`.

## [1.0.34] — 2026-08-27

### Added: Solide-Stufe for the self-built PR reviewer (`idun-multi review`)

The MVP reviewer (ROADMAP Open #4, self-built decision) is promoted to the
"Solide" tier:

- **Structured findings**: provider output is parsed into `Finding` objects
  (`idun/review_parse.py`) — severity (HIGH/MEDIUM/LOW/INFO), file, line,
  message. Deduplicated across the ensemble.
- **Severity labels**: `--labels` adds `BUG`/`HIGH`/`SECURITY`/`MEDIUM`/`LOW`
  GitHub labels based on the worst finding (via `gh pr edit`).
- **Inline comments**: `--inline` posts findings as inline PR review comments
  via the GitHub GraphQL API (`createPullRequestReview` + per-finding
  `addPullRequestReviewComment`, submitted as a COMMENT). Best-effort:
  unresolvable positions are skipped, not fatal.
- **Results cache**: chunk reviews are cached on disk
  (`~/.idun/.review_cache.json`, no secrets/diff stored) so repeat runs skip
  the LLM calls. Disable with `--no-cache`.
- New modules: `idun/review_parse.py`, `idun/review_cache.py`. 12 offline
  tests in `tests/test_review.py`.

## [1.0.33] — 2026-08-27

### Added: honest provider verification (capability vs. live)

The support matrix was previously honest about **capability** (which transport
is wired: streaming / tools / vision / JSON mode) but not about **whether a
provider had actually answered a request**. 11 of 17 providers had never been
proven to work end-to-end on a real device. This release makes that gap visible
instead of hiding it.

- New `idun-multi verify` command — performs a real, minimal API call against
  every provider that has a credential configured and records the outcome in
  `~/.idun/.verified.json` (no secrets: only status, model, latency, redacted
  error). Unconfigured providers are reported as `skip`, **never** `fail`, so an
  unconfigured machine shows an honest "not checked".
- `Provider` registry now carries a `verified` flag = the maintainer has
  smoke-tested this provider at least once (declared `openai`, `openrouter`,
  `hf`). The on-disk log is the live source of truth.
- `support_matrix()` / `idun-multi support` / `SUPPORT_MATRIX.md` now show two
  extra columns: **Declared** (maintainer-tested) and **Live** (`✓ live` last
  call ok / `✗ fail` last call errored / `⊘ skip` no credential / `?` never
  called from this install).
- `idun-multi race` now writes a live verification record per provider it
  actually calls, so a `race` run doubles as a verification pass.
- New `idun/verification.py` module + offline tests (no network): skip-without-
  credential, record-ok, record-fail-with-redaction, persist-to-disk, and a
  `race` test proving ok/fail records are written.

### Tests
- `tests/test_verification.py` (6 tests) + `tests/test_race_verify.py` (1 test),
  all offline. Total suite now 303 passing.



### Docs / metadata
- Added `project.urls` to pyproject.toml so PyPI shows Project Links: Source,
  Playground (idun-playground), Docs (GitMCP), Bug Tracker. (setup.py's
  project_urls were ignored under PEP 621 once [project] existed in
  pyproject.toml.)
- No code changes.

## [1.0.24] — 2026-08-21

### Fixed: wizard separation (correction to 1.0.23)
- `idun wizard` and `idun-multi wizard` are now SEPARATE setup wizards again:
  `idun wizard` configures the Azure AI Foundry client (endpoint / project /
  agent); `idun-multi wizard` picks the default LLM provider from the 17
  registered providers. The 1.0.23 "unified" wizard was a misread of the
  requirement and was unusable (it never printed the provider table, so there
  was nothing to select).
- Both write only to `~/.idun/config.toml` (never `~/.idunrc`); they manage
  different sections, so no config conflict.
- `idun-multi wizard` now actually prints the provider table (the 1.0.23 dead
  code `print(...) if False else None` is gone).

## [1.0.23] — 2026-08-21

### Fixed (verified, each with a red-then-green regression test)
- **BUG 1 / B2:** `save_credential` used `O_CREAT|O_EXCL` with no
  `FileExistsError` handling — a second save crashed and left the old token
  unoverwritable. Now atomic: temp file + `fchmod 0600` + `os.replace()`.
- **BUG 2 / B3:** `github` was silently aliased onto `openai` in
  `get_provider()`; the login/wizard flow stored a GitHub PAT in
  `~/.idun/openai.token` and sent it to `api.openai.com`. Alias removed; clear
  error message instead. (GitHub Models is a separate service.)
- **BUG 3 / B1:** console scripts (`idun`, `idun-multi`, `idun-mcp`) were not
  installed — `pyproject.toml` had a `[project]` table but no
  `[project.scripts]` (PEP 621 shadowed setup.py's entry_points). Added.
- **BUG 4 / B4:** `install.sh` never checked `setuptools` and printed a fake
  success note when a console script was absent. Now aborts with exit 1.
- **BUG 5 / B5:** `hf` provider pointed at the retired
  `api-inference.huggingface.co` host. Migrated to
  `https://router.huggingface.co/v1` (OpenAI-compatible, `needs_key=True`).
- **BUG 6 / B6:** `idun_multi.py` hardcoded `VERSION="0.2.6"` while the package
  was 1.0.22. Now imports `idun.__version__`.
- **BUG 7:** `idun hf` inference command used the same dead host; migrated to
  the router and unified the token source (`~/.idun/hf.token`).
- **Wizard (D):** unified `idun-wizard`; `idun wizard` and `idun-multi wizard`
  now delegate. The two old wizards wrote to different files (config.toml vs
  `.idunrc`) that neither tool consistently read.

### Docs
- README: two-CLI explanation (Azure Foundry client vs multi-provider console),
  single setup entry point, corrected config section, provider tested/untested
  table.

## [1.0.22] — 2026-08-19

### Docs only (no code change)
- README restructured SDK-first: provider list restored, CLI commands up top,
  Matrix/Drift/Bridge features moved to bottom, demo links added at the end.
- PyPI long_description refreshed.

## [1.0.21] — 2026-08-19

### New: Clause Drift compare (IDEA γ)
- `idun.matrix.build_drift()` / `build_drift_async()` — compare two documents
  across topics, verdict GREEN (agree) / RED (contradiction) / GRAY (one-sided).
- `idun diff-docs --doc-a A --doc-b B --topics T` CLI command.
- Offline test in `tests/test_matrix.py`.

## [1.0.20] — 2026-08-19

### Docs only (no code change)
- README rewrite: version 1.0.20, Idun Matrix (IDEA α) section, tenant-agnostic
  config, live-demo links. PyPI long_description refreshed.

## [1.0.19] — 2026-08-19

### Enhancement: PDF + flexible document ingest (IDEA α/β)
- `idun/ingest.py`: `extract_text()` + `load_documents()` — handles .txt/.md natively,
  .pdf via optional `PyPDF2`/`pdfminer.six` (graceful error if absent).
- `idun matrix --docs DIR` now accepts .txt/.md/.pdf and skips unsupported types.
- Tenant-agnostic, no hard dependencies added.

## [1.0.18] — 2026-08-19

### New: Idun Matrix (IDEA α) — Doc × Question pivot
- `idun/retrieve.py`: stdlib-only chunking + BM25-lite keyword retrieval.
- `idun/matrix.py`: `build_matrix()` / `build_matrix_async()` → N×M cells
  (answer + citation + GREEN/RED/GRAY status) over documents × questions.
- `idun matrix --docs DIR --questions FILE` CLI command.
- Offline tests in `tests/test_matrix.py` (retrieval + cell parsing + matrix build).
- Tenant-agnostic, no new dependencies.

## [1.0.17] — 2026-08-19

### Docs / Housekeeping
- README: version badge updated to 1.0.17; CI description corrected
  (Termux/aarch64 job removed, ruff pinned to `0.15.10`).
- `pyproject.toml`: PEP 517 build-system (merged via PR #8).

## [1.0.16] — 2026-08-19

### Fixed
- **`idun chat --async` no longer crashes.** The CLI called a
  non-existent `IdunClient.complete_async`; it now uses
  `AsyncIdunClient.acomplete` (3.8-compatible via `run_in_executor`).

### Docs
- README: Prompt packs (`list_packs`/`get_prompt`), Async client, and
  automatic token rotation (`load_token` → refresh grant 5 min before expiry).



### Changed
- **Tenant-agnostic by default.** `idun/client.py` now resolves Foundry
  coordinates as env `IDUN_BASE/PROJECT/AGENT` > `~/.idun/config.toml`
  `[defaults] idun_base/idun_project/idun_agent` > empty. No tenant is bundled;
  every user supplies their own Azure AI Foundry resource.
- **Shipped `config.example.toml`** (neutral, placeholder-only) so the package
  is usable without any QMFI/tenant values: `cp config.example.toml
  ~/.idun/config.toml` then fill in your own resource.
- **Honest demo mode (no account needed).** The playground router and CLI fall
  back to recorded demo traces (real agent trajectories, served offline) when no
  token/resource is configured, instead of hard-crashing on "not configured".
  This keeps the tool open to non-tenant users.
- **README** updated: own resource required, demo mode documented, version
  bumped to 1.0.15.
- **MCP `serverInfo` version** now derives from `idun.__version__` (no literal),
  so it tracks automatically (was hard-coded `0.1.33`).

## [1.0.14] — 2026-08-17

### Changed
- **`idun chat` is now a live interactive session.** Running `idun chat`
  with no prompt prints an "IDUN ONLINE" console header (logo + a "console
  live" status line) and drops into a REPL — type a prompt, get the answer,
  repeat. `exit` / `quit` / `q` / Ctrl-C / EOF ends the session cleanly.
  This replaces the previous behaviour where a missing prompt just dumped the
  argparse error. `idun chat "..."` still does a single one-shot call as before.
  New `idun._cli_retro.chat_intro()` renders the live header.

## [1.0.13] — 2026-08-17

### Added
- **Cost accounting for `idun-multi race`** (last open §8 backlog item). New
  helpers in `idun.providers`:
  - `cost_table()` — approximate public list prices (USD per 1,000 input /
    output tokens) for the 12 providers with a public list price.
  - `estimate_cost(pid, prompt_tokens, completion_tokens)` — returns the
    estimated USD cost, or `None` for providers with no public list price
    (azure Foundry / NatureLM-Idun, self-hosted ollama/local, HF Inference).
  - `idun-multi race` now prints a **cost\*** column per contender; `idun-multi
    cost` prints the full table. Prices are explicitly labelled an approximation
    ("not a bill") — actual charges depend on plan, region, caching, discounts.

### Chore
- ROADMAP §8 marked fully done (all backlog items shipped across v1.0.6–v1.0.13).

## [1.0.12] — 2026-08-17

### Added
- **Vision + function calling wired through `complete()`.** New optional
  parameters `images: list[str]` and `tools: list[dict]` (plus `tool_choice`)
  on `idun.providers.complete()`. They are forwarded to the `openai` and
  `anthropic` transports:
  - **Vision** — `images` builds multimodal content blocks: OpenAI `image_url`
    blocks, Anthropic `image` blocks (base64 for local files, url for
    http(s)/data: URIs). `hf` and the Azure `complete()` path stay text-only.
  - **Tools** — `tools` enables function calling. OpenAI gets the schemas
    verbatim; Anthropic gets them converted to its `input_schema` shape. Provider
    tool calls are normalized and returned on the new `Completion.tool_calls`
    field (OpenAI shape). `_extract_tool_calls()` handles both dialects.
- **CLI** — `idun-multi ask` gains `--image` (repeatable), `--tools` (inline
  JSON or a path to a JSON file of OpenAI-style tool defs), and `--tool-choice`.
  Tool calls are rendered (and included in `--json`) on the response.
- **Tests:** `tests/test_vision_tools.py` (6 cases) verifies image-block
  building, Anthropic schema conversion, and tool_calls normalization — all
  offline via a mocked `_post_json`.
- **Docs:** `SUPPORT_MATRIX.md` regenerated; vision + tools now show ✓ for
  `openai`/`anthropic` (and the 13 openai-transport providers), azure/`complete()`
  stays text-only (its agent tool-trace is a separate `IdunClient` feature).

## [1.0.11] — 2026-08-17

### Added
- **Support matrix docs (P4 backlog item).** New `SUPPORT_MATRIX.md` documents
  per-provider capabilities (streaming / tools / vision / JSON mode). It is
  **generated from the transports actually implemented in `idun/providers.py`**
  via the new `support_matrix()` / `support_matrix_text()` helpers, so the doc
  can never drift from the code. A new `idun-multi support` command renders the
  same table live. Summary of the honest matrix:
  - **azure**: streaming ✓, tools ✓ (agent tool-trace), vision —, JSON mode ✓
  - **openai transport** (groq/openrouter/together/deepseek/mistral/gemini/xai/
    nous/ollama/local/perplexity/fireworks/novita): streaming ✓, JSON mode ✓,
    tools —, vision —
  - **anthropic / hf**: no streaming / tools / vision / JSON mode (single-chunk
    fallback)
- **Tests:** `tests/test_support_matrix.py` asserts the matrix is derived from
  the registry and matches the `cmd_schema` JSON-mode rule.

## [1.0.10] — 2026-08-17

### Added
- **Optional OS keyring backend (P4 backlog item).** New module
  `idun.keyring_store` mirrors credentials to the OS credential store (macOS
  Keychain / Windows Credential Manager / Secret Service) when opted in via
  `IDUN_KEYRING=1` or `secrets_backend = "keyring"` in config.toml **and** the
  `keyring` package is installed. It is strictly secondary: the file store
  (`~/.idun/<id>.token`, 0600) stays primary and always wins; the keyring is
  consulted only as a last-resort fallback. Zero third-party dependencies unless
  the user opts in. Every helper is non-fatal (returns `""`/`False` on any
  failure), so a missing/locked keyring never breaks resolution. Exposed in the
  public API (`idun.keyring_store`) and reported by `idun-multi doctor`
  ("secrets: file only" vs "keyring (opt-in)").
- **Tests:** `tests/test_keyring.py` (9 cases) — opt-in gating, store
  round-trip, resolve fall-through / file-precedence, save-mirror, status,
  and safe-degradation when the package is absent.

### Chore
- README Security section documents the opt-in keyring backend.

## [1.0.9] — 2026-08-17

### Fixed
- **PyPI `summary` corrected** 14→17 providers in `setup.py` long description
  (the 1.0.8 wheel shipped the registry with 17 providers but described it as
  14). No code changes; version bump only so PyPI accepts the corrected
  metadata (PyPI releases are immutable).

## [1.0.8] — 2026-08-17

### Added
- **Provider expansion (P5):** added `perplexity`, `fireworks`, and `novita` to
  the registry (all OpenAI-compatible transport). The registry now ships **17
  providers**. Each is one `Provider(...)` row — no other code changes needed.
- **`idun welcome`** documented as a pure-ASCII banner; **`idun wizard`**
  documented as always-exit-able (`1-5`, `s` skip, `q` quit).

### Changed
- **Wizard test-call is now non-alarming (P1):** a failed connection probe at
  the end of `idun wizard` prints a neutral hint instead of a red error. The
  wizard already wrote config successfully; a not-yet-live key is expected, not
  a failure.
- **README** "What's in the box" bumped to v1.0.7/1.0.8 and now lists the
  welcome banner + exit-able wizard; `setup.py` long description corrected to
  14→17 providers.
- **Neutral naming (P4):** removed the last `QMFI` reference (historical
  ROADMAP.md note); no tenant/resource is ever bundled or named in public
  artifacts.

### Chore
- **CHANGELOG.md** introduced; `ROADMAP_V2.md` marked FINAL and points here.
  (P3 — progress is now tracked in the changelog instead of the roadmap doc.)

## [1.0.7] — 2026-08-17

### Removed
- **`cmatrix` dependency entirely.** The optional matrix-rain Easter egg in
  `idun welcome` was deleted — no `subprocess`/`shutil.which` spawn, no
  `force_cmatrix` parameter, no `install_requires` entry. `idun welcome` now
  renders a pure-ASCII banner only and still leaves the shell usable via the
  hard terminal reset. This was the recurring install/runtime breaker.

### Fixed
- `tests/test_welcome.py` rewritten without any cmatrix reference.

## [1.0.6] — 2026-08-17

### Fixed
- **Broken welcome → wizard redirect.** `idun welcome` no longer auto-launches
  the interactive setup wizard (which trapped the user in a blocking prompt).
  `show_welcome_then_wizard()` was deleted; `cmd_welcome` now only renders the
  banner and points the user at `idun wizard`.

### Added
- **Wizard UX rework (`idun wizard`):**
  - `5) other` — any generic OpenAI-compatible endpoint (base URL + key + model).
  - `s` skip — keep registry defaults, only choose a theme.
  - `q` / empty / Ctrl-C / EOF — quit cleanly (rc 0, no config written).
  - TTY safety — piped/non-interactive invocation exits 1 with a clear message.

## [1.0.5] — 2026-08-17

### Changed
- Richer first-run welcome: left-aligned world-tree ASCII scene + larger
  block-letter IDUN wordmark; hard terminal reset after `cmatrix` so the shell
  is never left in a broken state.

## [1.0.0] — 2026-08 (baseline)

### Added
- 14-provider registry (OpenAI-compatible / Anthropic / Hugging Face transports).
- `idun-multi` 16-bit retro console: provider switching, credential wizard,
  model discovery, fallback chains, themes, REPL.
- Config file `~/.idun/config.toml` (env > toml > registry default).
- Structured output (`--json`, `schema`).
- Live model discovery (`GET {base}/models`, 24h cache).
- MCP server parity (`idun_chat` / `idun_trace` / `idun_export` / `idun_token`
  / `idun_providers` / `idun_ask` / `idun_race`).
- Async client (`AsyncIdunClient`, `asyncio.to_thread`).
- CI matrix (Python 3.8–3.14 + Termux/aarch64 + ruff), `py.typed`, `test.sh`
  post-install verification, security pass (getpass, 0600 tokens, error-body
  redaction, SSRF guard).

---

## Backlog (future, not blocking)

- Cost accounting: per-provider price table for `idun race`.
- Provider expansion: Perplexity, Fireworks, Novita, etc. (one `Provider()` row
  each; `5) other` already covers arbitrary OpenAI-compatible endpoints).
- OS keyring backend for credentials (optional, behind the file store).
- Support-matrix docs: streaming / tools / vision / JSON mode per provider.
