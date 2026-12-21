# IDUN ONE — L1: RKLLM-Workflow vorbereiten (HER-7)

**Status:** Vorbereitung und erste echte Konvertierungsläufe umgesetzt
(2026-12-20): SmolLM2-135M W4A16/grq (Pipeline-Beweis) und LFM2.5-230M
W8A8/normal (zweite Architektur). Die NPU-Inferenz/Messung auf dem Sige5 ist
hardwaregebunden und noch nicht ausgeführt. Alle Zahlen unten sind mit Quelle
und Plattform markiert; nichts davon ist ein Messergebnis auf dem IDUN-ONE-Gerät.

- **Ticket:** HER-7 — L1: RKLLM-Workflow vorbereiten (Zielklasse 1–4B)
- **Datum:** 2026-12-19, Stand 2026-12-20
- **Artefakte (Repo):** `scripts/rkllm_convert.py`,
  `tests/test_rkllm_convert.py`, `docs/idun-one/bench/run_cpu_bench.sh`,
  `docs/idun-one/bench/cpu_fallback.md`, dieser Bericht.
  Befehle aus dem Repo-Root; dieser Bericht liegt unter `docs/idun-one/`.
- **Scope:** HF-LLM → `.rkllm` auf einem x86_64-Ubuntu-Host, Deployment und
  Messplan für RK3576/Sige5. Kein Training, keine STT/Vision (das ist
  RKNN-Toolkit2), keine 8B-Zielklasse.

---

## 1. Ziel und Ausgangslage

L1 soll so viel wie möglich **auf dem Gerät** machen: kleine Triage, Zusammen-
fassungen, Feldnotizen — ohne Cloud-Call. Die Hardware ist ein RK3576 mit
6 TOPS RKNPU (Flipper One / ArmSoM Sige5 / BPI-M5 Pro), standardmäßig 8 GB
RAM (16-GB-Variante optional). Der RP2350-Wächter (L0) bleibt separates
Always-on-Hardware; L1 läuft auf dem RK3576.

Die zentrale offene Frage ist nicht „konvertiert das Modell?“, sondern
**„lohnt die NPU für 1–4B gegen die CPU-Fallback-Pfad?“**. Die vorliegenden
Zahlen sprechen dagegen, das vorauszusetzen:

- Auf x86 (4 Kerne) lief Qwen2.5-1.5B Q4_K_M ca. **25 tok/s** und Triage
  2/3 korrekt; 0,5B war ca. 55 tok/s schnell, aber qualitativ unbrauchbar
  (IDUN_ONE_EMULATIONSBERICHT.md). Nachgemessen am 2026-12-19: 24,0 /
  24,6 / 25,3 tok/s (Median 24,6); ein zweiter Durchlauf 23,0 / 23,5 /
  25,0 (Median 23,5). Details und Skript: `bench/cpu_fallback.md`.
- Offizielle RK3576-RKLLM-Zahlen für 1,8B w4a16 liegen bei ca.
  **13,55 tok/s** (TTFT ~766 ms, ~975 MB) — langsamer als der x86-CPU-Pfad
  für eine ähnliche Größe, und auf anderer Hardware/Quantisierung.
- Ein 8B-Modell ist nach ~5,6 tok/s (Ticket/Konzept) für Interaktivität
  zu träge; 4B liegt offiziell bei ~4,9–6,6 tok/s, 3B bei ~9 tok/s.

Die NPU kann trotzdem den Ausschlag geben — bei Energie, Latenz bei langem
Kontext, Batch/Parallelität oder wenn die Sige5-CPU deutlich langsamer ist
als der x86-Teststand. Genau das muss mit denselben Prompts auf derselben
Hardware gemessen werden. Bis dahin ist „NPU = schneller“ eine Hypothese.

### 1.1 Messwerte mit Quelle (nicht Sige5!)

