# CPU-Fallback-Benchmark (x86-Referenz)

Zweck: belastbare Baseline für den Fallback-Pfad **GGUF/llama.cpp auf CPU** —
nicht für die NPU. Die Zahlen sind x86, nicht Sige5; sie zeigen, was der
CPU-Pfad auf einem anderen Teststand kann, und sind damit keine direkte
NPU-vs-CPU-Rechenschaft.

## Messung am 2026-12-19 (x86_64, 4 Kerne)

- Binär: `llama.cpp/build/bin/llama-cli` (build `b1-ca6e2e4`)
- Modell: `qwen15.gguf`, Qwen2.5-1.5B, Q4_K_M (Medium), 941 MB
- Threads: 4, neue Tokens: 64, Prompt: „Explain in two sentences why a local
  triage agent should escalate uncertain network events to the cloud.“
- Drei Läufe, identische Eingabe; Warm-up nicht separat verworfen (die
  Läufe sind kurz und stabil).

| Run | Prompt t/s | Generation t/s |
|---|---|---|
| 1 | 117,7 | 24,0 |
| 2 | 123,4 | 24,6 |
| 3 | 125,9 | 25,3 |
| **Median** | — | **24,6** |

Das entspricht dem Emulationsbericht (~25 tok/s für 1,5B, x86 4 Kerne) und
bestätigt die Größenordnung. Ein zweiter Durchlauf mit `run_cpu_bench.sh`
lieferte 23,0 / 23,5 / 25,0 tok/s (Median 23,5); die Streuung zwischen
Durchläufen liegt bei ~23–25. Für Entscheidungen mehrere Läufe/Median
verwenden, nicht einen einzelnen. Die 0,5B-Referenz (~55 tok/s) bleibt eine
eigene Messung/Angabe aus dem Bericht; hier nicht wiederholt.

## Reproduzieren

```bash
cd /pfad/zu/idun-sdk
LLAMA_CLI=/opt/data/work/llama.cpp/build/bin/llama-cli \
  docs/idun-one/bench/run_cpu_bench.sh /opt/data/work/qwen15.gguf 4 64 "<prompt>"
```

Oder direkt (Model/Binary im Arbeitsraum; im Repo ggf. Pfade anpassen):

```bash
/opt/data/work/llama.cpp/build/bin/llama-cli \
  -m /opt/data/work/qwen15.gguf -t 4 -n 64 \
  --no-display-prompt \
  -p "Explain in two sentences why a local triage agent should escalate uncertain network events to the cloud."
```

Die Zeile `[ Prompt: ... | Generation: ... ]` ist die Auswertung; das Skript
druckt drei Läufe.

## Was diese Messung nicht abdeckt

- Keine TTFT/Prefill-Kurve, keine Thermik/Power, kein Peak-RSS.
- Kurze Generierung (64 Tokens), keine langen Kontexte.
- Keine Qualitäts-/Triage-Bewertung; die 2/3-Triage im Emulationsbericht
  stammt von dort (Code-Review → CLOUD ✓, Hauptstadt → LOKAL ✓,
  BLE-Erklärung → CLOUD ✗, aber in die sichere Richtung).
- Q4_K_M vs. W4A16 ist eine andere Quantisierung; der Vergleich mit dem
  NPU-Pfad ist nur bei gleichen Prompts/Hardware aussagekräftig.

## Sige5-Plan

1. ARM64-llama.cpp auf dem Sige5 bauen/bereitstellen (gleiche llama.cpp-
   Version oder dokumentierte Abweichung).
2. Dasselbe Skript mit dem Sige5-Binary, demselben GGUF/Q4_K_M-Modell,
   4 Threads (oder dokumentierten Kernzahl) und 64 Tokens, drei Läufe.
3. Dasselbe Prompt-Set für die Triage fahren und die 2/3-Referenz prüfen.
4. Erst dann NPU-RKLLM mit denselben Prompts/Token-Längen messen
   (siehe `../L1_RKLLM_PREPARATION.md`, Abschnitt 5).
5. Ergebnisprofil: Gerät, Modell, Quantisierung, Threads, Tokens/s,
   Triage, Thermik/Power, Fehler/Fallback. In HER-7 festhalten.

Die CPU-Referenz ist der Notfallpfad, wenn der RKNPU-Treiber im blobless
Flipper-OS-Kernel nicht nutzbar ist — nicht nur ein Backup für den Fall,
dass die NPU langsamer ist. Beide Pfade sollten im L1-Log sichtbar machen,
welcher bedient hat.
