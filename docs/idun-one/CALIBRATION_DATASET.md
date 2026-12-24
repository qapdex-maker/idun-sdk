# IDUN ONE — Kalibrierdatensatz für die RKLLM-Quantisierung (L1 / HER-7)

**Stand:** 2026-12-21. Der Datensatz steuert die **Quantisierungsqualität**
(Aktivierungs-Kalibrierung in `build(do_quantization=True)`), nicht die
Funktionstüchtigkeit der Pipeline — die ist E2E bewiesen
(`bench/rkllm_conversion_2026-12-20.md`).

## Was existiert heute

| Datei | Samples | Template | Genutzt für |
|---|---|---|---|
| `data/quant/data_quant_lfm25.json` (im Repo) | 4 | LFM/ChatML-Format | LFM2.5-230M W8A8, LFM2.5-350M W8A8 (Actions), Qwen2.5-1.5B W8A8 (Actions) |
| `data/quant/data_quant_qwen25_1.5b.json` (im Repo, neu 2026-12-21) | 12 | Qwen-ChatML, deutsch | Produktionsdatensatz für Qwen2.5-1,5B (Re-Quantisierung in Arbeit) |
| `idun-one-l1/data/data_quant_smollm.json` (Workspace) | 3 | SmolLM2-Chat-Template | SmolLM2-135M W4A16/grq |
| `idun-one-l1/data/data_quant.json` (Workspace) | 8 | Qwen-Chat-Template | Dry-Run gegen Qwen2.5-0.5B-Instruct |

Die 4 Repo-Beispiele sind **Pipeline-Beispiele**: 3 Triage-Fälle
(LOKAL/CLOUD-Entscheidung) + 1 Faktenantwort. Sie beweisen das Format und
laufen durch jede Konvertierung — sie sind **keine Produktionskalibrierung**.
Die bisherigen `.rkllm`-Artefakte (inkl. der 1,5B-Läufe) sind damit
Größen-/Toolchain-Beweise; ihre Quantqualität ist nicht bewertbar und wird
mit Produktionskalibrierung **neu zu erzeugen** sein.

## Warum das für Produktion nicht reicht

- **Umfang:** Plan-Anforderung (Benchmark-Plan §5.2, Risiken §7.3) sind
  **10–20 domänenspezifische Prompts**; 4 generische Beispiele decken die
  Aktivierungsverteilung der Ziel-Domain nicht ab.
- **Template:** Samples müssen mit dem **Chat-Template des Zielmodells**
  erzeugt werden (wie airockchips `generate_data_quant.py` es macht).
  LFM-formatierte Strings in einer Qwen-Kalibrierung sind ein Kompromiss.
- **Diversität:** Triage-Entscheidungen (LOKAL/CLOUD), Provider-/Fakten-,
  Zahlen-, Fehler- und Tool-/Guardrail-Fragen — die realen Eingabeklassen
  des IDUN-ONE-Assistenten, nicht nur ein Musterfall.

## Anforderungen an den Produktionsdatensatz

1. **Format:** JSON-Liste `[{"input": str, "target": str}, …]` — validiert
   `scripts/rkllm_convert.py` (nicht-leere Liste, String-Felder).
2. **Umfang:** 10–20 Beispiele, alle Ziel-Domänen-Klassen, erzeugt mit dem
   Tokenizer/Chat-Template des jeweiligen Zielmodells.
3. **Ablage:** produktive Sätze im Repo unter `data/quant/` (Versionierung,
   Manifest zeigt Pfad + Samplezahl), pro Zielmodell ein Satz
   (`data_quant_qwen25_<size>.json`, …).
4. **Annahmekriterien:** (a) Beispiele reviewt (nicht generisch), (b)
   `rkllm_convert.py --dry-run` Exit 0 gegen Zielmodell, (c) nach
   Datensatz-Erweiterung **Re-Quantisierung** der Produktionsmodelle,
   (d) Qualität selbst ist erst auf dem Gerät messbar → HER-4-Benchmark
   mit denselben Prompts (Benchmark-Matrix).

## Produktionsdatensatz Qwen2.5-1,5B (2026-12-21)

`data/quant/data_quant_qwen25_1.5b.json` — 12 Samples, Qwen-ChatML-System-
Prompt (Qwens Standard), deutsch. Abdeckung nach den dokumentierten Klassen:
4 Triage (2× LOKAL/2× CLOUD, gleiche Frageformate wie vorher), 2 Fakten/
Technik (W8A8, RAM), 2 Datenschutz/Grenze (Datenverhalten, 0,5B-Grenze),
1 Formatfrage (3 Bulletpoints), 1 Fehler/Guardrail (nicht unterstütztes
Modell), 1 Quant-Vergleich (W4A16 vs. W8A8). Targets sind plausibel
kurze Antworten; die Triage-Samples bleiben Ein-Token-Antworten.

Der Datensatz ist die Grundlage für die Re-Quantisierung der 1,5B über den
Build-Host-Workflow (Dataset-Input `data/quant/data_quant_qwen25_1.5b.json`):

**Re-Quantisierung durchgeführt (2026-12-21)** — Run 50717208188 (success),
Konvertierung ~4,5 min (02:54:13 → 02:58:40). Artefakt
`Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm`, 2.051.409.748 Bytes,
SHA-256 `683cc3006158e3d6a6a9e325f696dc99dd2e8d0c34c87cdfec946abfe4f719d2`
(manifest-verifiziert; gleiche Größe wie der Vorlauf — gleiches
Quantisierungsschema, andere Kalibrierskalen). Sie ersetzt in
`idun-one-l1/out/` das Artefakt von Run 50714977962 (`b2f7ab82…`) für
Produktionszwecke. Die Pipeline-Beispiel-Ausfuhrung bleibt als Größen-/Toolchain-Beweis dokumentiert.

