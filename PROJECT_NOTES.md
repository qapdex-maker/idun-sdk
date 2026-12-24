# PROJECT_NOTES — idun-sdk (qapdex-maker/idun-sdk)

Geklont: 2026-08-27, aktualisiert bis 2026-12-21. Quelle der Wahrheit = GitHub, nicht PyPI. Lokaler Klon = Remote (0 ahead, 0 behind); Push ist fertig (`7c1d388`, `37e89c7`).

## Session 2026-12-21 (aktueller Stand; 20.12. ist Historie)

- **idun-sdk**: `main` = `37e89c7` gepusht (Doku 350M-Lauf), origin/main
  synchron. Lokaler Klon = Remote.
- **L1/RKLLM**: LFM2.5-350M W8A8/normal über den GitHub-Actions-Build-Host
  konvertiert — Run 50714215116 success, 508.278.644 Bytes, SHA-256
  `2ef3cd82…db21287cc67` manifest-verifiziert; Artefakt + Manifest +
  Log in `idun-one-l1/out/` (nicht im Repo).
- **Build-Host**: `.github/workflows/rkllm-convert.yml` (ubuntu-latest,
  16 GB RAM/x86_64). Erster Lauf 50713689955 scheiterte an vorinstalliertem
  `kernels` (transformers-5.8.0-Import-Crash); Fix `pip uninstall -y kernels`
  (Commit `a076718`), zweiter Lauf grün.
- **1,5B-Lauf 50714977962**: `Qwen/Qwen2.5-1.5B-Instruct`, W8A8/normal,
  Kontext 2048, Konvertierung ~6 min (02:34:40 → 02:38:21), Gesamtlauf
  ~10 min, success. Artefakt `Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm`,
  2.051.409.748 Bytes, SHA-256 `b2f7ab82…f56e9686` manifest-verifiziert
  (nach Paarung aller vier Artefakte geprüft — der ursprüngliche „MISMATCH"
  war ein Skriptfehler bei der Dateiauswahl, kein Konvertierungsfehler).
  Qualitätseinstufung bleibt offen (Pipeline-Beispiel-Kalibrierdaten;
  Re-Quantisierung nach Produktionsdatensatz = nächster Schritt).
- **Re-Quantisierung 1,5B mit Produktionsdatensatz**: Run 50717208188
  (success), Konvertierung ~4,5 min. Artefakt überschreibt das aus
  50714977962 in `idun-one-l1/out/`: SHA-256 `683cc300…f719d2`,
  2.051.409.748 Bytes, manifest-verifiziert. Produktionsstand; Qualitäts-
  evaluation weiter offen (Gerät/HER-4).
- **Finale Re-Quantisierung mit 20 Samples**: Run 50721019180 (success),
  Artefakt SHA-256 `0e354343…a5a5c`, 2.051.409.748 Bytes, manifest-verifiziert;
  auf `Qapdex/idun-one-rkllm-models` (HF) veroeffentlicht (LFS-OID == SHA,
  README englisch/YAML). ersetzt die 12-Sample-Version online.
- **B) Generierungs-Workflow** (`scripts/generate_calibration_drafts.py`):
  Drafts via HF Inference Providers, Template-Rendering verifiziert
  (byte-identisch). API-Aufruf derzeit 403 (keine Inference-Berechtigung/
  Credits für Qapdex) — nach Berechtigung/Credits nutzbar.
- **Eval-Plan + Harness** (`docs/idun-one/EVAL_PLAN.md`,
  `scripts/idun_eval_harness.py`): Testfälle/Metriken/Verfahren für
  Sige5-NPU vs CPU; Harness gegen OpenAI-kompatiblen Server
  (Trefferquote, Latenz, tokens/s, JSON/MD; Mock-Test 3/3).
  **Manueller Import** (`scripts/import_calibration_drafts.py`): rohe
  Paare → Chat-Template-Rendering + Validierung, Parity bestanden.
- **Eval-Set** (`docs/idun-one/bench/eval_set.json`): 32 Fälle (23 Triage,
  5 Format, 4 Edge/Review), gehalten und duplikatfrei gegen den
  Kalibrierdatensatz geprüft; Harness-Scoring exact/contains/regex/manual
  (manual → Review, nicht in der Quote).
- **LFM2.5-350M** (`data/quant/data_quant_lfm25.json`): 12 Samples (4 + 8
  neu), LFM-Format (Template mit `{% generation %}` nicht stdlib-Jinja2-
  fähig → bewährtes Format). CI-Re-Quant gestartet (Run 51494130576,
  Erfolg): Artefakt 508.278.644 B, SHA
  `3178b992b495f1217b4e26512689279a9cfae251bcda88f43bd81c077d2f7eb3`.
  Workflow-Pin auf release-v1.3.1 (main 404te).
