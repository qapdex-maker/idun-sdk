# Sige5 / BPI-M5 Pro — Runbook (HER-4)

Zweck: Board in den Akzeptanz- und Messbetrieb nehmen — Reihenfolge,
Prüfungen, Messprotokoll. Für die NPU-Messung mit dem finalen 1,5B-Artefakt
und dem Fresh-Holdout.

> Hinweis: Der genaue Installationsweg für idun-sdk auf Flipper OS ist hier
> bewusst nicht erfunden — vor Schritt 2/3 verifizieren und diese Datei
> anpassen. Alles andere ist aus dem Stand abgeleitet.

## 0. Voraussetzungen / Beschaffung

- SoM Sige5 / Banana Pi BPI-M5 Pro (~164 USD, Recommended Board laut
  docs.flipper.net), Netzstrom, Storage je nach Board, USB/Netzwerk.
- Images über `flipperone-linux-build-scripts` (docs.flipper.net).
- Notiere: Board-Modell, OS/Image-Version, Build-Datum.
- Labor/PC: idun-sdk (Repo), Python-Umgebung; für den Harness
  `llama-server` (generischer Build, `GGML_NATIVE=OFF`) oder die
  NPU-Bridge/Endpoint.

## 1. Booten / Erreichbarkeit (Akzeptanz 1/4)

1. Image flashen/aktivieren, booten.
2. Prüfe: OS startet, Terminal/SSH/USB (je nach Board) erreichbar.
3. Notiere: Board, OS/Image-Version, Build, Uhrzeit, Fehler beim Start.
   **Abnahme:** System erreicht Shell/Terminal ohne Startfehler.

## 2. idun-sdk installieren (2/4)

1. idun-sdk installieren (Weg auf Flipper OS verifizieren: Release,
   Cross-Compile, Paket — je nach Board). Erfolg: `idun --version` bzw.
   `idun-cli --version`.
2. Tests: Testsuite laufen lassen, **Exit 0** erwartet (Emulation war
   350/350 grün unter QEMU/ARM64; auf dem Board native zu messen).
3. Erster `idun-cli`-Aufruf (einfache Antwort bzw. Provider-Live, wenn
   konfiguriert) — Output/Exit notieren.
   **Abnahme:** Installation ok, Testsuite exit 0, erster cli-Aufruf
   erfolgreich (oder dokumentierter Blocker mit Ursache).

## 3. Artefakt / Runtime bereitstellen (vor Messung)

- Finales Artefakt: `Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm`,
  SHA-256 `0e35434393222e6608b7adbfbd04f1caad49930188f630c88c5bf0a7a59a5a5c`,
  2.051.409.748 B, HF `Qapdex/idun-one-rkllm-models` (LFS-OID == SHA).
- Aufs Board/Storage kopieren und die SHA **nach der Kopie** prüfen.
- Klären, welche Runtime den `.rkllm` lädt und wie der Endpunkt bereitgestellt
  wird → Base-URL + Modellnamen für den Harness notieren.

## 4. Messung (3/4)

Referenz (CPU, nicht Produktionsartefakt): eval_set 22/31 (0,71) mit
Default-System; Holdout 7/10 → v2-Prompt 10/10. Diese Zahlen sind der
Vergleichsgrundlage.

1. NPU-Lauf mit dem Harness:

   ```bash
   python3 scripts/idun_eval_harness.py \
     --base-url <NPU-Endpoint>/v1 --model <name> \
     --eval-set docs/idun-one/bench/eval_set.json \
     --out docs/idun-one/bench/eval_npu_<datum>.json
   # zusätzlich (mit v2-Prompt, Text in EVAL_PLAN.md):
   python3 scripts/idun_eval_harness.py \
     --base-url <NPU-Endpoint>/v1 --model <name> \
     --system "$(cat docs/idun-one/bench/system_prompt_v2.txt)" \
     --eval-set docs/idun-one/bench/eval_holdout_fresh.json \
     --out docs/idun-one/bench/holdout_npu_<datum>.json
   ```

2. Konfig mit dem Ergebnis festhalten: Artefakt-SHA, Runtime/Endpoint,
   Prompt-Variante (v2 ja/nein), temp 0, max_tokens, Kontext.
3. Review-Fälle vollständig lesen (z. B. edge-02), nach den bestätigten
   Regeln bewerten; nicht in die Quote zählen.

## 5. Auswertung / Entscheidung (4/4)

- NPU vs CPU-Baseline auf denselben Sets: Treffer (streng/lenient),
  Latenz p50/p95, tokens/s, Review-Liste.
- Akzeptanz prüfen (EVAL_PLAN): Triage ≥ 90 % auf gehaltenen Sets, keine
  kritischen Guardrail-Fehlfälle, Formatstrenge.
- Doku: JSON/MD nach `docs/idun-one/bench/`, Kurzfassung in `EVAL_PLAN.md`,
  Linear HER-4/HER-7 aktualisieren.
- Entscheidung: NPU übernehmen? Wenn nicht: Prompt/Datensatz/Quant anpassen
  und mit **frischem** Holdout erneut messen (kein Tuning auf dem Beweissatz).

## Messprotokoll (Vorlage)

| Datum | Board/OS | Artefakt-SHA | Runtime/Endpoint | Prompt | Set | Treffer/streng | Treffer/lenient | p50/p95 (s) | tok/s | Review | Anmerkung |
|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | |

## Stolperfallen (bekannt)

- Nativem llama-Build: SIGILL → generischer Build (`GGML_NATIVE=OFF`).
- Harness braucht `/v1/chat/completions`; Modellname muss zum Endpoint passen.
- Manuelle/Review-Fälle zählen nicht in der Trefferquote.
- Eine CPU-/Q4-KBaseline ist keine Produktionsaussage — Qualitätsurteile
  erst mit dem finalen NPU-Artefakt.