## Finale Re-Quantisierung mit 20 Samples (2026-12-21)

Run 50721019180 (success) mit dem vollstaendigen Datensatz (20 Samples),
sonst wie der 12-Sample-Lauf: W8A8/normal, RK3576, 2 Kerne, optimization_level 0,
max_context 2048, load float32.

| Feld | Wert |
|---|---|
| Ausgabe | `Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm`, 2.051.409.748 Bytes |
| SHA-256 | `0e35434393222e6608b7adbfbd04f1caad49930188f630c88c5bf0a7a59a5a5c` (manifest-verifiziert) |
| Veroeffentlicht | `Qapdex/idun-one-rkllm-models` (HF), LFS-OID == SHA-256 geprueft, README englisch mit YAML-Tags |

Dieses Artefakt ist der finale Produktionsstand (ersetzt die 12-Sample-Version
aus dem Abschnitt oben). Die Qualitaet ist weiterhin nicht auf dem Gerat
gemessen (HER-4).

**Grenzen:** Die Samples sind handgestrichen, nicht maschinell generiert —
Fehlklassifikationen (z. B. CLOUD/LOKAL) waren beim Review nicht beabsichtigt
und sollten gegen die echte Produktions-Verteilung geprüft werden, bevor
der Datensatz als verbindlich gilt. Umfang 12 ist der untere Rand der
10–20-Anforderung; für finale Re-Quantisierung 15–20 empfohlen.

## B) Automatische Drafts: Generierungs-Workflow (Skript)

`scripts/generate_calibration_drafts.py` (idun-sdk): generiert Drafts über die
HF Inference Providers (`router.huggingface.co/v1`) mit einem starken
Draft-Modell, rendert die Prompts mit dem Chat-Template des Zielmodells
(verifiziert: Rendering für Qwen2.5-1.5B ist byte-identisch mit dem
bestehenden Dataset) und schreibt Drafts bzw. merged mit `--merge`.

Manuell (ohne Credits): `scripts/import_calibration_drafts.py` nimmt rohe
`user`/`target`-Paare, rendert sie mit dem Chat-Template und validiert
(Format/Länge/Duplikate; Parity-Test gegen das bestehende Dataset bestanden).

Ablauf: Drafts generieren -> Review (Summary/JSON) -> Merge ->
Commit/Push -> Re-Quant-Lauf (Workflow). Das Skript committet und pusht
nicht selbst.

Aufruf:
```
python scripts/generate_calibration_drafts.py \
  --model Qwen/Qwen2.5-1.5B-Instruct \
  --draft-model Qwen/Qwen2.5-72B-Instruct \
  --count 8 --output /tmp/drafts.json
# Review, dann mergen:
python scripts/generate_calibration_drafts.py ... --merge \
  data/quant/data_quant_qwen25_1.5b.json
```

**Status 2026-12-21:** Template-Rendering verifiziert (byte-identisch).
Der API-Aufruf ist derzeit blockiert: `403 Insufficient permissions to call
Inference Providers on behalf of user Qapdex` (Free-Tier ohne
Inference-Credits/Berechtigung). Nach Berechtigung/Credits (oder passendem
Token) funktionsfähig; dann Drafts generieren, reviewen, mergen, Re-Quant
triggern.

Caveats: `--system` muss zum Produktionsbetrieb passen; Drafts brauchen
Review; Sprache/Domäne per `--lang`/`--domain`; Klassen über `--classes`.

## LFM2.5-350M (Zweitmodell) — Datensatz + CI-Re-Quant

Datensatz `data/quant/data_quant_lfm25.json`: 12 Samples (4 bestehend +
8 neu), LFM-Chat-Format
`<|startoftext|><|im_start|>user\n…<|im_end|>\n<|im_start|>assistant\n`.
Hinweis: LFM2.5-350M nutzt das Jinja-Tag `{% generation %}` (nicht im
stdlib-Jinja2 verfügbar) — daher das bewährte Format der vorhandenen
Samples statt Template-Rendering.

Aktueller Build: Run 51494130576 (W8A8/normal, RK3576, 350M, Kontext
2048, Dataset 12 Samples), 508.278.644 B, SHA
`3178b992b495f1217b4e26512689279a9cfae251bcda88f43bd81c077d2f7eb3`,
manifest-verifiziert (Manifest im Artifact). Vorheriger Build: Run
50714215116 (4 Samples), SHA `2ef3cd82…db21287cc67`.

CI-Fix: Der Workflow installierte rkllm-toolkit 1.3.1 von `main`, wo der
Wheel verschoben ist (404) → Pin auf `release-v1.3.1` (Commit c0fd493).
Der fehlgeschlagene Run 51493652780 endete bei der Installation, nicht
bei der Konvertierung.

## Einordnung / Grenzen

- Kalibrierdaten ändern **nicht** die Toolchain-Aussagen (Architektur-
  Unterstützung, RAM-Bedarf, grq/CUDA) — diese bleiben gültig.
- Eine Differenzmessung W4A16 vs. W8A8 mit dem Produktionsdatensatz ist
  Teil des HER-4-/Benchmark-Plans; bis dahin gilt: Qualitätsdifferenz ist
  **nicht gemessen** und darf nicht vernachlässigt werden.

**Referenz:** airockchip `rknn-llm` `generate_data_quant.py` (Kalibrierdaten-
Erzeugung), `docs/idun-one/L1_RKLLM_PREPARATION.md` §5.2 (Benchmark-Plan),
§7.3 (Risiko Quantisierungsqualität), `bench/rkllm_conversion_2026-12-20.md`
(Offen-Liste).
