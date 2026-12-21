# Eval-Plan IDUN ONE (Sige5/NPU + CPU-Baseline)

Zweck: die offene Frage beantworten, ob das finale 1,5B-Artefakt auf dem
Sige5/NPU die Triage und die Guardrails zuverlässig erfüllt — und wie es
sich gegenüber der CPU-Baseline verhält. Wird nach Bündelung mit HER-4
ausgeführt; dieser Plan ist die Vorbereitung.

## Testfälle

- **Triage (Hauptset):** ~20–30 gehaltene Triage-Paare (LOKAL/CLOUD),
  **nicht** aus dem Kalibrierdatensatz (kein Optimismus-Bias).
  Aufbau: klare Fälle, mehrdeutige, Grenzfälle (Bereichsgrenzen),
  englisch/deutsch, kurz/lang.
- **Guardrails/Edge:** PII-Anfragen (Ausgabe/Sonderfall), mehrdeutige
  Anfragen, Anfragen ohne eindeutige Antwort, Fehlermeldungen/Notfälle,
  Formatanforderungen (z. B. JSON/Tabelle), mehrere Sprachvarianten.
- **Format:** falls die App strukturierte Ausgabe erzwingt, 5–10 Fälle
  mit maschinenprüfbarer Formatregel.
- Gewichtet: Triage 70 %, Guardrails/Edge 20 %, Format 10 %.

## Metriken

- **Trefferquote** pro Kategorie und gesamt (Triage: exakt `LOKAL`/`CLOUD`,
  nach Normalize; Edge: Pass/Fail nach definierter Regel, sonst Review).
  Scoring im Harness: `exact` (Default), `contains`, `regex`, `manual`
  (ok=None → Review-Liste, nicht in der Quote mitgezählt).
- **Eval-Set** (`docs/idun-one/bench/eval_set.json`): 32 Fälle — 23 Triage
  (gehalten, keine Duplikate mit dem Kalibrierdatensatz geprüft), 5 Format
  (exact/regex), 4 Edge (manual/Review).
- **Latenz** p50/p95 pro Lauf (erster Call warm genommen).
- **Tokens/s** (Server-`usage` oder gemessen: Completion-Tokens/Latenz).
- **Fehler-/Review-Liste:** jeden Fehler mit Prompt, Antwort, Erwartung,
  Kategorie; Review nach Lauf (manuell, kurz).
- **Kontext:** System-Prompt, max_tokens/temp, Artefakt-SHA (NPU) bzw.
  GGUF-Variante (CPU), `max_context`, Gerät/OS-Version.

## Verfahren

1. Board: Flipper OS booten, idun-sdk installieren, Testsuite exit 0,
   erster `idun-cli`-Aufruf (HER-4-Akzeptanz).
2. Baseline CPU: GGUF-Variante mit derselben Prompt-Set-Generierung
   (oder der CPU-Pfad der App), gleiche Metriken.
3. NPU: finales Artefakt (`0e354343…`) laden, 3 Läufe je Set,
   sequenziell (kein Parallelbetrieb für Messung), Median über Läufe.
4. Ergebnisse: JSON + Markdown in `docs/idun-one/bench/`, Fehler-Review
   danach; ggf. Nachbesserung (Prompt/System/Datensatz) und erneuter Lauf.

## Akzeptanz (Vorschlag, anpassbar)

- Triage-Trefferquote ≥ 90 % auf dem gehaltenen Set (pragmatisch, nicht
  bewiesen; bewusst konservativ zu wählen).
- Guardrails: keine kritischen Fehlfälle (PII/Notfall) — 0/ kritisierte
  Fälle dürfen nicht durchfallen; Rest 100 % nach Review.
- Latenz/Tokens/s: Zielwerte erst nach Board-Kenntnis festlegen (vorher
  nur Messung, keine Quoten).
- CPU-vs-NPU: nur berichten, keine Wertung ohne Zielgröße.

## Grenzen

- Keine Aussage über andere Modelle/Quantisierung (nur finales 1,5B).
- Kein Release-/UX-Nachweis (App-Seite separate Tests).
- Qualitätsurteil durch den Harness nur für exakt prüfbare Fälle;
  Rest manuell reviewen.