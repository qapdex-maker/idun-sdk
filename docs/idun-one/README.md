# IDUN ONE L1 — RKLLM-Workflow (HER-7)

Vorbereitung für lokale 1–4B-Inferenz auf RK3576/Sige5: HF-Modell →
`.rkllm` auf x86, Deployment und Messplan für das Gerät. Stand 2026-12-20.

## Status

- **Umgesetzt:** Konvertierungsskript, Doku, Benchmark-Plan, CPU-Referenz und
  **erste echte Konvertierungsläufe** (2026-12-20): SmolLM2-135M W4A16/grq
  (Pipeline-Beweis) und LFM2.5-230M W8A8/normal (zweite Architektur).
  **LFM2.5-350M W8A8/normal (2026-12-21) auf dem GitHub-Actions-Build-Host**
  (16 GB RAM): Exit 0, SHA-256 manifest-verifiziert — der 3,9-GB-Container
  scheitert ab 350M am Export-RAM (Peak ~3,9–4,2 GB).
- **1,5B final (2026-12-21):** Re-Quant mit 20 Samples (Run 50721019180),
  Artefakt SHA `0e354343…a5a5c`, manifest-verifiziert, auf HF
  (`Qapdex/idun-one-rkllm-models`) veroeffentlicht (LFS-OID == SHA). B)
  Workflow/Doku und Eval-Plan/Harness vorbereitet (siehe unten).
- **Getestet:** Skript mit fake RKLLM-Toolkit (Orchestrierung, Manifest,
  SHA-256, Validierungen), beide echten Läufe (Exit 0, SHA-256
  manifest-verifiziert) und der x86-llama.cpp-CPU-Benchmark (23–25 tok/s für
  Qwen2.5-1.5B Q4_K_M, 4 Kerne).
- **Offen:** NPU-Inferenz und Sige5-Messung (Hardware, HER-4),
  Produktionskonvertierung 1,5B/1,8B auf größeren/CUDA-Host. grq/W4A16 ist
  auf dem 3-GB-CPU-Container nicht praktikabel (zweiter Optimierungs-Pass);
  W8A8/normal ist die CPU-Variante. Die `.rkllm`-Artefakte liegen im Workspace
  `idun-one-l1/out/` (nicht im Repo); Hashes stehen in den Docs.
- **Build-Host (GitHub Actions):** Der Dev-Container (3,9 GB) scheitert ab
  350M am Export-RAM (Peak ~3,9–4,2 GB, SIGKILL in `export_rkllm`, mit lean
  Settings Kontext 2048/4 Samples/`MALLOC_ARENA_MAX=1` reproduziert).
  Workflow `.github/workflows/rkllm-convert.yml` (manueller Start) läuft auf
  `ubuntu-latest` (öffentliches Repo: 16 GB RAM/x86_64), lädt das HF-Modell,
  konvertiert mit `scripts/rkllm_convert.py` und stellt `.rkllm` + Manifest +
  Log als Actions-Artifact bereit (Retention 14 Tage, nicht im Repo).
  Termux/Android scheidet als Build-Host aus: das Toolkit gibt es nur als
  `linux_x86_64`-Wheels (kein aarch64).

## Dateien

- `L1_RKLLM_PREPARATION.md` — vollständiger Plan: Ziele, Quellen/Messwerte,
  Toolchain, Skript, Deployment, Benchmark-Matrix, CPU-Fallback, Risiken,
  Checkliste.
- `CALIBRATION_DATASET.md` — Anforderungen/Stand des Produktions-Kalibrier-
  datensatzes (10–20 Prompts, Zielmodell-Chat-Template) und was die
  bestehenden 4 Repo-Beispiele sind bzw. beweisen.
- `L0_L1_CHECKLISTE.md` — L0/L1-Analyse, Mainline-vs-BSP-Evidenz und
  Hardware-/Test-Checkliste.
- `scripts/rkllm_convert.py` — Konverter: Dry-Run, Validierung,
  load/build/export, Manifest mit SHA-256.
