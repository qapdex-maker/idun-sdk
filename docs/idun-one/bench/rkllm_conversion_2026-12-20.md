# RKLLM-Konvertierung — erster echter Lauf (2026-12-20)

**Ticket:** HER-7 (L1: RKLLM-Workflow vorbereiten)
**Aussage:** Der komplette Konvertierungspfad `HF-Modell → .rkllm` läuft
erstmals **mit dem echten RKLLM-Toolkit** end-to-end auf einem x86-Host.
Zweiter Lauf mit einer anderen Architektur (LFM2.5-230M, W8A8/normal) erfolgreich.
Kein NPU-Inferenztest (kein Sige5), keine Triage-Aussage über die verwendeten
Modelle — die Läufe beweisen die **Toolchain/Architekturabdeckung**, nicht das Modell.

## Ergebnis

| Feld | Wert |
|---|---|
| Modell | HuggingFaceTB/SmolLM2-135M-Instruct (Llama-Architektur) |
| Ausgabe | `SmolLM2-135M-Instruct_W4A16_RK3576.rkllm`, **160.544.852 Bytes** |
| SHA-256 | `c1974d0f70948d20df172df7fac87053b121a6117a33914ea70b96de33418ad8` (manifest-verifiziert) |
| Plattform/Dtype | RK3576, W4A16, `grq`, 2 NPU-Kerne, optimization_level 0, max_context 4096 |
| Toolkit | RKLLM-Toolkit 1.3.1 (airockchip/rknn-llm), Wheel cp312 |
| Host | x86_64, Linux 6.12, glibc 2.41, Python 3.12.16 (uv-Standalone), 4 Kerne, 3 GB RAM |
| Laufzeit | ~6 min (Load + Build + 2 Optimizer-Pässe + Export), Exit 0 |
| Artefakte | `.rkllm` + `.manifest.json` + `convert3.log` unter `idun-one-l1/out/` |

## Nachweisbare Teilschritte (echt, nicht fake)

1. Toolchain: Python 3.12.16 (nur 3.13/3.14 vorhanden → uv-Standalone-Build),
   `torch 2.6.0+cpu`, `transformers 5.8.0`, `numpy 1.26.4`, RKLLM-Wheel
   `rkllm_toolkit-1.3.1-cp312-cp312-linux_x86_64.whl`; `from rkllm.api import RKLLM` ✓
2. Kalibrierdaten: 3 domänenspezifische Beispiele (Triage LOKAL/CLOUD,
   Provider-Zahl), mit SmolLM2-Chat-Template via Tokenizer erzeugt ✓
3. `rkllm_convert.py --dry-run --quiet` gegen echtes Modell/Dataset: Exit 0 ✓
4. Echter Lauf: `load_huggingface` → `build(do_quantization=True, W4A16/grq)`
   → `export_rkllm`; Manifest mit allen Parametern + SHA-256 ✓
5. Verifikation: `sha256sum` identisch mit Manifest-Eintrag ✓

## Zwei ehrliche Befunde aus diesem Lauf

1. **CPU-Load erzwingt float32.** Das Toolkit lehnt `float16` UND `bfloat16`
   auf reinem CPU-Host ab („cpu device not support … switch to float32!“).
   Folge: Qwen2.5-0,5B (fp32 ≈ 2 GB) OOM-te in diesem 3-GB-Container
   (Exit 137, zwei Versuche: fp16 und bf16). **Die 1,5B/1,8B-Zielklasse braucht
   den größeren x86-Host aus dem Plan** (oder CUDA, wo fp16 erlaubt ist) —
   der 135M-Lauf diente genau dazu, die Pipeline trotzdem E2E zu beweisen.
   Zusätzlich warnt das Toolkit: „The grq quantization algorithm finetunes
   the model parameters and is recommended to be used with CUDA.“ → für
   Produktions-Konvertierung CUDA-Host einplanen.