| Größe | Pfad | Dtype | Tokens/s | TTFT | Quelle / Plattform |
|---|---|---|---|---|---|
| 0,5B | Qwen2 | w4a16 | 32,56 | 342 ms | offizielles RK3576-Benchmark |
| 0,5B | Qwen2.5 (CPU, x86 4 Kerne) | Q4_K_M | ~55 | — | Emulationsbericht, x86 |
| 1,5B | RWKV7 | w4a16 | 10,18 | 1572 ms | offizielles RK3576-Benchmark |
| 1,5B | Qwen2.5 (CPU, x86 4 Kerne) | Q4_K_M | ~25 | — | Emulationsbericht, x86; Triage 2/3 |
| 1,8B | InternLM2 | w4a16 | 13,55 | 766 ms | offizielles RK3576-Benchmark |
| 2B | Gemma2 | w4a16 | 9,14 | 998 ms | offizielles RK3576-Benchmark |
| 3B | TeleChat2 | w4a16 | 8,97 | 1154 ms | offizielles RK3576-Benchmark |
| 3,8B | Phi3 | w4a16 | 6,58 | 1829 ms | offizielles RK3576-Benchmark |
| 4B | MiniCPM3 | w4a16 | 4,87 | 2537 ms | offizielles RK3576-Benchmark |
| ~8B | unbekannt/ältere Referenz | w4a16 | ~5,6 | — | Ticket/Konzept; nicht in `benchmark.md` |

Offizielle Zahlen: max. CPU/NPU-Frequenz, Seqlen 128, 64 neue Tokens,
`optimization_level=0`. Sie sind **nicht** auf dem Sige5 und nicht mit unseren
Triage-Prompts gemessen. Die CPU-Zahlen sind x86, nicht Sige5. Ein Vergleich
„NPU vs. CPU“ ist daraus nicht ableitbar.

**Wichtige Konsequenz:** 0,5B ist trotz hoher Tokens/s für die nuancierte
Triage nicht ausreichend (Emulationsbericht: Sprachinstabilität, falsche
Eskaltung). 4B ist auf der NPU deutlich träger. Die realistische Zielklasse
für On-Device-Triage liegt bei ~1,5–1,8B; 4B nur für background/summary-
Tasks mit akzeptabler Latenz.

---

## 2. Toolchain für die Konvertierung (x86_64)

Die Konvertierung läuft auf einem PC, nicht auf dem Sige5. Das RKLLM-Toolkit
(`airockchip/rknn-llm`) erzeugt das `.rkllm`; die Inferenz läuft später auf
der NPU.

**Host-Anforderungen**

- x86_64, Ubuntu (20.04/22.04 werden in den Docs empfohlen), ausreichend
  RAM/Platte für Modell + Kalibrierdaten + Build.
- Python **3.10–3.12** (v1.3.1; für Python 3.12 vor dem Installieren
  `export BUILD_CUDA_EXT=0`). Das Skript selbst ist für Python 3.8+
  geschrieben, das Toolkit braucht die genannten Versionen.
- Git; optional CUDA, wenn `load_device=cuda` gewünscht ist (sonst `cpu`).

**Installieren (Beispiel, Version/Wheel an die Toolchain anpassen)**

```bash
git clone https://github.com/airockchip/rknn-llm.git
cd rknn-llm
python3.12 -m venv .venv
. .venv/bin/activate
export BUILD_CUDA_EXT=0          # für Python 3.12
# passendes Wheel aus rkllm-toolkit/packages wählen (cp312 = Python 3.12):
pip install ./rkllm-toolkit/packages/rkllm_toolkit-1.3.1-cp312-*.whl
python -c "from rkllm.api import RKLLM; print('RKLLM import ok')"
```

Falls das Wheel nicht passt: die offizielle RKLLM_SDK-Paketquelle mit Fetch-
Code `rkllm` verwenden oder eine Wheel mit passender Python-Version/
Architektur wählen. Nicht blind eine cp310-Wheel unter Python 3.12 installieren.

**Modell und Kalibrierdaten**

- Modell als lokaler Ordner bereitstellen (`config.json` muss liegen), z. B.
  mit `hf download Qwen/Qwen2.5-1.5B-Instruct --local-dir ./models/...`
  oder `huggingface-cli download`. Das Skript akzeptiert bewusst keine HF-
  Repo-ID direkt, damit der Pfad und die Version nachvollziehbar bleiben.
