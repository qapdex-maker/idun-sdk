---
license: apache-2.0
base_model: Qwen/Qwen2.5-1.5B-Instruct
language:
  - en
  - de
tags:
  - rkllm
  - rk3576
  - on-device-inference
  - quantization
  - w8a8
  - qwen2.5
  - idun-one
---

# IDUN ONE — RK3576/W8A8 artifact: Qwen2.5-1.5B-Instruct

`Qwen2.5-1.5B-Instruct_W8A8_RK3576.rkllm` — a Rockchip RKLLM artifact for
inference on RK3576 target devices (e.g. Sige5 / BPI-M5 Pro). **Not an
HF-loadable model**: do not use it with `transformers`/`from_pretrained` —
it is an NPU artifact produced by the RKLLM-Toolkit pipeline.

## Metadata (manifest-verified)

| Field | Value |
|---|---|
| Base model | `Qwen/Qwen2.5-1.5B-Instruct` (Apache-2.0) |
| Quantization | W8A8, algorithm `normal`, 2 NPU cores, optimization_level 0 |
| max_context | 2048 (load cpu/float32) |
| Toolkit | RKLLM-Toolkit 1.3.1 (airockchip/rknn-llm, cp312) |
| Size | 2,051,409,748 bytes |
| SHA-256 | `683cc3006158e3d6a6a9e325f696dc99dd2e8d0c34c87cdfec946abfe4f719d2` |
| Calibration data | 12 hand-curated German ChatML samples at publication time; the dataset in the idun-sdk repo was extended to 20 samples on 2026-12-21, and a re-quantization with the full set (run 50721019180) will supersede this artifact when it completes |
| Generated | 2026-12-21, GitHub Actions run 50717208188 (ubuntu-latest, 16 GB RAM, x86_64, Python 3.12.16) |

## Usage

- Target device (RK3576/RK3588): load/interpret with the RKLLM runtime
  (rknn-llm, `RKLLM` API). Generated against this toolkit/runtime contract;
  not portable across runtime/platform versions.
- CPU fallback: separate llama.cpp path (not part of this file).
- On-device quantization quality is **not evaluated yet** (evaluation open,
  HER-4). Calibration data is production-near but hand-curated; triage and
  guardrail answers are single-token or short.

## Licenses

- Base model `Qwen2.5-1.5B-Instruct`: Apache-2.0.
- RKLLM-Toolkit: BSD-3-Clause, Copyright (c) Rockchip Electronics Co., Ltd.
- This artifact: no separate license is stipulated; use and redistribution
  are to be determined by your own review. Provided "as is".

## Provenance

Docs/bench/verification: idun-sdk repo, `docs/idun-one/bench/` and
`docs/idun-one/CALIBRATION_DATASET.md` (HER-7, IDUN ONE).