2. **auto_gptq 0.7.1 ist unter Python 3.12 + transformers 5.8.0 nur mit
   Umweg lauffähig:** kein cp312-Wheel, Sdist-Build crasht am CPU-Torch
   (`torch.version.cuda` ist None). Workaround: `BUILD_CUDA_EXT=0` beim
   Bauen; der spätere Import-Fehler (`no_init_weights` aus transformers 5.8.0
   entfernt) ist für den RKLLM-Import irrelevant — RKLLM importiert auto_gptq
   nicht eifrig. Für eine CUDA-Host-Toolchain sollte das Wheel-Set nochmal
   geprüft werden.

## Zweite Architektur: LFM2.5-230M (W8A8/normal, 2026-12-20)

Um zu prüfen, ob der Pfad auch für andere Architekturen funktioniert, wurde
**LiquidAI/LFM2.5-230M** (`Lfm2ForCausalLM`, 14 Layer, 1024 hidden,
65536 Vocab) mit denselben Skript-/Toolkit-Versionen konvertiert. Ergebnis:

| Feld | Wert |
|---|---|
| Modell | `LiquidAI/LFM2.5-230M` (LFM2-Architektur) |
| Ausgabe | `LFM2.5-230M_W8A8_RK3576.rkllm`, **380.250.652 Bytes** |
| SHA-256 | `bb227709fa81d4b18b32d1d5916ae3cfa8c66cf00af257f879fae575a103fd0c` (manifest-verifiziert) |
| Plattform/Dtype | RK3576, W8A8, Algorithmus `normal`, 2 NPU-Kerne, optimization_level 0, max_context 2048 |
| Kalibrierdaten | 4 Beispiele (3 Triage-Fälle + 1 Faktenantwort), Chat-Template |
| Laufzeit | ~34 s (20:47:18 → 20:47:52 inkl. Load/Build/Optimizer/Export), Exit 0 |
| Toolkit | RKLLM-Toolkit 1.3.1, Python 3.12.16, torch 2.6.0+cpu |

Der Lauf ist deutlich kürzer als der SmolLM2-Lauf: 14 Optimizer-Iterationen in
ca. 10 s, Export kurz danach. Das Modell ist klein (230M) und bewusst **nicht**
als Triage-/Produktionsmodell gemeint — der Lauf belegt die Architektur-
Abdeckung und die CPU-Praxistestbarkeit, nicht Modellqualität.

### Befund: `grq` ist auf CPU der Engpass, nicht die Architektur

Der W4A16/`grq`-Lauf ist auf dem 3-GB-Container nicht praktikabel, unabhängig
vom Modell:

- **LFM2.5-230M, W4A16/grq:** erster Optimierungs-Pass (14 Iterationen) lief in
  ca. 5 min, der zweite Pass brauchte ~17 min pro Iteration; der Log stand bei
  5/14 nach 1:28 ohne Fortschritt und ohne `CONVERT-EXIT` (Prozess war beendet).
- **LFM2.5-350M, W4A16/grq:** Exit 137 (SIGKILL; bei 3 GB RAM sehr
  wahrscheinlich OOM) während des zweiten Optimierungs-Passes (0/16).
- **LFM2.5-350M, W8A8/normal:** Build und Optimizer liefen schnell (16
  Iterationen ~17 s), der Export wurde mit Exit 137 beendet (0-Byte-Ausgabe,
  kein Manifest). Der 3,8-GB-Container reicht für den 350M-Export nicht —
  mehr RAM ist unabhängig vom Algorithmus nötig.
- Das Toolkit warnt selbst: „The grq quantization algorithm finetunes the model
  parameters and is recommended to be used with CUDA.“
- **W8A8/`normal`** (LFM2.5-230M) umgeht den Finetune-Pass und
  konvertiert in ~34 s. Das ist die praktikable CPU-Variante für Pipeline- und
  Architektur-Tests.

**Konsequenz:** Für Produktion auf RK3576 bleibt W4A16/`grq` die
qualitätsorientierte Wahl — dann aber auf einem CUDA-Host oder einem deutlich
stärkeren x86-Host. Auf reinem CPU-Host ist W8A8/`normal` der realistische
Test-/Demo-Pfad; die Qualitätsdifferenz ist nicht gemessen und darf nicht
vernachlässigt werden. Der 230M-Lauf ist damit die größte erfolgreiche
CPU-Konvertierung in diesem Setup; 350M braucht einen Host mit mehr RAM (auch
für W8A8). Die 230M/350M-Modelle bleiben klein und für die nuancierte
Triage ungeeignet (siehe L1-Doku, 0,5B-Klasse qualitativ unbrauchbar).

