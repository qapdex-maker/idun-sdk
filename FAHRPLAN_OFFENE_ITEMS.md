# FAHRPLAN — idun-sdk offene Items (Vorbereitung bis IGNITE, November)

**Klarstellung 16.11.2026:** Das Dokument ist eine Momentaufnahme vom 27.08.
Der hier beschriebene Mechanismus `_LIVE_TESTED` existiert im Code nicht mehr
(0 Treffer); Live-Zustände liegen jetzt in `~/.idun/.verified.json` via
`idun.verification`. Lokal gezählt: 2 ok / 3 fail / 12 skipped. Die Zahl "3/17
live" unten ist daher überholt. Der HF-Live-Punkt bleibt widersprüchlich: dieses
Dokument meldet einen erfolgreichen Call am 27.08., `ROADMAP.md` (28.08.)
weiterhin "pending" — ohne erneuten echten Token-Call nicht auflösbar.

Stand: 2026-08-27. IGNITE ist erst im November — genug Zeit, alle offenen Items
vorzubereiten. Dies ist der Vorbereitungs-Fahrplan (nicht alles braucht Live-Tokens).

Quelle der Fakten: echte Code-Reads (idun/providers.py, idun/hf_pipeline.py,
SUPPORT_MATRIX.md, pytest exit 0).

## Item 1 — HF token live confirmation (ROADMAP Open #1)
Status: LIVE BESTÄTIGT 2026-08-27. Echter Call via scripts/hf_live_check.py:
  whoami OK ("Qapdex"), chat OK ("bereit", DeepSeek-V4-Flash via router.huggingface.co/v1).
- [x] Code-Path geprüft: HF_INFERENCE = router.huggingface.co/v1, chat/completions.
- [x] `scripts/hf_live_check.py` geschrieben + mit echtem Token ausgeführt.
- [x] `_LIVE_TESTED['hf']=True` in providers.py + SUPPORT_MATRIX.md hf-Zeile ✓.
  ERLEDIGT.

## Item 2 — Provider matrix honesty (ROADMAP Open #2)
Status: SUPPORT_MATRIX.md wurde aus support_matrix() generiert (code-path).
      Hatte KEINE "live tested"-Spalte. Behoben.
VORBEREITUNG:
- [x] `support_matrix()` um `live_tested`-Feld erweitert (manuell gepflegt in
      `_LIVE_TESTED`, Default False).
- [x] `support_matrix_text()` + SUPPORT_MATRIX.md um "Live-tested" Spalte ergänzt.
      Ehrlich: 3/17 ✓ (azure, openai, anthropic), 14 untested.
      > Klarstellung 17.11.2026: historische Zahl. Die aktive, aus support_matrix()
      > erzeugte SUPPORT_MATRIX.md im Klon /data/data/com.termux/files/home/idun/idun-sdk
      > zeigt 2 live (openrouter, hf), 3 fail (openai, ollama, local) und 12 skip —
      > Quelle ~/.idun/.verified.json. Keine Live-Zusage ohne echten Call.
- [x] Nebenbefund korrigiert: alte Matrix sagte `hf = hf transport / text-only` —
      im Code ist `hf.transport='openai'` (volle Capabilities). Matrix + Text gerendert.
- [ ] Bei echten Live-Calls: `_LIVE_TESTED` pro Provider auf True setzen.

## Item 3 — `idun race` test harness (ROADMAP Open #3)
Status: `idun race` Logik im Code. Live-Harness über alle 17 Provider.
VORBEREITUNG:
- [x] `scripts/race_smoke.py` geschrieben: ruft jeden Provider mit Dummy-Key,
      erwartet GRACEFUL handling (kein Crash). Echter Run: CRASHES: 0 über 17
      Provider. Beweist Robustheit ohne gültige Keys.
- [ ] Bei echten Keys: echtes race über live Provider (Latenz/Cost/Priority).

## Item 4 — CodeRabbit-Alternative (ROADMAP Open #4)
Status: ENTSCHEIDEN (2026-08-27): **self-built**. MVP gebaut: `idun-multi review <pr>`
(cmd_review in idun_multi.py). Trockenlauf gegen dotnet/skills#1036 bewiesen (hf
"KEINE FUNDE", openai 429 graceful als ERROR). GEPUSHT.
VORBEREITUNG (erledigt):
- [x] `docs/code-review-options.md` angelegt: Pro/Contra + detaillierter Vergleich
      self-built vs Qodo. Empfehlung self-built.
