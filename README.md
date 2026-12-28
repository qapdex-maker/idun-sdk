<p align="center">
<table>
<tr>
<td>
<img src="images/idun-sdk_mascot.png" alt="idun-sdk" width="800">
</td>
</tr>
</table>
</p>

# idun-sdk

[![PyPI version](https://img.shields.io/pypi/v/idun-sdk?label=PyPI&color=blueviolet)](https://pypi.org/project/idun-sdk/)
[![Python](https://img.shields.io/pypi/pyversions/idun-sdk)](https://pypi.org/project/idun-sdk/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![CI](https://github.com/qapdex-maker/idun-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/qapdex-maker/idun-sdk/actions/workflows/ci.yml)
[![Offline tests](https://img.shields.io/badge/tests-433%20offline-brightgreen.svg)](https://github.com/qapdex-maker/idun-sdk/actions)
[![Providers](https://img.shields.io/badge/providers-17-blue.svg)](./SUPPORT_MATRIX.md)
[![Docs](https://img.shields.io/badge/docs-GitMCP-blue.svg)](https://gitmcp.io/qapdex-maker/idun-sdk)
[![GitHub](https://img.shields.io/badge/source-qapdex--maker%2Fidun--sdk-black?logo=github)](https://github.com/qapdex-maker/idun-sdk)

A thin, **dependency-free** Python client + CLI for **Azure AI Foundry** agents
(Idun / NatureLM) and any OpenAI-compatible endpoint. Tenant-agnostic by design:
bring your own Foundry resource — no hardcoded tenant coordinates.

Runtime is **stdlib-only**; the only optional dependency is `PyPDF2` for PDF
ingestion via the `pdf` extra. The offline test suite needs no network or API
keys.

> **Release status:** Git tag **v1.0.35**; PyPI **1.0.34** remains the published release until PyPI is updated.
> The v1.0.35 tag includes the IDUN ONE work: L0 watcher (`idun.watcher`), L3 guardrails (`idun.guardrails`), and L1 RKLLM prep docs/tooling. Install `idun-sdk` for 1.0.34; use the v1.0.35 tag or `pip install -e .` from a clone for the tagged code. The prep work makes no hardware/NPU/`.rkllm` claims.

## At a glance

- **17 providers** in four groups: OpenAI-compatible, Anthropic, Azure, and
  local/OpenAI-compatible endpoints.
- **Three entry points:** `idun` (Azure Foundry), `idun-multi` (multi-provider
  console), and `idun-mcp` (MCP server).
- **Tenant-agnostic:** `~/.idun/config.toml` plus per-provider token files
  (`0600`); environment variables override the file.
- **Offline first:** 433 offline tests (clean local run; CI matrix runs the
  same suite), no network/API keys required; CI covers
  Python 3.9–3.14 and ruff 0.15.10.
- **Portable:** stdlib-only at runtime, including Termux/Android; CI runs on
  Ubuntu, and local device tests cover the Android/Termux path.

## Install

```bash
pip install idun-sdk
# with optional PDF ingest:
pip install "idun-sdk[pdf]"   # pulls PyPDF2
```

For the v1.0.35 tag (or a clone):

```bash
git clone https://github.com/qapdex-maker/idun-sdk.git
cd idun-sdk
pip install -e .
```

## Quick start (SDK)

```python
from idun import IdunClient

client = IdunClient()                 # reads ~/.idun/config.toml
out = client.complete("Summarize the quarterly risk report.")
print(out["text"])
```

Async:

```python
import asyncio
from idun import AsyncIdunClient

async def main():
    c = AsyncIdunClient()
    out = await c.acomplete("What changed vs last quarter?")
    print(out["text"])

asyncio.run(main())
```

## Two CLIs — two setup wizards (intentionally, not one)

This package ships two primary CLIs with distinct purposes, plus an MCP
server. They are **intentionally kept separate**: `idun` is the Idun agent CLI
(Azure AI Foundry default),
`idun-multi` is the multi-provider LLM console. There is **no** unified
`idun-wizard`; each tool has its **own** first-run setup wizard.

- **`idun`** — the Idun agent CLI (multi-backend; Azure AI Foundry default).
  Agent completions, trajectory export, document matrix (`idun matrix`),
  prompt packs (`idun run` / `idun packs`), Hugging Face Hub operations
  (`idun hf`), Microsoft Graph calls (`idun graph call`), and document diff
  tools; Azure AI Foundry is the default backend, with HF/OpenAI helpers.
  - `idun wizard` configures the **Azure Foundry client** (endpoint /
    project / agent) in `~/.idun/config.toml`.
- **`idun-multi`** — the multi-provider LLM console. Talks to any of the 17
  registered providers (OpenAI, Anthropic, Groq, OpenRouter, HF, …) plus
  `race`, `cost`, `models`, `doctor`, `support`, `verify`, and `review`.
  Provider-agnostic.
  - `idun-multi wizard` configures the **default LLM provider** (picks one of
    the 17 registered providers and prints the provider table so you can
    choose) in `~/.idun/config.toml`.

**Both wizards write only to `~/.idun/config.toml`** (never `~/.idunrc`,
which is no longer used). Credentials live in per-provider
`~/.idun/<id>.token` files (`0600`).

```text
idun-multi providers        # list providers + credential status
idun-multi -p openrouter ask "hello"   # -p goes BEFORE the subcommand
idun-multi race "explain quantum"      # compare providers on one prompt
idun-multi doctor            # environment + credential audit (also checks scripts)
idun-multi wizard            # pick the default LLM provider
idun wizard                  # configure the Azure Foundry client
```

### `idun` — Azure AI Foundry client

```text
idun chat "your prompt"        # one-shot completion
idun trace "your prompt"       # full agent trajectory (steps)
idun export "your prompt" -o trace.md   # run + save trajectory (json/md)
idun token                     # inspect / rotate stored Entra token
idun login                     # device-code login to your Foundry (azure/hf/openai)
idun status                    # show resolved backend + credential state
idun run <pack> <key>          # run a bundled prompt pack
idun packs                     # list bundled prompt packs
idun matrix  --docs DIR --questions FILE   # Doc x Question pivot (IDEA α)
idun diff-docs --doc-a A --doc-b B --topics T  # clause-drift compare (IDEA γ)
idun diff "A" "B"              # compare two prompt trajectories side-by-side
idun hf whoami|status|push     # Hugging Face Hub operations
idun graph call GET /me        # Microsoft Graph request (Semantics Console)
idun openapi                   # print the bundled OpenAPI 3 spec for the completion API
idun logo                      # show bundled Foundry logo paths
idun welcome                   # ASCII banner
idun wizard                    # configure the Azure Foundry client
```

### `idun-multi` — multi-provider LLM console

`-p <provider>` goes **before** the subcommand:

```text
idun-multi providers          # list providers + credential status
idun-multi -p openrouter ask "hello"   # chat with a provider
idun-multi race "explain quantum"      # compare providers on one prompt
idun-multi models              # list models (or --discover)
idun-multi cost                # token / cost estimate
idun-multi doctor              # environment + credential audit
idun-multi verify              # LIVE smoke-test configured providers
idun-multi support             # capability matrix (Declared vs. Live)
idun-multi wizard              # pick the default LLM provider
idun-multi review <pr> [--post] [--inline] [--labels] [--no-cache]
                             # self-built PR reviewer (diff -> race -> artifacts)
```

### Live provider verification (`idun-multi verify`)

The support matrix is honest about **capability** (which transport is wired),
but not about **whether a provider has actually answered a request lately**.
`idun-multi verify` performs a real, minimal API call against every provider
that has a credential configured, and records the outcome in
`~/.idun/.verified.json` (no secrets — only status, model, latency, and a
redacted error on failure). Unconfigured providers are reported as `skip`,
**never** `fail`, so an unconfigured machine shows an honest "not checked"
rather than a wall of false failures.

The recorded state feeds the **Live** column of `idun-multi support` and is
refreshed automatically whenever you run `race` or `verify`. A provider with
`Declared = —` and `Live = ?` is simply **unproven on this install** — not
claimed broken, not claimed working.

```text
idun-multi verify                       # all providers with a credential
idun-multi verify --providers openai,groq,anthropic
```

### Self-built PR reviewer (`idun-multi review`)

A self-hosted alternative to CodeRabbit (ROADMAP Open #4). It fetches the PR
diff via `gh` (authenticated), splits it into chunks, races them across up to
3 providers that have credentials, and turns the results into actionable
artifacts:

```text
idun-multi review 123                      # dry-run, prints findings
idun-multi review 123 --post              # also post a PR comment
idun-multi review 123 --inline            # post inline comments (GraphQL)
idun-multi review 123 --labels --post     # add severity labels to the PR
idun-multi review 123 --no-cache          # re-run all providers
```

Findings are parsed into severity/file/line and deduplicated across providers.
Chunk results are cached under `~/.idun/.review_cache.json` (no secrets) so
repeat runs are cheap.

### `idun-mcp` — MCP server

A stdlib-only MCP server (JSON-RPC over stdio) exposing the Idun agent to MCP
clients. No FastMCP/httpx/pydantic; it implements the minimal MCP wire
contract with the standard library.

```bash
idun-mcp                 # installed console script
# or: python3 -m idun_mcp
```

Tools: `idun_chat`, `idun_trace`, `idun_export`, `idun_diff`, `idun_packs`,
`idun_run`, `idun_token`, `idun_providers`, `idun_ask`, `idun_race`.

Auth reads `FOUNDRY_TOKEN` / `FOUNDRY_RESOURCE` / `FOUNDRY_AGENT` from the
environment (same as the CLI). Entra device-code login is the caller's job
(`idun login`); the MCP server only relays.

## Configuration (tenant-agnostic)

`~/.idun/config.toml` (neutral defaults — supply your own resource). Secrets
go to per-provider `~/.idun/<id>.token` files (mode `0600`), **not** in this
file:

```toml
# Written by `idun-multi wizard` (LLM provider default):
[defaults]
provider = "openrouter"

[openrouter]
model = "deepseek/deepseek-chat"

# Written by `idun wizard` (Azure AI Foundry client):
[azure]
base   = "https://YOUR-RESOURCE.services.ai.azure.com"
agent  = "your-agent-name"
project = "your-project"
```

No tenant coordinates are baked into the shipped code. The CLI reads the
config via `idun.config`; environment variables (`IDUN_PROVIDER`,
`OPENAI_API_KEY`, …) always win over the file.

## Providers

The `idun` CLI / `IdunClient` speak to any OpenAI-compatible endpoint plus the
native Azure AI Foundry transport. Registered providers (4 groups, 17 total):

- **OpenAI-compatible:** `openai`, `groq`, `together`, `perplexity`,
  `fireworks`, `novita`, `xai`, `deepseek`, `mistral`, `openrouter`,
  `gemini`, `hf`, `nous`
- **Anthropic:** `anthropic` (Claude)
- **Azure:** `azure` (Azure AI Foundry / Idun agent)
- **Local:** `ollama`, `local` (bring your own endpoint)

Each provider's capabilities (streaming, tools, vision, JSON mode) are derived
from the transports actually implemented in `idun/providers.py` — see
**[SUPPORT_MATRIX.md](./SUPPORT_MATRIX.md)** for the full, code-generated
matrix and per-transport capability details.

**Hugging Face (`hf`):** uses the OpenAI-compatible router
`https://router.huggingface.co/v1` (the legacy
`api-inference.huggingface.co` host was retired). Requires an HF token
(`HF_TOKEN`).

Any OpenAI-compatible base URL works with zero code changes — set it in the
config and the provider switches automatically.

## Document tooling (`idun matrix` / `idun diff-docs`)

### Idun Matrix — Doc × Question pivot (IDEA α)

Build an N × M answer matrix over documents × questions. Each cell carries the
answer, the source citation, and a status (GREEN = answered+cited, RED =
contradiction, GRAY = no info).

```bash
idun matrix --docs ./contracts --questions ./questions.txt
```

### Clause Drift compare (IDEA γ)

Compare two documents across topics and flag deviations:

```bash
idun diff-docs --doc-a contract_a.txt --doc-b contract_b.txt --topics topics.txt
```

Both accept `.txt`/`.md` natively; PDF ingestion needs the `pdf` extra
(`pip install "idun-sdk[pdf]"`).

### PocketPal-style bridge (IDEA β)

A tenant-agnostic mobile web UI that runs `idun matrix` against *your* Foundry
resource: <https://qapdex-maker.github.io/idun-playground/matrix_app.html>

## IDUN ONE (in v1.0.35, not in PyPI 1.0.34)

The repo now carries the host-side code and prep docs for the IDUN ONE
agent-device concept. These are **not** part of the 1.0.34 wheel; they are
included in the v1.0.35 tag. Use `pip install -e .` from a clone.

### L0 — RP2350 watcher (`idun.watcher`)

Host-side low-power MCU link with a JSONL wire format and a PTY-backed
`FakeMCU`, so the wake → agent → sleep loop is testable without hardware:

- MCU → host: `wake`, `sleep`, `power` (mw, batt_pct), `ping`; host → MCU:
  automatic `pong`/`sleep_ack`.
- `AgentSupervisor`: a wake starts a session (any object with `terminate()`,
  e.g. `subprocess.Popen`); a bouncing second wake is logged and ignored;
  sleep terminates cleanly and ACKs the MCU; power telemetry is sampled and
  audited.
- 11 offline tests (`tests/test_watcher.py`); CLI:
  `python -m idun.watcher --device … --log … --max-events N --idle-timeout S`.
- Note: the JSONL watcher is a host-side abstraction; the real MCU contract is
  I²C/protobuf (see `docs/idun-one/L0_L1_CHECKLISTE.md`).

### L3 — Action guardrails (`idun.guardrails`)

An agent can *act* on a device without mutating anything unconfirmed:

- `run_action(name, fn, kind=...)`: read-only actions always execute;
  mutations default to **dry-run** — `fn` is not called without confirmation
  (explicit flag, `confirm_callback` for a future physical button, or
  `IDUN_ALLOW_MUTATIONS=1` headless policy).
- Append-only JSONL audit trail (`~/.idun/.actions.jsonl`, `0600`): every
  attempt recorded — executed, dry-run, or error — with the error *type* only,
  never the message (provider bodies can echo secrets).
- 12 offline tests (`tests/test_guardrails.py`).

### L1 — RKLLM prep (`scripts/rkllm_convert.py`)

Host-side conversion workflow for 1–4B models: dry-run/validation,
load/build/export, and a JSON manifest with SHA-256 and tool/runtime metadata.
There are 6 offline tests with a fake RKLLM toolkit, plus an x86 llama.cpp CPU
reference (23–25 tok/s for Qwen2.5-1.5B Q4_K_M, 4 threads). A real
`.rkllm`/NPU run requires the Rockchip toolkit, model, and Sige5 hardware;
none is claimed here.

Docs: `docs/idun-one/README.md`,
`docs/idun-one/L1_RKLLM_PREPARATION.md`,
`docs/idun-one/L0_L1_CHECKLISTE.md`.

## Links

- Live demo (recorded trajectories + matrix UI): <https://qapdex-maker.github.io/idun-playground/>
- Matrix concept note: <https://github.com/qapdex-maker/idun-playground/blob/main/DOC_MATRIX_CONCEPT.md>
- Source: <https://github.com/qapdex-maker/idun-sdk>
- Changelog: <https://github.com/qapdex-maker/idun-sdk/blob/main/CHANGELOG.md>
- Support matrix: [SUPPORT_MATRIX.md](./SUPPORT_MATRIX.md)
- IDUN ONE L1 prep: [docs/idun-one/README.md](./docs/idun-one/README.md)
- IDUN ONE L0/L1 checklist: [docs/idun-one/L0_L1_CHECKLISTE.md](./docs/idun-one/L0_L1_CHECKLISTE.md)
- GitHub operation manual (releases/PyPI/workflow): [docs/github-ops.md](./docs/github-ops.md)

## Development

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e . pytest
pytest                    # offline; no network/API keys required
ruff check idun/ idun_cli.py idun_mcp.py idun_multi.py tests/
```

Optional PDF ingest: `pip install -e ".[pdf]"`. CI runs the offline suite on
Python 3.9–3.14 (3.9 on Ubuntu 22.04) plus ruff 0.15.10. The stdlib-only
runtime is also the Termux/Android path; local device tests cover that target.

## License

MIT. See [LICENSE](LICENSE).