- Kalibrierungs-Datei: JSON-Liste von Objekten mit string-feldigen
  `"input"` und `"target"` (Prompt inkl. Chat-Template, Zieltext). Das
  offizielle `examples/rkllm_api_demo/export/data_quant.json` ist ein
  Startpunkt; für Produktion domänenspezifische Q&A aus den echten Use
  Cases (Triage, Notizen, Docs-Q&A) verwenden. Das Skript validiert die
  Struktur, erzeugt aber keine Kalibrierdaten — dafür ist
  `generate_data_quant.py`/ein eigener Generator nötig (transformers+torch,
  Modell laden, Generieren, JSON schreiben).

---

## 3. Konvertierungsskript

`scripts/rkllm_convert.py` ist der hostseitige Orchestrierer. Es ist
stdlib-only und importiert das RKLLM-Toolkit erst beim echten Lauf; deshalb
funktionieren `--help` und `--dry-run` ohne Toolkit.

### 3.1 Aufruf

Dry-Run zuerst (prüft Pfade/Daten, zeigt die API-Parameter, importiert
nichts):

```bash
python3 scripts/rkllm_convert.py \
  --model ./models/Qwen2.5-1.5B-Instruct \
  --dataset ./data/data_quant.json \
  --output ./out/Qwen2.5-1.5B-Instruct_W4A16_RK3576.rkllm \
  --dry-run
```

Echter Lauf:

```bash
python3 scripts/rkllm_convert.py \
  --model ./models/Qwen2.5-1.5B-Instruct \
  --dataset ./data/data_quant.json \
  --output ./out/Qwen2.5-1.5B-Instruct_W4A16_RK3576.rkllm \
  --platform RK3576 --dtype W4A16 --cores 2 --optimization-level 0
```

`--quiet` gibt bei Dry-Run eine JSON-Zusammenfassung und bei Erfolg eine
JSON-Zeile aus (gut für Logs/Cron). `--force` überschreibt eine existierende
Ausgabe; ohne `--force` bricht das Skript ab, um alte Modelle nicht zu
überschreiben.

### 3.2 Parameter

| Parameter | Default | Bedeutung |
|---|---|---|
| `--model` | required | lokaler HF-Modellordner mit `config.json` |
| `--dataset` | required | Kalibrierungs-JSON (`[{input,target}, ...]`) |
| `--output` | required | Ausgabe, muss auf `.rkllm` enden |
| `--platform` | `RK3576` | Zielplattform; `RK3588`, `RK3562`, `RV1126B` auch möglich |
| `--dtype` | `W4A16` | `W4A16`, `W4A16_GX`, `W8A8`, `W8A8_GX` |
| `--algorithm` | automatisch | `grq` für W4A16, `normal` für W8A8 (offizielle Empfehlung) |
| `--cores` | 2 (RK3576) / 3 (RK3588) | NPU-Kerne |
| `--optimization-level` | `0` | 0–3; 0 ist laut offiziellem Benchmark für Runtime-Performance vorgesehen |
| `--max-context` | `4096` | Max-Kontext in Tokens |
| `--hybrid-rate` | `0` | Hybrid-Mixed-Precision-Anteil |
| `--load-device` | `cpu` | `cpu` oder `cuda` (Laden der Gewichte auf dem Host) |
| `--load-dtype` | `float16` | `float32`/`float16`/`bfloat16` beim Laden |
| `--force` | aus | bestehende Ausgabe überschreiben |
| `--manifest` | `<output>.manifest.json` | Prüfmanifest |
| `--dry-run` | aus | Plan/Prüfung ohne Conversion |
| `--quiet` | aus | nur Fehler/Ergebnis (JSON im Dry-Run/Erfolg) |

### 3.3 Was das Skript tut

1. Validiert Modellordner (`config.json`), Kalibrierdaten (nicht-leere Liste,
   string-feldige `input`/`target`), Ausgabeendung und Existenz.
2. Bei echtem Lauf importiert es `rkllm.api.RKLLM` und meldet klar, wenn das
   Toolkit fehlt (Exit 2, mit Install-Hinweis).