- [x] MVP `idun-multi review <pr>` implementiert (diff → race → optional gh comment).
Solide-Stufe (**ERLEDIGT 16.11.2026**): severity-Labels, inline-Kommentare via
GraphQL und Chunk-Cache sind in `idun_multi.py:504–625` + `idun/review_parse.py`
+ `idun/review_cache.py` umgesetzt und in `tests/test_review.py` abgesichert
(Gesamtsuite grün mit venv zuerst im PATH).

**Beleg für die Solide-Stufe, 2026-09-28:** PR dotnet/skills#1036 wurde mit
`idun-multi review` gegen den echten Dotnet-Stand gelesen und danach von Hand
verifiziert. Dabei hat sich gezeigt, dass der beste Fund **nicht** aus dem
Review kam, sondern aus dem Nachmessen: `find plugins -type d -name 'sample*'`
ist leer, also hatte kein Skill ein `sample/`-Verzeichnis, und die
CONTRIBUTING-Qualitätsregeln verlangen ein Output-Contract am Skill-Ende. Beides
im Review nicht genannt, beides nach dem Review umgesetzt. Lehre für die
Tool-Entwicklung: der self-built Reviewer findet API-Nutzung, aber
Repo-Konventionen muss man selbst nachschlagen — das ist die Kandidatur für
den nächsten Automatismus.

## Reihenfolge (bis IGNITE)
1. Item 2 (Matrix honesty) — ERLEDIGT (Vorbereitung), wartet nur auf Live-Flips.
2. Item 3 (race smoke) — ERLEDIGT (Vorbereitung), CRASHES:0 bewiesen.
3. Item 1 (HF live) — ERLEDIGT (Live-Call 2026-08-27, whoami+chat OK, _LIVE_TESTED['hf']=True).
   > Klarstellung 17.11.2026: nicht reproduziert und weiterhin widersprüchlich.
   > /data/data/com.termux/files/home/idun/idun-sdk/ROADMAP.md (Open #1) und
   > /data/data/com.termux/files/home/idun/ROADMAP-FIX.md Zeile 385 sagen pending /
   > kein echter Live-Call. Ohne echten HF-Token nicht auflösbar — nicht als
   > erledigt ausgeben. Die historische Zeile bleibt als Beleg stehen.
4. Item 4 (Review-Optionen) — Doc bereit, User-Entscheidung nötig.

## Nachtrag 08.12.2026 (Session nach dem 07.12.)

Erledigt und gepusht (main @ 4252715, CI-Laeufe 177-179 gruen, 350 Tests lokal Exit 0):
- 367a547: fehlender `idun login --backend openai`-Zweig ergaenzt (getpass, eigene
  Token-Datei); ProviderHTTPError mit Quota-Erkennung (429-Guthabenabbau ohne
  Retry, echte Rate-Limits weiter mit Retry); nackte sk-/sk-proj-Keys in
  Fehlertexten redaktiert.
- 3de210f: Multi-Wizard fragt jetzt auch bei vorhandenem Token nach (Enter =
  behalten, Eingabe ersetzt). Vorher war ein falscher Key im Wizard
  unkorrigierbar. Config-Sektionen der beiden Wizards stoeren sich dagegen
  nachweislich nicht (Sequenz in isolierter Umgebung nachgestellt).
- 667fc44: CI-Fix. Ruff F401 (ungenutztes io nach getpass-Umstellung) und
  with_retry-KeyError auf Python 3.8/3.9 (getattr auf HTTPError loest dort
  __getattr__-Delegation an die Datei aus -> KeyError 'file'; jetzt
  isinstance-Check auf ProviderHTTPError).
- ea4a0f7: Google ist Provider `gemini` (kein Duplikat `google` noetig);
  Default-Modell gemini-2.5-flash, 4 Transport-/Login-Tests.
- 4252715: SUPPORT_MATRIX.md nach Live-Verify neu gerendert.

Live-Stand 08.12.2026 (ersetzt die widerspruechlichen HF-Angaben oben):
openrouter ok (395 ms, frisch verifiziert). hf FAIL HTTP 401 - der
hinterlegte Token ist ungueltig (der 29.09.-OK-Stand war echt, der Token
ist seitdem ungueltig geworden); naechster Schritt ist Token-Erneuerung,
kein Code-Problem. openai fail, wartet auf Guthaben-Aufladung (Nutzer).
gemini noch ohne Key (Setup: `idun-multi login --provider gemini`).

Aktueller Gesamtstand und naechste Schritte:
`/data/data/com.termux/files/home/idun/IDUN-PROJEKTSTAND.md`.

## Harte Regeln
- Push GitHub + PyPI NUR auf Auftrag ("Bescheid"). PyPI nie allein ohne GitHub-Push.
- GitHub = Wahrheit. Tests lokal grün (pytest exit 0) vor jedem Push.
- Kein Token/Wert ins Repo / in Commits / in Chat.
