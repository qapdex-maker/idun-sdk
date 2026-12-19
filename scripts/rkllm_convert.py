#!/usr/bin/env python3
"""Convert a Hugging Face LLM to RKLLM for a Rockchip NPU (IDUN ONE / HER-7).

The script is the host-side half of the L1 preparation: it drives the official
RKLLM-Toolkit (``airockchip/rknn-llm``) on an x86_64 Ubuntu machine and writes a
manifest with the output hash so the deployed .rkllm can be identified later.

It is deliberately stdlib-only itself: the RKLLM-Toolkit is imported only when
a real conversion is requested, so ``--dry-run`` and ``--help`` work without it.

Supported target: RK3576 (2 NPU cores) by default; RK3588 (3 cores) is also
accepted. Quantization W4A16 (default, NPU-friendly for 1-4B) or W8A8.

This script does NOT run inference and does NOT measure the NPU. The Sige5
measurement is a separate, hardware-bound step (see L1_RKLLM_PREPARATION.md).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_VERSION = "0.1.0"
SUPPORTED_PLATFORMS = ("RK3576", "RK3588", "RK3562", "RV1126B")
SUPPORTED_DTYPES = ("W4A16", "W4A16_GX", "W8A8", "W8A8_GX")
TOOLKIT_PYTHON_MIN = (3, 10)
TOOLKIT_PYTHON_MAX = (3, 12)


def _warn(message: str) -> None:
    print(f"WARNING: {message}", file=sys.stderr, flush=True)


def _error(message: str) -> int:
    print(f"ERROR: {message}", file=sys.stderr, flush=True)
    return 2


def _default_algorithm(dtype: str) -> str:
    # Official RKLLM guidance: W4A16/W4A16_GX -> grq, W8A8/W8A8_GX -> normal.
    return "grq" if dtype.startswith("W4A16") else "normal"


def _default_cores(platform: str) -> int:
    return {"RK3576": 2, "RK3588": 3}.get(platform, 1)


def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="rkllm_convert.py",
        description=(
            "Convert a local Hugging Face LLM directory to .rkllm with the "
            "RKLLM-Toolkit (RK3576/RK3588). Host-side prep tool; no inference."
        ),
    )
    parser.add_argument("--model", required=True, type=Path,
                        help="local Hugging Face model directory (must contain config.json)")
    parser.add_argument("--dataset", required=True, type=Path,
                        help="calibration JSON: list of objects with string 'input'/'target'")
    parser.add_argument("--output", required=True, type=Path,
                        help="output .rkllm path")
    parser.add_argument("--platform", default="RK3576", choices=SUPPORTED_PLATFORMS,
                        help="target NPU platform (default: RK3576)")
    parser.add_argument("--dtype", default="W4A16", choices=SUPPORTED_DTYPES,
                        help="quantization dtype (default: W4A16)")
    parser.add_argument("--algorithm", default=None,
                        help="quantized_algorithm (default: grq for W4A16, normal for W8A8)")
    parser.add_argument("--cores", type=int, default=None,
                        help="NPU cores (default: 2 for RK3576, 3 for RK3588)")
    parser.add_argument("--optimization-level", type=int, default=0,
                        help="optimization level 0-3 (default: 0, recommended for runtime performance)")
    parser.add_argument("--max-context", type=int, default=4096,
                        help="max context length in tokens (default: 4096)")
    parser.add_argument("--hybrid-rate", type=float, default=0.0,
                        help="hybrid rate for mixed-precision layers (default: 0)")
    parser.add_argument("--load-device", default="cpu", choices=("cpu", "cuda"),
                        help="conversion host device for loading weights (default: cpu)")
    parser.add_argument("--load-dtype", default="float16",
                        choices=("float32", "float16", "bfloat16"),
                        help="weight dtype while loading (default: float16)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the plan and dependency check; do not import/convert")
    parser.add_argument("--force", action="store_true",
                        help="overwrite an existing output file")
    parser.add_argument("--manifest", type=Path, default=None,
                        help="manifest path (default: <output>.manifest.json)")
    parser.add_argument("--quiet", action="store_true",
                    help="only print errors and the final result")
    parser.add_argument("--version", action="version",
                        version=f"rkllm_convert.py {SCRIPT_VERSION}")
    return parser.parse_args(argv)


def _validate_model(path: Path) -> str:
    if not path.exists():
        return f"Model path does not exist: {path}"
    if not path.is_dir():
        return f"Model path is not a directory: {path}"
    if not (path / "config.json").is_file():
        return f"Not a Hugging Face model directory (missing config.json): {path}"
    return ""


def _load_dataset(path: Path) -> Tuple[Optional[List[Dict[str, str]]], str]:
    if not path.exists():
        return None, f"Dataset does not exist: {path}"
    if not path.is_file():
        return None, f"Dataset is not a file: {path}"
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        return None, f"Dataset is not valid JSON ({path}): {exc}"
    if not isinstance(data, list) or not data:
        return None, "Dataset must be a non-empty JSON list"
    clean: List[Dict[str, str]] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            return None, f"Dataset item {index} is not an object"
        text_input = item.get("input")
        target = item.get("target")
        if not isinstance(text_input, str) or not isinstance(target, str):
            return None, (f"Dataset item {index} needs string fields 'input' and 'target'")
        clean.append({"input": text_input, "target": target})
    return clean, ""


def _print_plan(args: argparse.Namespace, model: Path, samples: int,
                algorithm: str, cores: int, manifest: Path) -> None:
    print("RKLLM conversion plan (IDUN ONE / HER-7)", flush=True)
    print(f"  script:        rkllm_convert.py {SCRIPT_VERSION}", flush=True)
    print(f"  model:         {model}", flush=True)
    print(f"  dataset:       {args.dataset} ({samples} calibration samples)", flush=True)
    print(f"  output:        {args.output}", flush=True)
    print(f"  manifest:      {manifest}", flush=True)
    print(f"  platform:      {args.platform}", flush=True)
    print(f"  dtype:         {args.dtype} / algorithm={algorithm}", flush=True)
    print(f"  cores:         {cores}", flush=True)
    print(f"  optim level:   {args.optimization_level}", flush=True)
    print(f"  max context:   {args.max_context}", flush=True)
    print(f"  hybrid rate:   {args.hybrid_rate}", flush=True)
    print(f"  load device:   {args.load_device} / {args.load_dtype}", flush=True)
    print(f"  dry-run:       {args.dry_run}", flush=True)
    print("", flush=True)
    print("Toolchain (one-time, x86_64 Ubuntu, Python 3.10-3.12):", flush=True)
    print("  git clone https://github.com/airockchip/rknn-llm.git", flush=True)
    print("  # install the wheel matching your Python from rkllm-toolkit/packages, e.g.:", flush=True)
    print("  python -m venv .venv && . .venv/bin/activate", flush=True)
    print("  pip install /path/to/rkllm_toolkit-<version>-cp3XX-....whl", flush=True)
    print("", flush=True)
    if args.dry_run:
        print("DRY RUN: no RKLLM import, no model load, no conversion.", flush=True)
    return None


def _toolkit_version() -> str:
    for name in ("rkllm-toolkit", "rkllm_toolkit", "rknn-llm"):
        try:
            return importlib.metadata.version(name)
        except Exception:
            continue
    return "unknown"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_manifest(path: Path, args: argparse.Namespace, model: Path,
                    samples: int, algorithm: str, cores: int,
                    output: Path, digest: str) -> None:
    record: Dict[str, Any] = {
        "script": "rkllm_convert.py",
        "script_version": SCRIPT_VERSION,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
        },
        "model": {"path": str(model), "config": "config.json"},
        "dataset": {"path": str(args.dataset), "samples": samples},
        "conversion": {
            "tool": "RKLLM-Toolkit (airockchip/rknn-llm)",
            "tool_version": _toolkit_version(),
            "target_platform": args.platform,
            "quantized_dtype": args.dtype,
            "quantized_algorithm": algorithm,
            "num_npu_core": cores,
            "optimization_level": args.optimization_level,
            "max_context": args.max_context,
            "hybrid_rate": args.hybrid_rate,
            "load_device": args.load_device,
            "load_dtype": args.load_dtype,
        },
        "output": {
            "path": str(output),
            "bytes": output.stat().st_size,
            "sha256": digest,
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, sort_keys=True)
        handle.write("\n")


def main(argv: Optional[List[str]] = None) -> int:
    args = _parse_args(argv)
    model = args.model.expanduser().resolve()
    dataset_path = args.dataset.expanduser().resolve()
    output = args.output.expanduser().resolve()
    manifest = (args.manifest.expanduser().resolve()
                if args.manifest else Path(str(output) + ".manifest.json"))

    problem = _validate_model(model)
    if problem:
        return _error(problem)
    samples, problem = _load_dataset(dataset_path)
    if problem:
        return _error(problem)
    if samples is None:
        return _error("Internal error: dataset could not be loaded")

    if output.suffix.lower() != ".rkllm":
        return _error("Output must end with .rkllm")
    if output.exists() and not args.force:
        return _error(f"Output already exists (use --force to overwrite): {output}")
    if args.optimization_level < 0 or args.optimization_level > 3:
        return _error("--optimization-level must be 0-3")
    if args.cores is not None and args.cores < 1:
        return _error("--cores must be >= 1")
    if not (0.0 <= args.hybrid_rate <= 1.0):
        return _error("--hybrid-rate must be between 0 and 1")
    if not (TOOLKIT_PYTHON_MIN <= sys.version_info[:2] <= TOOLKIT_PYTHON_MAX):
        _warn(
            "RKLLM-Toolkit supports Python 3.10-3.12; this is "
            f"Python {platform.python_version()}. Use a matching venv for the real run."
        )

    algorithm = args.algorithm or _default_algorithm(args.dtype)
    cores = args.cores if args.cores is not None else _default_cores(args.platform)
    if args.platform == "RK3588" and cores == 2:
        _warn("RK3588 typically uses 3 NPU cores; passing 2 explicitly.")

    if args.dry_run:
        if args.quiet:
            print(json.dumps({
                "dry_run": True,
                "model": str(model),
                "dataset": str(dataset_path),
                "samples": len(samples),
                "output": str(output),
                "manifest": str(manifest),
                "platform": args.platform,
                "dtype": args.dtype,
                "algorithm": algorithm,
                "cores": cores,
            }, sort_keys=True))
        else:
            _print_plan(args, model, len(samples), algorithm, cores, manifest)
        return 0
    if not args.quiet:
        _print_plan(args, model, len(samples), algorithm, cores, manifest)

    if not args.quiet:
        print(f"Importing RKLLM-Toolkit (Python {platform.python_version()})...",
              flush=True)
    try:
        from rkllm.api import RKLLM  # type: ignore
    except Exception as exc:  # noqa: BLE001 - the tool must explain a missing install
        print(
            "ERROR: RKLLM-Toolkit import failed. Install it on an x86_64 Ubuntu "
            "host with Python 3.10-3.12:\n"
            "  git clone https://github.com/airockchip/rknn-llm.git\n"
            "  # install the wheel matching your Python from rkllm-toolkit/packages\n"
            f"  ({exc})",
            file=sys.stderr,
            flush=True,
        )
        return 2

    llm = RKLLM()
    print(f"[{time.strftime('%H:%M:%S')}] load_huggingface ...", flush=True)
    ret = llm.load_huggingface(
        model=str(model),
        model_lora=None,
        device=args.load_device,
        dtype=args.load_dtype,
        custom_config=None,
        load_weight=True,
    )
    if ret != 0:
        print(f"ERROR: load_huggingface failed (code {ret})", file=sys.stderr, flush=True)
        return ret or 4

    print(f"[{time.strftime('%H:%M:%S')}] build {args.dtype}/{algorithm} "
          f"on {args.platform} ...", flush=True)
    ret = llm.build(
        do_quantization=True,
        optimization_level=args.optimization_level,
        quantized_dtype=args.dtype,
        quantized_algorithm=algorithm,
        target_platform=args.platform,
        num_npu_core=cores,
        extra_qparams=None,
        dataset=str(dataset_path),
        hybrid_rate=args.hybrid_rate,
        max_context=args.max_context,
    )
    if ret != 0:
        print(f"ERROR: build failed (code {ret})", file=sys.stderr, flush=True)
        return ret or 4

    print(f"[{time.strftime('%H:%M:%S')}] export_rkllm ...", flush=True)
    ret = llm.export_rkllm(str(output))
    if ret != 0:
        print(f"ERROR: export_rkllm failed (code {ret})", file=sys.stderr, flush=True)
        return ret or 4

    if not output.is_file() or output.stat().st_size == 0:
        print(f"ERROR: export reported success but {output} is missing/empty",
              file=sys.stderr, flush=True)
        return 4

    digest = _sha256(output)
    _write_manifest(manifest, args, model, len(samples), algorithm, cores,
                    output, digest)
    if not args.quiet:
        print("", flush=True)
        print(f"OK: {output}", flush=True)
        print(f"    {output.stat().st_size} bytes", flush=True)
        print(f"    sha256: {digest}", flush=True)
        print(f"    manifest: {manifest}", flush=True)
    else:
        print(json.dumps({
            "ok": True,
            "output": str(output),
            "bytes": output.stat().st_size,
            "sha256": digest,
            "manifest": str(manifest),
        }, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())