3. Ruft in Reihenfolge `load_huggingface(...)`, `build(do_quantization=True,
   ...)` und `export_rkllm(...)` auf und prüft die Rückcodes.
4. Prüft, dass die Ausgabe existiert und nicht leer ist.
5. Schreibt ein JSON-Manifest mit Tool-/Python-/Host-Info, allen
   Conversion-Parametern, Modell-/Datensatzpfaden, Dateigröße und SHA-256 der
   `.rkllm`. Das Manifest ist die Spur für spätere Deployment-Prüfungen.

Exit-Codes: `0` ok, `2` Nutzungs-/Abhängigkeits-/Validierungsfehler,
`4` Conversion-/Export-/API-Fehler (API-Rückcodes werden durchgereicht,
falls 0 ≠ Fehler kodiert).

### 3.4 Grenzen des Skripts

- Keine Inferenz, kein Benchmark, keine NPU-Messung.
- Kein Modelldownload, keine Kalibrierdatengenerierung, kein Deployment.
- Kein Ersatz für die offizielle Toolkit-Doku; die API-Signatur ist an
  v1.3.1 angelehnt. Bei anderen Toolkit-Versionen kann ein Parameter/Name
  abweichen — dann Fehlermeldung/Exit-Code, stillschweigend falsch konvertiert.
- Das `.rkllm` ist plattform-/runtime-spezifisch; ein RK3588-Modell wird
  nicht auf RK3576 laufen.

### 3.5 Verifikation in diesem Arbeitsschritt

Geprüft (ohne echtes Toolkit/Modell/Gerät):

- `--help` und `--dry-run` (inkl. `--quiet --dry-run`) laufen ohne RKLLM.
- Mit einem fake `rkllm.api.RKLLM` laufen load/build/export in der richtigen
  Reihenfolge; die Build-Parameter sind `RK3576`, `W4A16`, `grq`, 2 Kerne,
  Optimierung 0.
- Manifest enthält SHA-256, der mit der erzeugten Datei übereinstimmt;
  Kalibrierstahlen werden korrekt gezählt.
- Validierungen greifen: falsche Ausgabeendung, existierende Ausgabe ohne
  `--force`, Dataset ohne `target`, fehlendes Toolkit → Exit 2 mit klarem
  Hinweis.

**Echte Läufe 2026-12-20** (Toolkit 1.3.1, Python 3.12.16, torch 2.6.0+cpu):

- SmolLM2-135M-Instruct → W4A16/grq: Exit 0, 160.544.852 Bytes,
  SHA-256 `c1974d0f…33418ad8` manifest-verifiziert; Pipeline-Beweis, kein
  Triage-Modell.
- LFM2.5-230M → W8A8/normal: Exit 0, 380.250.652 Bytes,
  SHA-256 `bb227709…5a103fd0c` manifest-verifiziert; zweite Architektur
  (`Lfm2ForCausalLM`), kein Triage-Modell, ~34 s gesamt.
- `rkllm_convert.py --dry-run` gegen echtes Qwen2.5-0.5B + echte Kalibrierdaten
  (8 Beispiele, Chat-Template), Exit 0.

**Nicht geprüft:** NPU-Inferenz und Sige5-Messung (Hardware, HER-4),
Produktionskonvertierung 1,5B/1,8B (braucht ≥8 GB RAM bzw. CUDA) sowie
grq/W4A16 auf reinem CPU-Host (nicht praktikabel; W8A8/normal ist die
CPU-Variante). Details: `bench/rkllm_conversion_2026-12-20.md`.

---

## 4. Deployment auf Sige5 / Flipper One

1. `.rkllm` + Manifest (SHA-256, Toolkit-Version) per SCP/USB auf das Gerät
   kopieren; Ort z. B. `/opt/models/` oder das App-Modellverzeichnis.
2. **Runtime-Version prüfen:** Das `.rkllm` muss zum vorhandenen
   `librkllmrt`/Demo/Server passen. Toolkit- und Runtime-Version im
   Manifest notieren; keine Mischformen. Bei Unsicherheit vor dem ersten
   echten Modell mit einem kleinen/Testmodell laden.
