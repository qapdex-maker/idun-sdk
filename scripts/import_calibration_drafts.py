#!/usr/bin/env python3
"""Manueller Kalibrier-Import (B, ohne Inference-Credits).

Liest rohe Paare {"user": ..., "target": ...} (JSON-Array oder JSONL),
rendert die Prompts mit dem Chat-Template des Zielmodells und validiert
sie (Format, Länge, Duplikate). Schreibt Drafts oder merged per --merge.

Ablauf: eintippen/pasten -> hier rendern/validieren -> Review ->
commit/push -> Re-Quant-Lauf. Kein Commit/Push selbst.

Beispiele:
  python scripts/import_calibration_drafts.py \
    --model Qwen/Qwen2.5-1.5B-Instruct \
    --input /tmp/manual_pairs.json \
    --output /tmp/drafts.json
  python scripts/import_calibration_drafts.py ... --merge \
    data/quant/data_quant_qwen25_1.5b.json
"""
import argparse
import json
import os
import sys

from generate_calibration_drafts import get_token, load_chat_template, render


def load_pairs(path):
    if path.endswith('.jsonl'):
        items = []
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    items.append(json.loads(line))
    else:
        with open(path) as f:
            items = json.load(f)
    pairs = []
    for it in items:
        user = it.get('user') or it.get('prompt')
        target = it.get('target') or it.get('response')
        if not isinstance(user, str) or not isinstance(target, str):
            raise ValueError(f'ungueltiger Eintrag (user/target): {it!r}')
        pairs.append((it.get('class', 'manual'), user, target))
    return pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True,
                    help='Zielmodell (Chat-Template), z.B. '
                         'Qwen/Qwen2.5-1.5B-Instruct')
    ap.add_argument('--input', required=True, help='rohe Paare (JSON/JSONL)')
    ap.add_argument('--output', help='Drafts-JSON schreiben')
    ap.add_argument('--merge', help='bestehendes Dataset ergaenzen und umschreiben')
    ap.add_argument('--system', default='You are a helpful assistant.')
    ap.add_argument('--max-target-chars', type=int, default=2000)
    ap.add_argument('--max-input-chars', type=int, default=4000)
    args = ap.parse_args()

    if not (args.output or args.merge):
        sys.exit('eine Ausgabe nennt: --output oder --merge')

    template = load_chat_template(args.model)
    pairs = load_pairs(args.input)
    dataset, seen, errors = [], set(), []
    for i, (cls, user, target) in enumerate(pairs, 1):
        if len(user) > args.max_input_chars:
            errors.append(f'{i}: input zu lang ({len(user)} > '
                          f'{args.max_input_chars})')
            continue
        if len(target) > args.max_target_chars:
            errors.append(f'{i}: target zu lang ({len(target)} > '
                          f'{args.max_target_chars})')
            continue
        rendered = render(template, args.system, user)
        if rendered in seen:
            errors.append(f'{i}: Duplikat (identisches input)')
            continue
        seen.add(rendered)
        dataset.append({'input': rendered, 'target': target})

    if errors:
        print('FEHLER:')
        for e in errors:
            print(' -', e)
        sys.exit(1)

    if args.merge:
        existing = json.load(open(args.merge))
        existing.extend(dataset)
        with open(args.merge, 'w') as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        print(f'merged: {len(dataset)} Samples -> {args.merge} '
              f'(gesamt {len(existing)})')
    else:
        with open(args.output, 'w') as f:
            json.dump(dataset, f, ensure_ascii=False, indent=2)
        print(f'drafts: {len(dataset)} -> {args.output}')

    print('\nReview-Übersicht:')
    for i, (cls, user, target) in enumerate(pairs[:len(dataset)], 1):
        print(f'{i:2}. [{cls}] user: {user[:70]!r}')
        print(f'   target: {target[:70]!r}')


if __name__ == '__main__':
    main()