## Dritter Lauf: LFM2.5-350M (W8A8/normal) auf GitHub-Actions-Build-Host (2026-12-21)

Der 350M-Export (auf dem 3,9-GB-Container zweimal SIGKILL, s. Befund oben)
wurde auf einem GitHub-Actions-Runner wiederholt
(`.github/workflows/rkllm-convert.yml`, manueller Start, Commit `a076718`):

| Feld | Wert |
|---|---|
| Modell | `LiquidAI/LFM2.5-350M` (LFM2-Architektur, von HF geladen) |
| Ausgabe | `LFM2.5-350M_W8A8_RK3576.rkllm`, **508.278.644 Bytes** |
| SHA-256 | `2ef3cd820069a72d6651ddbd08a238275b774d20871d07bda9937db21287cc67` (manifest-verifiziert) |
| Plattform/Dtype | RK3576, W8A8, `normal`, 2 NPU-Kerne, optimization_level 0, max_context 2048, load float32 |
| Kalibrierdaten | `data/quant/data_quant_lfm25.json` (4 Beispiele, im Repo) |
| Host | GitHub Actions `ubuntu-latest`, öffentliches Repo: 16 GB RAM / 4 vCPU / x86_64 (Azure) |
| Laufzeit | ~18 s (02:27:32 → 02:27:50, Load+Build+Optimizer+Export), Exit 0 |
| Lauf | https://github.com/qapdex-maker/idun-sdk/actions/runs/50714215116 (success) |

Details:

1. **Lokaler lean Retry (gleicher Tag, Kontext 2048, 4 Samples,
   `MALLOC_ARENA_MAX=1`)** scheiterte wie zuvor in `export_rkllm`: Peak
   3.341 MB used / 578 MB frei, dann SIGKILL — der Export allokiert das
   komplette Ausgabe-Blob (~500 MB) zusätzlich, Bedarf also ~3,9–4,2 GB.
   Lean-Optimierung ist ausgereizt; die Grenze ist real.
2. **Erster Actions-Lauf (50713689955)** scheiterte im Install-Schritt: Auf
   den Runner-Images ist `kernels` vorinstalliert; transformers 5.8.0
   importiert dann seine `hub_kernels`-Integration und crasht mit
   `Either a revision or a version must be specified`. Fix:
   `pip uninstall -y kernels` im Workflow (die lokal bewährte Umgebung hat
   kein `kernels`). Zweiter Lauf (50714215116): success.
3. Artefakt-Download + `sha256sum` gegen das Manifest: identisch. Artefakte
   (`out/`-Zip + Log) liegen unter `idun-one-l1/out/`; die `.rkllm`-Datei
   wird wie bisher nicht ins Repo committet.
4. **Damit ist der Build-Host für die 1,5B/1,8B-Produktionsklasse etabliert**
   (16 GB RAM): gleicher Workflow, andere `model_id` — W8A8/normal läuft dort
   voraussichtlich mit deutlich mehr Zeitbedarf (größere Optimizer-Pässe),
   W4A16/`grq` bleibt CUDA-empfohlen.

## Vierter Lauf: Qwen2.5-1.5B-Instruct (W8A8/normal) auf dem Actions-Build-Host (2026-12-21)

Run 50714977962 (success), gleicher Workflow wie der 350M-Lauf, andere
`model_id`:

| Feld | Wert |
|---|---|
| Modell | `Qwen/Qwen2.5-1.5B-Instruct` (Qwen2-Architektur, von HF geladen) |
| Ausgabe | `Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm`, **2.051.409.748 Bytes** |
| SHA-256 | `b2f7ab8223d099e5e0db97eaaf865d954ad6472c3263538e198d5e05f56e9686` (manifest-verifiziert) |
| Konfiguration | wie 350M-Lauf: RK3576, W8A8/`normal`, 2 Kerne, optimization_level 0, max_context 2048, load float32, 4-Sample-Dataset (LFM-Template-Text) |
| Laufzeit | ~6 min Konvertierung (02:34:40 → Export 02:38:21), Gesamtlauf inkl. Install/Download ~10 min |
| Host | GitHub Actions `ubuntu-latest`, 16 GB RAM — genügt mit deutlichem Puffer (Artefakt 1,9 GB, Konvertierung sauber beendet) |

