# EXPO 2027 — idun-sdk + Website: Konzept & Fahrplan „Zukunft"

Status: RELEASE v1.0.35 (Tag v1.0.35).
Datum: 2026-12-19. Basis: 1.0.35 (Tag v1.0.35), Suite grün
(387 gesammelt, keine Fails), CI grün, PyPI 1.0.34 bis Publish.
Lokaler Stand 19.12.: `ruff 0.17.8` auf `chore/ruff-0.17.8` **0 Befunde**;
GitHub-Push-Versuche mit 401 abgelehnt, nichts gepusht. Der neue PyPI-Token
ist noch nicht im Einsatz.

---

## 1. Positionierung (der eine Satz)

> **idun-sdk**: der dünne, abhängigkeitsfreie Python-Client + CLI, der Azure-AI-Foundry-Agenten
> und 17 LLM-Provider auf jedes Gerät bringt — vom Android-Handy (Termux) bis zum
> Notebooks-Cluster — mit einer ehrlichen Support-Matrix, die nur verspricht, was live bewiesen ist.

Eckpfeiler (alle heute schon echt):
- Stdlib-only → läuft überall, auch auf Android/Termux (primäres Deploy-Ziel).
- Zwei getrennte CLIs: `idun` (Foundry-Client) / `idun-multi` (Multi-Provider-Konsole).
- Ehrlichkeit als Feature: `Declared` vs `Live` in SUPPORT_MATRIX.md; `verify` macht echte Calls.
- Self-built PR-Reviewer (`idun-multi review`) statt SaaS-Abhängigkeit.

## 2. Expo-Auftritt: Demo-Stationen (4 Szenen, alles offline-fähig)

| Station | Was live passiert | Fallback ohne Netz |
|---|---|---|
| A: „Agent in der Tasche" | `idun chat/trace/export` live auf Android/Termux-Gerät; Trajectory-Export als Markdown | aufgezeichnete Trajectories aus idun-playground |

Stretch-Option Station A (2027, nur wenn Liefertermin hält): **Flipper One**
(RK3576 + 6-TOPS-NPU, Debian/ARM64 — idun-sdk läuft dort nativ, Kickstarter-
Liefer Juli 2027). Nicht als Plan-B bewertet, sondern als Bonus-Exponat, falls
das Gerät bis zur Expo da ist.
| B: „17 Provider, eine Konsole" | `idun-multi race` + `verify` live; Support-Matrix projiziert | SUPPORT_MATRIX.md als Standbild |
| C: „Docs × Questions" | `idun matrix` über Besucherfragen zu mitgebrachten Dokumenten | Demo-Pivot aus idun-playground (recorded) |
| D: „KI reviewed deinen PR" | `idun-multi review` gegen ein echtes Beispiel-PR | gecachte Findings |

Booth-Regeln: (1) nie eine Live-Zusage ohne echten Call — die Matrix-Philosophie ist
selbst das Produktargument. (2) Ein QR-Code pro Station auf die jeweilige
Playground-Seite (läuft ohne Account/TOKEN).

## 3. Website-Fahrplan (qapdex-maker.github.io + idun-playground)

Heute: v1 Root-Portal + /v2/ Preview (beide 200 OK), `idun/`-Console-Seite,
idun-playground mit Demo-Modus, deploy-hygiene-Gate in CI (`deploy-hygiene.js`
+ node --test). Das ist das Fundament — Expo 2027 braucht darauf:

1. **`/idun/` zur echten Landing-Page ausbauen**: Hero mit dem Positionierungs-Satz,
   Install-Snippet (`pip install idun-sdk`), Live-Badges (Tests/Provider/CI) —
   die Zahlen aus README.md sind bereits maschinell prüfbar (check-docs-Prinzip
   der Hauptseite übertragen).
2. **Demo-Deep-Links**: /idun/ verlinkt direkt auf die 4 Booth-Stationen als
   Playground-Ansichten (matrix_app.html, Trajectory-Viewer, race-Panel).
3. **`llms.txt` + GitMCP** prominent: Agent-freundliche Doku ist ein
   Alleinstellungsmerkmal — „die Doku, die dein Agent lesen kann".
