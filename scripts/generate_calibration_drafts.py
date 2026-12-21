#!/usr/bin/env python3
"""Generiere Kalibrierdatensatz-Drafts (B) via HF Inference Providers.

Ablauf: Drafts generieren -> Review (dieser Output / JSON-Datei) -> mergen
(--merge) -> commit/push -> Re-Quant-Lauf via
.github/workflows/rkllm-convert.yml. Dieses Skript committet und pusht NICHT.

Die Prompts werden mit dem Chat-Template des ZIELMODELLS gerendert, damit
der Datensatz dem Produktionsformat entspricht (input = templated prompt
mit Assistant-Marker, target = Antwort).

Deps: huggingface_hub, jinja2. Token: HF_TOKEN (env) oder /opt/data/.env.

Beispiele:
  python scripts/generate_calibration_drafts.py \
    --model Qwen/Qwen2.5-1.5B-Instruct --count 8 --output /tmp/drafts.json
  python scripts/generate_calibration_drafts.py ... --merge \
    data/quant/data_quant_qwen25_1.5b.json
"""
import argparse
import json
import os
import sys
import urllib.request

import jinja2
from huggingface_hub import hf_hub_download

ROUTER = 'https://router.huggingface.co/v1/chat/completions'
SYSTEM_DEFAULT = 'You are a helpful assistant.'

CLASSES_IDUN_ONE = [
    'triage_lokal', 'triage_cloud', 'facts_tech', 'numbers_units',
    'privacy_pii', 'error_guardrail', 'format_structured', 'multilingual',
]

DRAFT_INSTRUCTION = """Write {count} calibration samples for an LLM quantization
dataset, language: {lang}. Domain: {domain}.
Cover these classes, distributed across the samples: {classes}.

Return ONLY a JSON array (no markdown, no commentary) with exactly {count}
objects: {{"class": "<class name>", "user": "<the user message>",
"target": "<the ideal assistant answer>"}}.
Rules:
- "user" is the raw user message (no chat markers, no system prompt).
- "target" is a short, realistic ideal answer (1-3 sentences; for triage
  samples a single token such as LOKAL or CLOUD).
- Be concrete and varied; no duplicates."""


def get_token():
    tok = os.environ.get('HF_TOKEN')
    if tok:
        return tok
    env = '/opt/data/.env'
    if os.path.exists(env):
        for line in open(env):
            line = line.strip()
            if line.startswith('HF_TOKEN=') and not line.startswith('#'):
                return line.split('=', 1)[1].strip()
    sys.exit('HF_TOKEN fehlt (env oder /opt/data/.env)')


def load_chat_template(model):
    try:
        path = hf_hub_download(model, 'chat_template.jinja')
        with open(path) as f:
            return f.read()
    except Exception:
        pass
    cfg_path = hf_hub_download(model, 'tokenizer_config.json')
    with open(cfg_path) as f:
        cfg = json.load(f)
    template = cfg.get('chat_template')
    if not template:
        sys.exit(f'kein chat_template fuer {model} gefunden')
    return template


def render(template, system, user):
    messages = []
    if system:
        messages.append({'role': 'system', 'content': system})
    messages.append({'role': 'user', 'content': user})
    env = jinja2.Environment()
    return env.from_string(template).render(
        messages=messages, add_generation_prompt=True)


def draft(draft_model, system, user_prompt, token):
    body = json.dumps({
        'model': draft_model,
        'messages': [
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': user_prompt},
        ],
        'temperature': 0.8,
        'max_tokens': 2500,
    }).encode()
    req = urllib.request.Request(
        ROUTER, data=body, method='POST',
        headers={'Authorization': 'Bearer ' + token,
                 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())['choices'][0]['message']['content']


def parse_drafts(text, count):
    text = text.strip()
    if text.startswith('```'):
        text = text.split('```', 2)[1]
        if text.startswith('json'):
            text = text[4:]
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError('Antwort ist kein JSON-Array')
    out = []
    for item in data[:count]:
        user = item.get('user') or item.get('input')
        target = item.get('target')
        cls = item.get('class', 'general')
        if not isinstance(user, str) or not isinstance(target, str):
            continue
        out.append((cls, user, target))
    if len(out) < count:
        raise ValueError(f'nur {len(out)} gueltige Samples von {count}')
    return out[:count]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True,
                    help='Zielmodell (Chat-Template), z.B. Qwen/Qwen2.5-1.5B-Instruct')
    ap.add_argument('--draft-model',
                    default='Qwen/Qwen2.5-72B-Instruct',
                    help='Modell fuer die Drafts (Inference Providers)')
    ap.add_argument('--count', type=int, default=8)
    ap.add_argument('--output', required=True, help='Drafts-JSON schreiben')
    ap.add_argument('--lang', default='de')
    ap.add_argument('--domain', default='idun-one')
    ap.add_argument('--system', default=SYSTEM_DEFAULT,
                    help='System-Prompt (muss zum Produktionsbetrieb passen)')
    ap.add_argument('--classes', default=','.join(CLASSES_IDUN_ONE))
    ap.add_argument('--merge', default=None,
                    help='bestehendes Dataset in dieses ergaenzen und umschreiben')
    args = ap.parse_args()

    token = get_token()
    template = load_chat_template(args.model)
    classes = [c.strip() for c in args.classes.split(',') if c.strip()]
    user_prompt = DRAFT_INSTRUCTION.format(
        count=args.count, lang=args.lang, domain=args.domain,
        classes=', '.join(classes))

    print(f'drafts: {args.count} via {args.draft_model} -> {args.model}')
    raw = draft(args.draft_model, args.system, user_prompt, token)
    items = parse_drafts(raw, args.count)

    dataset = []
    for cls, user, target in items:
        input_text = render(template, args.system, user)
        dataset.append({'input': input_text, 'target': target})

    if args.merge:
        existing = json.load(open(args.merge))
        existing.extend(dataset)
        dataset = existing
        with open(args.merge, 'w') as f:
            json.dump(dataset, f, ensure_ascii=False, indent=2)
        print(f'merged: {len(dataset)} samples -> {args.merge}')
    else:
        with open(args.output, 'w') as f:
            json.dump(dataset, f, ensure_ascii=False, indent=2)
        print(f'drafts: {len(dataset)} -> {args.output}')

    print('\nReview-Übersicht:')
    for i, (cls, user, target) in enumerate(items, 1):
        print(f'{i:2}. [{cls}] user: {user[:70]!r}')
        print(f'   target: {target[:70]!r}')


if __name__ == '__main__':
    main()