Ehrliche Einordnung: Größen-/Toolchain-Beweis für die 1,5B-Produktionsklasse.
**Die Quantqualität ist nicht bewertbar** — die Kalibrierdaten sind weiterhin
die 4 Pipeline-Beispiele, keine domänenspezifischen 10–20 Prompts (s.
`CALIBRATION_DATASET.md`, ROADMAP Item 5). Re-Quantisierung mit dem
Produktionsdatensatz ist der nächste Schritt.

## Re-Quantisierung: 1,5B mit Produktionsdatensatz (2026-12-21)

Run 50717208188 (success), gleicher Workflow, `dataset` =
`data/quant/data_quant_qwen25_1.5b.json` (12 Samples), sonst wie der
Vierter Lauf: W8A8/normal, RK3576, 2 Kerne, optimization_level 0,
max_context 2048, load float32.

| Feld | Wert |
|---|---|
| Ausgabe | `Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm`, **2.051.409.748 Bytes** |
| SHA-256 | `683cc3006158e3d6a6a9e325f696dc99dd2e8d0c34c87cdfec946abfe4f719d2` (manifest-verifiziert) |
| Laufzeit | ~4,5 min (02:54:13 → 02:58:40) — schneller als der Vorlauf (andere Kalibrierstichproben) |
| Host | GitHub Actions `ubuntu-latest`, 16 GB RAM |

Die Größe ist identisch zum Vorlauf (gleiches Quantisierungsschema), die
SHA-256 weicht ab — die Kalibrierdaten ändern die Gewichte/Skalen. Dieses
Artefakt ist der Produktionsstand (ersetzt das Vorlauf-Artefakt in
`idun-one-l1/out/`); der Vorlauf bleibt als Größen-/Toolchain-Beweis
erhalten. **Qualität weiterhin nicht gemessen** (Gerät/HER-4) — der Datensatz
ist jetzt produktionsnah, die Evaluation folgt im Benchmark.

## Finale Re-Quantisierung mit 20 Samples (2026-12-21)

Run 50721019180 (success) mit dem vollstaendigen Datensatz (20 Samples),
sonst wie der 12-Sample-Lauf: W8A8/normal, RK3576, 2 Kerne, optimization_level 0,
max_context 2048, load float32.

| Feld | Wert |
|---|---|
| Ausgabe | `Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm`, 2.051.409.748 Bytes |
| SHA-256 | `0e35434393222e6608b7adbfbd04f1caad49930188f630c88c5bf0a7a59a5a5c` (manifest-verifiziert) |
| Veroeffentlicht | `Qapdex/idun-one-rkllm-models` (HF); LFS-OID == SHA-256 geprueft, README englisch mit YAML-Tags |

Finaler Produktionsstand (ersetzt die 12-Sample-Version aus dem Abschnitt
oben). Qualitaet weiterhin nicht auf dem Gerat gemessen (HER-4).

## Offen / Grenzen

- NPU-Inferenz + Sige5-Messung (Hardware, HER-4).
- LFM2.5-230M und LFM2.5-350M W8A8/normal: erledigt (350M via GitHub-Actions-
  Build-Host, s. o.). **grq/W4A16 auf reinem CPU-Host nicht praktikabel**
  (siehe Befund oben) — für W4A16 CUDA-Host einplanen.
- Produktionskonvertierung Qwen2.5-1.5B/1,8B auf größerem Host (RAM ≥ 8 GB
  empfohlen, besser CUDA) — Skript ist bereit, `--dry-run` gegen echtes
  Modell wurde hier gezeigt; W4A16/grq braucht die CUDA-/Größen-Einschränkung.
- Kalibrierdaten für Produktion: 10–20 domänenspezifische Prompts
  (Benchmark-Plan §5.2), nicht die 3/4 Pipeline-Beispiele
  — Doku: `docs/idun-one/CALIBRATION_DATASET.md`.