- `scripts/import_calibration_drafts.py` — manueller Import (ohne Credits):
  rohe `user`/`target`-Paare → Chat-Template-Rendering + Validierung.
- `scripts/idun_eval_harness.py` — Eval-Harness gegen OpenAI-kompatiblen
  Server: Trefferquote, Latenz, tokens/s, JSON/MD-Ergebnis.
- `docs/idun-one/EVAL_PLAN.md` — Eval-Plan (Sige5/NPU vs CPU): Testfälle,
  Metriken, Verfahren, Akzeptanz.
- `docs/idun-one/bench/eval_set.json` — gehaltener Eval-Set (32 Fälle:
  23 Triage, 5 Format, 4 Edge/Review), keine Duplikate mit dem
  Kalibrierdatensatz.
- `docs/idun-one/bench/eval_holdout_fresh.json` — Fresh-Holdout (10),
  v2-Prompt 10/10; Baseline 7/10.
- `docs/idun-one/bench/system_prompt_v2.txt` — v2-Prompt (getestet).
- `docs/idun-one/SIGE5_RUNBOOK.md` — Akzeptanz-/Mess-Runbook fuer den
  Sige5-Lauf (inkl. Messprotokoll/Stolperfallen).
- `tests/test_rkllm_convert.py` — Tests mit fake RKLLM-Toolkit.
- `docs/idun-one/bench/run_cpu_bench.sh` — drei llama.cpp-Läufe und Tokens/s-Ausgabe.
- `docs/idun-one/bench/cpu_fallback.md` — x86-Messung, Reproduktion, Sige5-Plan.
- `docs/idun-one/bench/rkllm_conversion_2026-12-20.md` — erste echte Läufe:
  SmolLM2-135M W4A16/grq und LFM2.5-230M W8A8/normal, inkl. grq/CPU-Befund.

## Quick Start

Dry-Run (ohne Toolkit/Modell-Gebrauch, prüft Pfade/Daten):

```bash
cd /pfad/zu/idun-sdk
python3 scripts/rkllm_convert.py \
  --model /pfad/zu/Qwen2.5-1.5B-Instruct \
  --dataset /pfad/zu/data_quant.json \
  --output /tmp/out.rkllm \
  --dry-run
```

Echter Lauf (x86_64 Ubuntu, Python 3.10–3.12, RKLLM-Toolkit installiert):

```bash
python3 scripts/rkllm_convert.py \
  --model /pfad/zu/Qwen2.5-1.5B-Instruct \
  --dataset /pfad/zu/data_quant.json \
  --output /tmp/out.rkllm \
  --platform RK3576 --dtype W4A16 --cores 2 --optimization-level 0
```

Tests:

```bash
python3 -m pytest tests -q
```

CPU-Referenz (x86, 4 Kerne):

```bash
docs/idun-one/bench/run_cpu_bench.sh \
  /pfad/zu/qwen15.gguf 4 64 "<prompt>"
```

Das Skript nimmt `llama-cli` aus PATH oder `LLAMA_CLI=/pfad/zu/llama-cli`.

## Nächste Schritte

1. Sige5/BPI-M5 Pro beschaften (HER-4) — Voraussetzung für die NPU-Messung.
2. Echten Conversion-Host mit Toolchain v1.3.1 einrichten, Dry-Run prüfen.
3. 1,5B/1,8B W4A16/RK3576 konvertieren, Manifest/Hash prüfen.
4. Auf Sige5 deployen, Smoke-Test, NPU vs. CPU mit denselben Prompts messen.
5. Ergebnis/Entscheidung in Linear HER-7 festhalten; erst dann L1 in die
   idun-sdk-Runtime verdrahten.

Details, Quellen und Grenzen: `docs/idun-one/L1_RKLLM_PREPARATION.md`.
L0/L1-Analyse und Test-/Hardware-Checkliste: `docs/idun-one/L0_L1_CHECKLISTE.md`.