3. Smoke-Test: Modell laden, kurze Generierung, `RKLLM_LOG_LEVEL=1` für
   Latenz/Speicher, `eval_perf_watch_cpu.sh` bzw.
   `eval_perf_watch_npu.sh` (aus dem Toolkit) für CPU/NPU-Auslastung.
4. **Blobless-Kernel-Prüfpunkt:** Flipper OS will keine Binary-Blobs; der
   RKNPU-Treiber ist Rockchip-Vendor-Code. Ist die NPU im mainline/blobless
   Kernel nicht nutzbar, fällt der Fallback auf GGUF/CPU (llama.cpp) zurück.
   Der Konvertierungslauf bleibt nützlich (Modell/Quantisierung dokumentiert),
   aber die Inferenz muss den Fallback-Pfad nutzen. Das muss früh getestet
   werden, nicht erst bei der Demo.
5. Latenz/Speicher/Thermik mit dem L0-Power-Meter erfassen; die Energie-
   telemetrie aus L0 ist hier nutzbar („was kostet der Gedanke?“).
6. Im L1-Runtime-Log festhalten, welcher Pfad bedient hat (NPU vs. CPU),
   damit ein stiller Fallback nicht als NPU-Erfolg gezählt wird.

---

## 5. Benchmark-Plan 1–4B

### 5.1 Matrix

- Modelle: 0,5B (Nur Referenz/Qualitätsgrenze), 1,5B, 1,8B, 4B (falls verfügbar)
  — unterstützte Architekturen prüfen (Qwen2/Qwen2.5/Qwen3, Llama, Phi usw.).
- Quantisierung: primär W4A16 (`grq`), Vergleich W8A8 (`normal`) und
  ggf. W4A16_G128; nicht mischen ohne Angabe.
- Ziel: RK3576 NPU (2 Kerne) vs. CPU-Fallback GGUF Q4_K_M auf demselben
  Sige5. Zusätzlich x86-CPU nur als historische Referenz, nicht als
  Gegenüber.
- Kontext: 2048 und 4096 (je nach Modell/Runtime); Prompt-Länge und
  Generatillänge fix (z. B. 64 neue Tokens), Warm-up-Lauf verwerfen, 3
  Wiederholungen, Median/Min/Max berichten.
- Frequenzen: offizielle Skripte für max. CPU/NPU-Frequenz verwenden, damit
  Messungen reproduzierbar sind; Takt/thermische Throttling notieren.

### 5.2 Metriken

- Output-Tokens/s (Decode), TTFT, Prompt-Tokens/s (Prefill), Peak-RSS,
  CPU-/NPU-Auslastung, Thermik, Leistung (L0-Meter), Triage-Genauigkeit,
  Quality/Errors (Hänge, Timeout, Leaks).
- Triage: die drei Kernfälle aus dem Emulationsbericht (BLE → LOKAL,
  Code-Review → CLOUD, Hauptstadt → LOKAL) plus 10–20 domänenspezifische
  Prompts (Deutsch/Englisch, kurz/lang). Bewertung mit festem Rubrik;
  „sichere Richtung“ (unnötiger Cloud-Call statt falscher lokaler Antwort)
  separat zählen.
- Nicht nur Tokens/s: eine 30-tok/s-Antwort mit falscher Triage ist
  schlechter als 12 tok/s mit 3/3.

### 5.3 Akzeptanz / Entscheidung

- Konvertierungsskript ist reproduzierbar (Dry-Run, Manifest, Hash).
- Modell lädt auf dem Sige5; Smoke-Test ohne Crash; Fallback dokumentiert.
- Kern-Triage ≥ 3/3 (besser: alle Domänen-Fälle, die für den Use Case
  relevant sind); 0,5B bleibt aus der Triage-Auswahl.
- NPU-vs-CPU-Entscheidung auf Basis gleicher Prompts/Hardware: NPU nur,
  wenn es für den echten Use Case (Latenz, Energie, Kontext, Parallelität)
  messbar besser ist. Sonst CPU/GGUF bevorzugen (einfacher, weniger
  Treiber-/Versionsrisiko).