- **Fresh-Holdout** (`bench/eval_holdout_fresh.json`, 10 Fälle): Baseline
  7/10, v2-Prompt 10/10 (CPU/Q4-KBaseline).
- **HF-Upload** (21.12.): `Qapdex/idun-one-rkllm-models` (public) —
  `.rkllm` (2.051.409.748 B), Manifest, README (Lizenzen, „kein HF-modell
  ladebar"). Verifiziert: LFS-OID == SHA-256, Größe identisch (Tree-API).
  Token-Hinweis: /opt/data/.env enthaelt mehrere aktive HF_TOKEN-Zeilen;
  das Skript nimmt den letzten (gueltig, Qapdex); ein weiterer ist ungueltig
  (401). Der 403 bei `create_repo` kam vom Hub-Client (falscher Body/
  Param), nicht vom Token — Repo existiert.
- **Kalibrierdatensatz**: Anforderungen/Stand dokumentiert in
  `docs/idun-one/CALIBRATION_DATASET.md`; ROADMAP Item 5 + L1-Checkliste
  ergänzt. Die 4 Repo-Beispiele (`data/quant/data_quant_lfm25.json`) sind
  Pipeline-Beispiele, keine Produktionskalibrierung. Produktive Version
  (10–20 domänenspezifische Prompts, Zielmodell-Chat-Template) offen.
- **Nächste Schritte**: 1,5B-Artefakt verifizieren; Kalibrierdatensatz
  generieren (pro Modell, eigener Satz) → Re-Quantisierung der Produktions-
  modelle; Sige5/Hardware (HER-4).

- **idun-sdk**: `main` = `7c1d388` gepusht (vier Docs-Commits `baa11e1`–`7c1d388`);
  GitHub CI für `7c1d388` grün (Run 50678866703). Lokaler Klon = Remote
  (0 ahead/0 behind).
  `pytest` 387/387 Exit 0; `ruff 0.17.8` 0 (nach allen Änderungen geprüft).
- **Releases/PyPI**: 1.0.35 live (Upload 18:29 UTC, Wheel+Sdist, `pip download`
  verifiziert); Tags/Releases v1.0.34/v1.0.35 vorhanden. HER-11/12/13 **Done**.
- **L1/RKLLM**: SmolLM2-135M → W4A16/grq E2E (160.544.852 B, SHA
  `c1974d0f…33418ad8`, ~6 min) und LFM2.5-230M → W8A8/normal E2E
  (380.250.652 B, SHA `bb227709…5a103fd0c`, ~34 s) mit Toolkit 1.3.1.
  LFM2.5-350M grq: Exit 137/OOM im zweiten Optimierungs-Pass; LFM2.5-350M
  W8A8/normal: Build/Optimizer ok (~17 s), Export Exit 137 (0 Byte) —
  RAM-Limit des 3,8-GB-Containers. LFM2.5-230M grq: zweiter Pass
  ~17 min/Iteration (5/14 nach 1:28, dann kein Fortschritt) → grq auf CPU
  nicht praktikabel; W8A8/normal ist die CPU-Variante. Details
  `docs/idun-one/bench/rkllm_conversion_2026-12-20.md`.
- **Docs sync**: `docs/idun-one/README.md`, `L1_RKLLM_PREPARATION.md`
  (3.5/Checkliste), `L0_L1_CHECKLISTE.md`, Bench-Report um LFM2.5 erweitert;
  gepusht (`7c1d388`), CI grün (Run 50678866703). Linear HER-7: zwei Kommentare
  mit LFM2.5-/grq-/350M-Befund; Status bleibt **In Progress** (Sige5/1,5B offen).
- **Nächste Schritte**: Sige5/BPI-M5 Pro beschaften (HER-4); 1,5B/1,8B
  W4A16/grq auf CUDA-/größeren Host; optional weitere Architekturtests mit
  W8A8/normal. Linear HER-7: Status bleibt In Progress.

## Session 2026-12-19 (Historie)

- **idun-sdk**: `main` enthält `990f2d0` (Publish-Workflow) und `4e352c4` (README 387); `chore/ruff-0.17.8` enthält zusätzlich `75f5392` (safe fixes), `817c56c` (0.17.8, 0 Befunde) und `5e9abe4` (Doku). Tag/Release `v1.0.34`/`v1.0.35` existieren.
- **Tests/Lint**: `pytest` **387/387**, Exit 0; `ruff 0.17.8` **0**; `ruff 0.15.10` **0**.
- **GitHub-Push**: am 19.12. erneut versucht (`idun-sdk main`, `chore/ruff-0.17.8`, Site-`main`) — alle mit **401 „Invalid username or token“** abgelehnt. Es wurde **nichts gepusht**; die lokalen Commits bleiben intakt. Der in `/opt/data/.env` liegende `GITHUB_MCP_TOKEN` ist nicht Git-fähig/ungültig; ein neuer Git-fähiger PAT (classic/fine-grained, repo/Contents-Write) ist nötig.
- **PyPI**: **1.0.34** published, **1.0.35** pending. Der neue PyPI-Token wird noch nicht verwendet; ein Upload erfolgt nur nach erfolgreichem GitHub-Push und nach Bescheid. Sicher setzen ohne `echo`/History: `read -rsp "PyPI API-Token: " PYPI_TOKEN; echo`, dann `TWINE_USERNAME=__token__` / `TWINE_PASSWORD`.
- **Site**: `c1f43a1` (`/idun/` Landing, 4 Booth-Deep-Links, `llms.txt`, EXPO-Doc) lokal; nicht gepusht. `deploy-hygiene` grün, `node --test` 6/6; `check-docs.sh` hat einen unabhängigen macrohard-Testzahl-Fehler (Doku 347 vs. real 46/44307).
- **Linear**: HER-13 Description/Kommentar auf den aktuellen Stand aktualisiert; Status **In Progress** (Merge/CI-Pin/Push offen). HER-11/12/15 **In Progress** (Push/PyPI offen).
- **Nächste Schritte**: Git-fähigen GitHub-Token hinterlegen, `main` + `chore/ruff-0.17.8` + Site `main` pushen; dann PyPI 1.0.35 (Token sicher hinterlegen) und 0.17.8 in `main`/CI-Pin mergen.

## Architektur (zwei Tools, BEWUSST getrennt)
- `idun` = Azure AI Foundry Client (Agent, Trajectory, Doc-Matrix, Packs, HF-Hub).
- `idun-multi` = Multi-Provider-LLM-Console (17 Provider, race, cost, models, doctor).
- Setup-Wizard GETRENNT: `idun wizard` (Azure) / `idun-multi wizard` (LLM-Provider).
  KEIN einheitlicher `idun-wizard` (war früher ein Missverständnis + kaputt).
- `idun race` bleibt im Code.

## Tests (echter Run 2026-08-27)
- `python -m pytest -q` → EXIT 0, keine Failures. 13 skipped (bewusst, live-Endpoint-
  abhängige Tests). Suite grün. ~20 Testdateien in tests/.
- HARTE REGEL (User): Push zu GitHub UND PyPI-Upload NUR auf Auftrag. PyPI NIEMALS
  allein ohne gleichzeitigen idun-sdk GitHub-Push.

## Offene Punkte (aus ROADMAP.md, "Open items") — VORBEREITET + GEPUSHT 2026-08-27
1. HF token live confirmation — ERLEDIGT (Live-Call 2026-08-27: whoami "Qapdex" + chat
   "bereit" via router.huggingface.co/v1). `_LIVE_TESTED['hf']=True`. GEPUSHT.
2. Provider matrix honesty — ERLEDIGT: `support_matrix()` + SUPPORT_MATRIX.md
   um "Live-tested" erweitert (3/17 ✓: azure/openai/anthropic, 14 untested). Nebenbefund:
   alte Matrix sagte `hf=hf transport` — im Code ist hf.transport='openai' (korrigiert).
   GEPUSHT (2d3dce5).
3. `idun race` test harness — ERLEDIGT: `scripts/race_smoke.py`, echter Run
   CRASHES: 0 über 17 Provider (graceful ohne Keys). GEPUSHT.
4. CodeRabbit-Alternative — ENTSCHEIDUNG: self-built. `idun-multi review <pr>` MVP
   gebaut (cmd_review). Trockenlauf gegen dotnet/skills#1036 bewiesen (hf "KEINE
   FUNDE", openai 429 graceful). GEPUSHT. Solide-Stufe offen (labels/inline/cache).
Detail: ~/github/repo/idun-sdk/FAHRPLAN_OFFENE_ITEMS.md

## Bekannte behobene Bugs (aus CHANGELOG/PR-Reviews, nicht neu jagen)
- B1 Console-Scripts fehlten (PEP 621) | B2 save_credential O_EXCL-Crash (atomar) |
- B3 github->openai Alias (PAT-Leak) entfernt | B4 install.sh Fake-Success -> hard fail |
- B5 hf toter Host -> router.huggingface.co/v1 | B6 Version 0.2.6 -> dynamic |
- B7 idun hf toter Host + Token-Quelle vereinheitlicht.

## Bug-Hunting-Status (2026-08-27)
- Tests grün (exit 0). Keine Regression lokal sichtbar.
- Gezielte offene Stellen für künftiges Hunting: Punkt 1 (HF live), Punkt 2 (Matrix
  honesty — welche 11 Provider untested?), Punkt 3 (race harness).
- idun-playground: reines Demo/Docs-Repo (HTML + router.py + demo_traces.py), KEINE
  pytest-Tests. Bug-Hunting dort = HTML/JS-Review, nicht Unit-Tests.
- FAHRPLAN für die 4 offenen Items (Vorbereitung bis IGNITE November):
  ~/github/repo/idun-sdk/FAHRPLAN_OFFENE_ITEMS.md

## Deploy-Regel (HART)
- Push/PyPI NUR auf "Bescheid". Lokal bauen+testen OK.
- GitHub = Wahrheit, nicht aus PyPI-Index installieren.

## dotnet/skills PR #1036 — Stand 2026-09-28 (Ignite-November-Vorbereitung)

**Wichtig, weil es die Erwartung kippt:** hier wartete niemand auf den
Maintainer. AbhitejJohn hat am 2026-08-25 `changes requested` gesetzt, zwei
konkrete Punkte: Evals pflichtig, und Doku gehört ins README/Contributing
statt in eine eigene root-Datei. Der PR ist offen, MERGEABLE, head fff9944.

Beide Punkte waren inhaltlich schon beantwortet (eval.yaml, 13 Stimuli,
`check_eval_quality.py` exit 0 "No errors"). Was fehlte, war das Ausräumen der
beiden Einwände.

**Der stärkste Hebel war nicht der Code, sondern die Verifikation.** Der Skill
behauptete "Verified on .NET 10" mit dem Zusatz, die APIs seien unverändert.
Das ist die Zeile, bei der ein Microsoft-Reviewer nachhakt. Neu gebaut und
gelaufen gegen die gepinnte Preview-SDK `11.0.100-preview.3.26207.106` auf
`net11.0`: Build succeeded, 0 Warnungen, 0 Fehler, 4 JSON-Zeilen (2 Histogramm
am `step`-Tag, Counter, Observable Gauge). Ausgeführt in einem PRoot-
Ubuntu-24.04-Gast (glibc 2.39), weil die gepinnte SDK ein glibc-Build ist und
unter Termux/Bionic nicht läuft.

**Drei eigene Fehler, alle drei vor der Veröffentlichung gefunden:**
1. "PackageReference für MetricListener fehlt" — falsch. Das Probe-Projekt
   zielte auf net10.0, dort fehlt der Typ; auf net11.0 ist er im Framework.
   Abschnitt eingebaut und wieder entfernt.
2. "Output deterministisch kaputt, 8/8 nur 194 Bytes" — das war der Messweg.
   Unter PRoot bricht stdout ab, wenn es in eine Datei umgeleitet wird. Direkt
   auf stdout: 3x exakt 4 saubere Zeilen. Der Sample war in Ordnung.
3. Der Gast liegt unter `~/ubuntu-termux-test`, nicht `~/ubuntu-termux`, und das
   SDK-Tarball fehlte nach dem Totalverlust (196 MB neu geladen).

**Was der dotnet/skills-Skill über saubere Contributions lehrt:**
- Der Maintainer hatte zweimal dasselbe gesagt und Recht: erst das Repo prüfen
  (`find plugins -type d -name 'sample*'` → leer, kein Skill hat ein sample/),
  dann ändern. Eine Behauptung aus dem Kopf ist hier falsch gewesen.
- Was in root/docs/ liegt, wird als unpassend eingestuft. Was als Skill-Content
  nützlich ist, gehört in die SKILL.md.
- `check_eval_quality.py` ist der Gate, das vor dem Push laufen muss — exit 0,
  "No errors", und die eigene Datei darf nicht in der Beanstandungsliste stehen.

**Anbindung an Item 4 (CodeRabbit-Alternative, self-built):** siehe
FAHRPLAN_OFFENE_ITEMS.md. Kernaussage dort: der beste Fund kam nicht aus dem
`idun-multi review`, sondern aus dem Nachmessen der Repo-Konventionen. Das ist
die Kandidatur für den nächsten Automatismus im Tool.

**Nächster Check:** Cronjob 226b8664c112, täglich 10:17, meldet nur bei
Bewegung. Issue #1226 (Plattform-Constraint als Doku-Beitrag) ist offen, 0
Antworten. Letzter Reviewer-Stand unverändert "changes requested" (2026-08-25).
