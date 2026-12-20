# GitHub-Bedienung (idun-sdk)

Stand: 2026-12-19. Diese Seite beschreibt den Betrieb von `idun-sdk` auf GitHub:
Releases, PyPI-Veröffentlichung, Workflow und lokale Prüfung. Die Konvention ist
GitHub als Wahrheit: erst GitHub-Tag/-Release, dann (auf Bescheid) PyPI.

## 1. Aktueller Status

- Git-Tag **`v1.0.35`** und GitHub-Release `v1.0.35` existieren; auch
  `v1.0.34` ist veröffentlicht.
- PyPI: **1.0.34** ist veröffentlicht. **1.0.35** steht noch aus.
- `ruff 0.17.8`: Branch `chore/ruff-0.17.8`, Commit `817c56c`, **0 Befunde**.
  `ruff 0.15.10` (CI-Pin) ist ebenfalls 0.
- Offline-Testsuite: **387 Tests** grün.
- `.github/workflows/publish.yml` ist lokal committet: manueller
  `workflow_dispatch`, Environment `pypi`, `pypa/gh-action-pypi-publish`.
  Der GitHub-Actions-Lauf ist noch nicht ausgelöst; PyPI ist nicht
  veröffentlicht.
- Push nach GitHub und PyPI erfolgt nur auf ausdrücklichen Bescheid.
- **Stand 19.12.2026:** Push-Versuche für `idun-sdk main`, `chore/ruff-0.17.8`
  und Site-`main` scheiterten mit **401 „Invalid username or token“**; nichts
  ist gepusht. Der `GITHUB_MCP_TOKEN` in `/opt/data/.env` ist nicht Git-fähig/
  ungültig. Ein neuer Git-fähiger PAT ist nötig. Lokal liegen die Commits
  `5e9abe4`, `817c56c`, `75f5392`, `990f2d0`, `4e352c4` (idun-sdk) und
  `c1f43a1` (Site). PyPI 1.0.35 ist weiterhin pending; der neue Token wird
  erst nach erfolgreichem GitHub-Push und Bescheid verwendet.

## 2. Lokal prüfen

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e . pytest
pytest                                   # offline, 387 Tests
ruff check idun/ idun_cli.py idun_mcp.py idun_multi.py tests/
```

Der CI-Pin ist `ruff 0.15.10`. Die 0.17.8-Arbeit liegt auf dem Branch; dort ist
auch `ruff==0.17.8` grün. Der Pin/CI wird erst nach Review/QA auf 0.17.8
geändert, nicht blind.

Optional PDF-Ingest: `pip install -e ".[pdf]"`. Der Lauf braucht keine API-Keys
und keinen Internetzugriff.

## 3. Release und PyPI

Reihenfolge ist fix:

1. **GitHub**: Tag setzen und Release erstellen. Beispiel:
   ```bash
   git tag -a v1.0.36 -m "idun-sdk 1.0.36"
   git push origin v1.0.36
   ```
   Danach das Release auf GitHub mit den Notes aus `CHANGELOG.md` anlegen.
2. **PyPI**: nur nach dem GitHub-Release und nur nach Bescheid. Der Workflow
   ist manuell (`workflow_dispatch`), nutzt Environment `pypi` und Trusted
   Publishing. Voraussetzung ist die Trusted-Publisher-Konfiguration auf PyPI;
   die ist noch offen.
3. PyPI **nie** ohne zuvor gepushten GitHub-Tag/-Release.

Die `publish.yml` ist lokal committet (`990f2d0`) und auf `main`; der Branch
`chore/ruff-0.17.8` enthält zusätzlich die 0.17.8-Arbeit. Ein PyPI-Lauf erzeugt
kein GitHub-Release und ersetzt keinen Tag.

## 4. GitHub-Workflow und Logs

- `.github/workflows/publish.yml`: manueller Dispatch, Environment `pypi`,
  `pypa/gh-action-pypi-publish`. Der Start erzeugt eine GitHub-Actions-Run;
  Logs stehen unter Actions des Repos. Ohne GitHub-Login sind die Logs nicht
  direkt lesbar; für den Betrieb auf dem lokalen Terminal/der Desktop-App
  anmelden.
- Der CI (`ci.yml`) läuft offline; er prüft Tests und `ruff 0.15.10`.
- GitHub-Logs sind keine Secrets: kein Token, kein API-Key in Commits, Logs oder
  diesem Repo. GitHub-Tokens laufen über einen Credential-Helper bzw. die
  eingebundene GitHub-Anbindung, nicht in Dateien.

## 5. CLI und Verwendung

Nach Installation:

```bash
idun --help
idun-mcp          # MCP-Server, stdio/JSON-RPC
idun-multi        # Race/Cost/Schema/Ask über die 17 Provider
```

Der SDK-Code ist stdlib-only (Python ≥ 3.9), außer optionalen Extras wie PDF.
Die Suite läuft offline; Provider-Keys werden nur für echte Calls benötigt.
`idun-multi` und `idun-mcp` sind als Konsolen-Scripte verpackt; die Installer-
Wrapper müssen auf `PATH` liegen (das ist der Test `test_console_script_wrapper_*`).

## 6. Konventionen und offene Punkte

- Branches: Feature/Chore auf eigenem Branch (`chore/ruff-0.17.8`), `main` nur
  nach Review/QA. Commits auf Englisch, Doku auf Deutsch, `CHANGELOG.md` auf
  Englisch.
- Linear: HER-11 (Releases/PyPI) und HER-12 (README-Testzahl) sind lokal auf
  In Progress, weil Push/PyPI noch auf Bescheid wartet; HER-13 (ruff 0.17.8)
  ist nach `817c56c` erledigt; HER-15 (Website/EXPO) ist lokal committet.
- Offen: neuer **Git-fähiger GitHub-Token** (der aktuelle `GITHUB_MCP_TOKEN`
  ist 401/ungültig), Push der lokalen Commits, PyPI 1.0.35,
  Trusted-Publisher-Konfiguration, Merge des 0.17.8-Branches in `main`/CI-Pin
  und PyPI nur nach Bescheid. Der `check-docs.sh` im Site-Repo hat einen
  unabhängigen macrohard-Testzahl-Fehler (Doku 347 vs. real 46/44307), der nicht
  durch diese Änderungen entstanden ist.