#!/usr/bin/env python3
"""Eval-Harness IDUN ONE gegen einen OpenAI-kompatiblen Server.

Setzt ein JSON-Array aus {"id","prompt","expected","check"} ab (check:
exact|contains|regex|manual; 'manual' => ok=None, landet in der Review-
Liste). Misst Trefferquote über beantwortbare Fälle, Latenz und tokens/s,
schreibt JSON + Markdown. Sequenziell, temp 0 (deterministisch).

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
                    help='JSON: [{"id","prompt","expected","check"}, ...]')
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
        check = c.get('check', 'exact')
        msg, dt, usage = call(args.base_url, args.model, c['prompt'],
                              args.system, args.max_tokens)
        got = msg.strip()
        ok = score(got, c['expected'], check)
        completion = usage.get('completion_tokens')
        tps = (completion / dt) if completion else None
        results.append({'id': c['id'], 'check': check,
                        'expected': c['expected'], 'got': got, 'ok': ok,
                        'latency_s': round(dt, 3),
                        'completion_tokens': completion,
                        'tokens_per_s': round(tps, 1) if tps else None})

    eligible = [r for r in results if r['ok'] is not None]
    hits = sum(1 for r in eligible if r['ok'])
    lats = [r['latency_s'] for r in results]
    tps = [r['tokens_per_s'] for r in results if r['tokens_per_s']]
    failed = [r['id'] for r in results if r['ok'] is False]
    review = [r['id'] for r in results if r['ok'] is None]

    summary = {
        'model': args.model,
        'base_url': args.base_url,
        'cases': len(results),
        'scored': len(eligible),
        'hits': hits,
        'accuracy': round(hits / len(eligible), 4) if eligible else None,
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
          f'Treffer: {hits} ({summary["accuracy"]})',
          '']
    if review:
        md.append(f'Review nötig (manual): {", ".join(review)}')
    if failed:
        md.append(f'Fehlgeschlagen: {", ".join(failed)}')
    md += ['', '| id | check | ok | Latenz (s) | tokens/s | got | expected |',
           '|---|---|---|---|---|---|---|']
    for r in results:
        ok_txt = 'Review' if r['ok'] is None else ('ja' if r['ok'] else 'nein')
        md.append(f"| {r['id']} | {r['check']} | {ok_txt} | {r['latency_s']} | "
                  f"{r['tokens_per_s'] or '-'} | `{r['got'][:60]}` | "
                  f"`{r['expected'][:60]}` |")
    md_path = os.path.splitext(args.out)[0] + '.md'
    with open(md_path, 'w') as f:
        f.write('\n'.join(md) + '\n')

    print(f"Treffer: {hits}/{len(eligible)} ({summary['accuracy']})")
    print(f"Latenz p50/p95: {summary['latency_p50_s']}/"
          f"{summary['latency_p95_s']} s")
    print(f'tokens/s (Mittel): {summary["tokens_per_s_mean"]}')
    if failed:
        print(f'Fehlgeschlagen: {", ".join(failed)}')
    if review:
        print(f'Review nötig: {", ".join(review)}')
    print(f'geschrieben: {args.out}, {md_path}')


if __name__ == '__main__':
    main()