- 4B nur bei akzeptabler Latenz/Thermik; 8B bleibt außerhalb.

### 5.4 Messdaten erfassen

Ein Ergebnisprofil pro Lauf: Datum, Gerät (Sige5/BPI-M5 Pro), Modell,
Dtype/Algorithmus, Kerne, Kontext, Toolkit-/Runtime-Version, Quantisiert-
Datei+SHA-256, Prompt-Set, Metriken, Fehler/Fallback. Die Werte gehören in
Linear HER-7 bzw. einen Nachweis im Workspace, nicht nur in diese Notiz.

---

## 6. CPU-Fallback-Plan

- Ziel: ein first-class Fallback, kein Fehlerpfad. GGUF via llama.cpp auf
  ARM64 (Sige5), gleiches Modell/Tokenizer/Chat-Template wie die NPU-Vor-
  möglichkeit (Quantisierung kann abweichen — das als Confound dokumentieren).
- Vorhandene Basis (x86, 4 Kerne, nicht Sige5): 0,5B ~55 tok/s aber
  qualitativ unbrauchbar; 1,5B ~25 tok/s, Triage 2/3, Fehler meist in die
  sichere Richtung (unnötiger Cloud-Call). Diese Zahlen sind Startpunkt
  für die Erwartung, kein Sige5-Nachweis.
- Auf Sige5: gleiche Prompts/Generatillänge, llama.cpp-Benchmark, Triage
  erneut messen; dann NPU vs. CPU vergleichen. Wenn die Sige5-CPU deutlich
  langsamer ist als der x86-Teststand, kann die NPU trotz niedrigerer
  Tokens/s sinnvoll sein (Energie/Parallelität) — messen, nicht annehmen.
- Trigger für Fallback: NPU-Treiber/Modell lädt nicht, Thermik/Power,
  Latenz unter der Zielmarke, Qualität unter der Schwelle. Im Log und in
  der Oberfläche sichtbar machen; der Nutzer muss wissen, dass der Cloud-
  oder CPU-Pfad genutzt wurde.
- Der Fallback sollte auch dann funktionieren, wenn die NPU-Driver-Blobs
  im Flipper-OS-Kernel fehlen; deshalb ist der CPU-Pfad nicht „Nice-to-have“,
  sondern die Notfallarchitektur.

---

## 7. Risiken / Prüfpunkte

1. **NPU-Treiber im blobless Flipper-OS-Kernel:** Vendor-Code, nicht
   garantiert nutzbar. Früh mit einem kleinen Modell/Load-Test prüfen;
   Fallback einplanen.
2. **Runtime-/Toolkit-Versionsmismatch:** `.rkllm` ist nicht portabel über
   Runtime-Versionen/Plattformen. Versionsmatrix im Manifest führen.
3. **Modell-/Quantisierungsqualität:** Kalibrierdaten bestimmen die
   Quantisierungsqualität; generische Daten sind ein Startpunkt, nicht
   Produktionsqualität. W4A16 vs. W8A8 vergleichen; 0,5B-Qualität aus-
   schließen.
4. **RAM/Thermik/Power:** 8 GB reichen für 1–4B laut Konzept, aber NPU-Last
   und Gehäuse müssen gemessen werden; 16-GB-Variante prüfen.
5. **Modellunterstützung:** Nicht jede Architektur/Tokenizer-Tiefe wird vom
   Toolkit unterstützt; vor dem Bulk-Convert ein Modell testen.
6. **Rechte/Lizenzen:** Modell- und Toolkit-Lizenzen für den Einsatz
   prüfen (nicht Teil dieser Vorbereitung, aber Demo/Produktion).

---

## 8. Checkliste / nächste Schritte

- [ ] Sige5/BPI-M5 Pro beschaffen (HER-4) — Voraussetzung für die NPU-
      Messung; bis dahin bleibt es bei Vorbereitung/CPU-Referenz.
- [x] x86-Conversion-Host mit Toolchain v1.3.1 (Python 3.10–3.12) einrichten.
      *Erledigt 2026-12-20 im Hermes-Container (Python 3.12.16 via uv,*
      *torch 2.6.0+cpu, transformers 5.8.0); siehe*
      *`bench/rkllm_conversion_2026-12-20.md`.*