4. **SSE-Streaming im Playground** statt Poll (ROADMAP Mid-term, überfällig).
5. **v2 des Portals**: nach Expo decide — v1 bleibt stabil, v2 wird zur
   Showcase-Roadmap (dort stehen die Expo-Stationen drin).

## 4. Fahrplan „Zukunft" 2027 (Quartalsplan)

### Q1 2027 — Hygiene & Fundament (teils mit Deadline!)
- [x] setuptools-Deprecation fix: `license = {text="MIT"}` → SPDX-String
      `license = "MIT"` (**Frist 2027-02-18**, sonst brechen die Builds).
- [x] `setup.py` extras-Doppeldeklaration auflösen (nur noch pyproject).
- [x] Bugfix: `idun_multi.py:1103` — Footer sagt „vision: not wired … for any
      provider yet“, Code verdrahtet Vision aber für openai+anthropic
      (`_SUPPORT_VISION` + multimodale content blocks). Footer dynamisch aus
      `_SUPPORT_*` generieren, nie wieder hardcoded.
- [x] `idun --version` ergänzen (idun-multi hat es, idun nicht).
- [x] Statischen Kommentar „12 providers“ (providers.py:158) auf 17 korrigieren
      oder ganz streichen (Registry ist die Wahrheit).
- [x] Git-Tags + GitHub-Releases einführen (v1.0.34/v1.0.35; GitHub Releases);
      Trusted-Publishing-Workflow lokal; PyPI-Publikation pending. Push der
      lokalen Commits am 19.12. mit 401 abgelehnt; nichts gepusht.
- [ ] ruff-Pin 0.15.10 planbar anheben: auf `chore/ruff-0.17.8` sind
      **0 Befunde**; Pin/CI/Merge offen.

### Q2 2027 — Provider-Aktualität („alle APIs aktuell gebaut und bewiesen")
- [ ] Live-Betrieb wiederherstellen: HF-Token erneuern (401 seit 08.12.),
      OpenAI-Guthaben, `idun-multi login --provider gemini`.
- [ ] Ziel: 17/17 mit mind. einem echten Live-Call (`verify`), SUPPORT_MATRIX
      neu rendern — das ist das Expo-Exponat A.
- [ ] Model-Slugs-Audit: Default-Modelle der Registry gegen `idun-multi models
      --discover` prüfen (gpt-4o-mini, claude-sonnet-4, grok-3 … rotieren).
- [ ] `race`-Live-Harness als Cron (wöchentlich) mit Alarm bei Statuswechsel.

### Q3 2027 — Plattform
- [ ] Playground: SSE-Streaming, Trace-Diff-UI (side-by-side).
- [ ] SDK-Browser für OS-Komponenten (VISION.md D5) — erste Version.
- [ ] Mobile: PocketPal-Hybrid auf IDEA α+β aufbauen (ROADMAP Vision-Item).

### Q4 2027 — Expo
- [ ] Booth-Kit: 2 Termux-Geräte, 1 Notebook, Offline-Demos geprobt.
- [ ] Flyer/QR, 4 Stations-Seiten live, recorded-Fallbacks getestet.
- [ ] Gesprochenes Narrativ (5 Min) trainieren; Matrix-Honesty als Story.

## 5. KPIs 2027

| KPI | Heute | Ziel Q4/2027 |
|---|---|---|
| Tests | Suite grün (387 gesammelt, keine Fails) | ≥ 400 grün |
| Provider live bewiesen | 1 ok / 3 fail / 12 skip (lokal 08.12.) | 17/17 ok |
| Releases | v1.0.34 + v1.0.35 | pro Feature-Release 1 Tag |
| PyPI | 1.0.34 published; Git v1.0.35 | Trusted Publishing, <24h Drift |
| Support-Matrix-Fehler | 0 (Footer dynamisch, Regressionstest) | 0, mit Regressionstest |

## 6. Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Provider-Modelle roten vor der Expo | wöchentlicher `--discover`-Check (Q2) |
| Generic Script-Name `idun` wird gekapert | `doctor` + test.sh (bestehen, unverändert) |
| Netz am Booth unbenutzbar | Offline-Fallbacks je Station (Pflicht) |
| setuptools-Frist Feb 2027 | erledigt (SPDX-Lizenz, Build grün); bei Dependency-Updates weiter prüfen |
| Live-Token-Verfall | verify-Cron mit Alarm statt Selbstauskunft |
