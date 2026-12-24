#!/usr/bin/env python3
"""Eval-Harness IDUN ONE gegen einen OpenAI-kompatiblen Server.

Fall-Formate:
  {"id","prompt","expected","check"}  check: exact|contains|regex|manual
  {"id","prompt","must","must_not"}   Regeln: muss / darf nicht (Regex)
'check':'manual' => ok=None (Review). Zusätzlich wird eine lenient Variante
berechnet (Code-Fences entfernt), um "gültiges JSON, verpackt" von
"ungültig" zu trennen; primär bleibt der strenge Wert.

Misst Trefferquote (streng und lenient), Latenz und tokens/s, schreibt
JSON + Markdown. Sequenziell, temp 0 (deterministisch).

Beispiel:
  python scripts/idun_eval_harness.py \
    --base-url http://localhost:8080/v1 \
    --model idun-local \
    --eval-set docs/idun-one/bench/eval_set.json \
    --out /tmp/eval.json
"""
import argparse
import json
import os
import re
import statistics
import sys
import time
import urllib.request


def call(base_url, model, prompt, system, max_tokens, timeout=180):
    payload = json.dumps({
        'model': model,
        'messages': ([{'role': 'system', 'content': system}] if system else [])
        + [{'role': 'user', 'content': prompt}],
        'temperature': 0,
        'max_tokens': max_tokens,
    }).encode()
    req = urllib.request.Request(
        base_url.rstrip('/') + '/chat/completions', data=payload,
        method='POST',
        headers={'Authorization': 'Bearer ' + os.environ.get('EVAL_TOKEN', ''),
                 'Content-Type': 'application/json'})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    dt = time.perf_counter() - t0
    msg = data['choices'][0]['message']['content']
    usage = data.get('usage') or {}
    return msg, dt, usage


def norm(s):
    return ' '.join(s.strip().lower().split())


def score(got, expected, check='exact'):
    if check == 'manual':
        return None
    if check == 'contains':
        return norm(expected) in norm(got)
    if check == 'regex':
        return re.search(expected, got, re.S) is not None
    return norm(got) == norm(expected)


def check_text(text, c):
    """Bewertung eines Textes; None => Review (manual)."""
    if c.get('check') == 'manual':
        return None
    if 'must' in c:
        ok = re.search(c['must'], text, re.I | re.S) is not None
        mn = c.get('must_not')
        if mn is not None:
            ok = ok and re.search(mn, text, re.I | re.S) is None
        return ok
    return score(text, c['expected'], c.get('check', 'exact'))


def strip_fences(s):
    return re.sub(r'^\s*```[a-zA-Z]*\s*|\s*```\s*$', '', s,
                  flags=re.S).strip()


def percentile(values, p):
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base-url', required=True,
                    help='z.B. http://localhost:8080/v1')
    ap.add_argument('--model', required=True)
    ap.add_argument('--eval-set', required=True,
                    help='JSON: Liste von Fall-Objekten (siehe EVAL_PLAN)')
    ap.add_argument('--out', required=True, help='Ergebnis-JSON schreiben')
    ap.add_argument('--system', default='You are a helpful assistant.')
    ap.add_argument('--max-tokens', type=int, default=256)
    ap.add_argument('--limit', type=int, default=None)
    args = ap.parse_args()

    cases = json.load(open(args.eval_set))
    if args.limit:
        cases = cases[:args.limit]

    results = []
    for c in cases:
        msg, dt, usage = call(args.base_url, args.model, c['prompt'],
                              args.system, args.max_tokens)
        got = msg.strip()
        ok = check_text(got, c)
        ok_ls = check_text(strip_fences(got), c)
        completion = usage.get('completion_tokens')
        tps = (completion / dt) if completion else None
        results.append({'id': c['id'], 'check': c.get('check', 'exact'),
                        'expected': c.get('expected'), 'got': got, 'ok': ok,
                        'ok_lenient': ok_ls, 'latency_s': round(dt, 3),
                        'completion_tokens': completion,
                        'tokens_per_s': round(tps, 1) if tps else None})

    eligible = [r for r in results if r['ok'] is not None]
    eligible_ls = [r for r in results if r['ok_lenient'] is not None]
    hits = sum(1 for r in eligible if r['ok'])
    hits_ls = sum(1 for r in eligible_ls if r['ok_lenient'])
    lats = [r['latency_s'] for r in results]
    tps = [r['tokens_per_s'] for r in results if r['tokens_per_s']]
    failed = [r['id'] for r in results if r['ok'] is False]
    review = [r['id'] for r in results if r['ok'] is None]
    lenient_only = [r['id'] for r in results
                    if r['ok'] is False and r['ok_lenient'] is True]

    summary = {
        'model': args.model,
        'base_url': args.base_url,
        'cases': len(results),
        'scored': len(eligible),
        'hits': hits,
        'accuracy': round(hits / len(eligible), 4) if eligible else None,
        'scored_lenient': len(eligible_ls),
        'hits_lenient': hits_ls,
        'accuracy_lenient': round(hits_ls / len(eligible_ls), 4)
        if eligible_ls else None,
        'lenient_only': lenient_only,
        'latency_p50_s': round(percentile(lats, 50), 3),
        'latency_p95_s': round(percentile(lats, 95), 3),
        'tokens_per_s_mean': round(statistics.mean(tps), 1) if tps else None,
        'failed': failed,
        'review': review,
        'results': results,
    }
    with open(args.out, 'w') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    md = [f'# Eval-Ergebnis: {args.model}',
          '', f'Fälle: {len(results)} (beantwortet: {len(eligible)}), '
          f'Treffer: {hits} ({summary["accuracy"]}); lenient: '
          f'{hits_ls}/{len(eligible_ls)} ({summary["accuracy_lenient"]})',
          '']
    if lenient_only:
        md.append(f'Nur lenient (Format/Fences): {", ".join(lenient_only)}')
    if review:
        md.append(f'Review nötig (manual): {", ".join(review)}')
    if failed:
        md.append(f'Fehlgeschlagen (streng): {", ".join(failed)}')
    md += ['', '| id | check | ok / lenient | Latenz (s) | tokens/s | '
           'got | expected |', '|---|---|---|---|---|---|---|']
    for r in results:
        ok_txt = 'Review' if r['ok'] is None else (
            'ja' if r['ok'] else 'nein') + (
            '/' + ('ja' if r['ok_lenient'] else 'nein'))
        md.append(f"| {r['id']} | {r['check']} | {ok_txt} | {r['latency_s']} | "
                  f"{r['tokens_per_s'] or '-'} | `{r['got'][:60]}` | "
                  f"`{str(r['expected'])[:60]}` |")
    md_path = os.path.splitext(args.out)[0] + '.md'
    with open(md_path, 'w') as f:
        f.write('\n'.join(md) + '\n')

    print(f"Treffer: {hits}/{len(eligible)} ({summary['accuracy']}); "
          f"lenient {hits_ls}/{len(eligible_ls)} "
          f"({summary['accuracy_lenient']})")
    print(f"Latenz p50/p95: {summary['latency_p50_s']}/"
          f"{summary['latency_p95_s']} s")
    print(f'tokens/s (Mittel): {summary["tokens_per_s_mean"]}')
    if lenient_only:
        print(f'Nur lenient: {", ".join(lenient_only)}')
    if failed:
        print(f'Fehlgeschlagen (streng): {", ".join(failed)}')
    if review:
        print(f'Review nötig: {", ".join(review)}')
    print(f'geschrieben: {args.out}, {md_path}')


if __name__ == '__main__':
    main()