- [x] `rkllm_convert.py --dry-run` gegen ein echtes Modell/Dataset laufen lassen.
      *Erledigt 2026-12-20 gegen Qwen2.5-0.5B-Instruct + echte Kalibrierdaten*
      *(8 Beispiele, Chat-Template), Exit 0.*
- [x] Erste echte Konvertierung E2E: **SmolLM2-135M-Instruct →
      `.rkllm` (RK3576, W4A16/grq)** mit echtem Toolkit v1.3.1, Exit 0,
      SHA-256 manifest-verifiziert (2026-12-20). *Pipeline-Beweis, kein
      Triage-Modell.* Qwen2.5-0,5B+ braucht einen größeren Host: das Toolkit
      erzwingt float32 beim CPU-Load (fp16/bf16 abgelehnt), 0,5B OOM-te bei
      3 GB RAM; `grq` wird offiziell „with CUDA“ empfohlen. Details:
      `bench/rkllm_conversion_2026-12-20.md`.
- [x] Zweite Architektur E2E: **LFM2.5-230M → `.rkllm` (RK3576,
      W8A8/normal)** mit echtem Toolkit, Exit 0, 380.250.652 Bytes,
      SHA-256 manifest-verifiziert (2026-12-20). *Architektur-/Pipeline-Beweis,
      kein Triage-Modell.* grq/W4A16 ist auf CPU nicht praktikabel (zweiter
      Optimierungs-Pass ~17 min/Iteration; 350M Exit 137/OOM); W8A8/normal
      konvertiert in ~34 s.
- [ ] Qwen2.5-1.5B (bzw. 1,8B) W4A16/RK3576 konvertieren; Manifest/Hash
      prüfen. *(Braucht x86-Host mit ≥8 GB RAM bzw. CUDA — im 3-GB-Container
      nachweislich nicht machbar, s. o.)*
- [ ] Produktions-Kalibrierdatensatz (10–20 domänenspezifische Prompts,
      Zielmodell-Chat-Template) generieren und die Produktionskonvertierung
      damit neu laufen lassen. *Dokumentation:*
      `docs/idun-one/CALIBRATION_DATASET.md`; die 4 Repo-Beispiele sind nur
      Pipeline-Beispiele.*
- [ ] Auf Sige5 deployen, Smoke-Test, NPU-Lade-/Inferenztest; bei Bedarf
      CPU-Fallback.
- [ ] Benchmark-Matrix (0,5B/1,5B/1,8B/4B, W4A16/W8A8, NPU vs. CPU) mit
      denselben Prompts; Ergebnisse in HER-7.
- [ ] Entscheidung dokumentieren: NPU, CPU/GGUF oder hybrid; erst dann L1
      in die idun-sdk-Runtime verdrahten.

---

## 9. Quellen

- `airockchip/rknn-llm` — README (v1.3.1, Python 3.10–3.12, Support),
  `examples/rkllm_api_demo/export/export_rkllm.py` (API-Signatur),
  `benchmark.md` (RK3576-Tabelle), `generate_data_quant.py` (Kalibrierdaten).
- FriendlyELEC Wiki „NPU“ (RK3576-Konvertierung, RK3576 = 2 Kerne,
  W4A16/grq).
- Seeed/SenseCraft „How to Run LLM Models on RK3576“ (Konvertierungsskript,
  Deployment).
- Armsom „Introduction to RKLLM“ (Python-Interface/Workflow).
- `IDUN_ONE_KONZEPT.md` (Architektur, Zielklasse, offene Prüfpunkte) und
  `IDUN_ONE_EMULATIONSBERICHT.md` (CPU-Fallback-Messungen 0,5B/1,5B) im
  Workspace.
- Linear HER-7 (Ticket/Akzeptanz).

**Hinweis:** Die offiziellen Benchmarkzahlen stammen aus der RKLLM-
Doku und gelten für max. Takte/feste Sequenzlängen; sie sind keine
Garantie für das Sige5-Gerät, den Flipper-One-Stack oder unsere Prompts.
