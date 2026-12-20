# RKLLM-Konvertierung — erster echter Lauf (2026-12-20)

**Ticket:** HER-7 (L1: RKLLM-Workflow vorbereiten)
**Aussage:** Der komplette Konvertierungspfad `HF-Modell → .rkllm` läuft
erstmals **mit dem echten RKLLM-Toolkit** end-to-end auf einem x86-Host.
Kein NPU-Inferenztest (kein Sige5), keine Triage-Aussage über das
verwendete Modell — dieser Lauf beweist die **Toolchain**, nicht das Modell.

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

## Offen (unverändert)

- NPU-Inferenz + Sige5-Messung (Hardware, HER-4).
- Produktionskonvertierung Qwen2.5-1.5B/1,8B auf größerem Host (RAM ≥ 8 GB
  empfohlen, besser CUDA) — Skript ist bereit, `--dry-run` gegen echtes
  Modell wurde hier gezeigt.
- Kalibrierdaten für Produktion: 10–20 domänenspezifische Prompts
  (Benchmark-Plan §5.2), nicht die 3 Pipeline-Beispiele.
