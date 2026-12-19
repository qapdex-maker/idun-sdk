"""Tests for scripts/rkllm_convert.py using a fake RKLLM-Toolkit.

No real toolkit, model or NPU is needed: the fake rkllm.api records the
load/build/export calls and writes a dummy .rkllm. This tests the orchestration,
validation and manifest, not the Rockchip conversion itself.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "rkllm_convert.py"


def _write_fake_toolkit(path: Path) -> Path:
    rkllm = path / "rkllm"
    rkllm.mkdir(parents=True)
    (rkllm / "__init__.py").write_text("", encoding="utf-8")
    (rkllm / "api.py").write_text(
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "class RKLLM:\n"
        "    def _record(self, name, kwargs):\n"
        "        with Path('fake_calls.jsonl').open('a', encoding='utf-8') as fh:\n"
        "            fh.write(json.dumps({'call': name, 'kwargs': kwargs}, sort_keys=True) + '\\n')\n"
        "\n"
        "    def load_huggingface(self, **kwargs):\n"
        "        self._record('load_huggingface', kwargs)\n"
        "        return 0\n"
        "\n"
        "    def build(self, **kwargs):\n"
        "        self._record('build', kwargs)\n"
        "        return 0\n"
        "\n"
        "    def export_rkllm(self, path):\n"
        "        self._record('export_rkllm', {'path': path})\n"
        "        Path(path).write_bytes(b'fake-rkllm-payload')\n"
        "        return 0\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture()
def workspace(tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "config.json").write_text('{"model_type": "qwen2"}', encoding="utf-8")
    (tmp_path / "dataset.json").write_text(
        json.dumps([
            {"input": "Human: hello\nAssistant: ", "target": "hi"},
            {"input": "Human: 2+2?\nAssistant: ", "target": "4"},
        ]),
        encoding="utf-8",
    )
    toolkit = _write_fake_toolkit(tmp_path / "fakerkllm")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(toolkit)
    return tmp_path, env


def _run(workspace, *args, env=None):
    tmp_path, base_env = workspace
    run_env = base_env if env is None else env
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=tmp_path,
        env=run_env,
        text=True,
        capture_output=True,
        check=False,
    )


def _calls(workspace):
    tmp_path, _ = workspace
    path = tmp_path / "fake_calls.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_dry_run_without_toolkit(workspace):
    tmp_path, _ = workspace
    clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    p = _run(workspace, "--dry-run", "--model", "model", "--dataset", "dataset.json",
             "--output", "out.rkllm", env=clean_env)
    assert p.returncode == 0, p.stderr
    assert "RKLLM conversion plan" in p.stdout
    assert "DRY RUN: no RKLLM import" in p.stdout
    assert not (tmp_path / "fake_calls.jsonl").exists()


def test_real_run_with_fake_toolkit_and_manifest(workspace):
    tmp_path, _ = workspace
    p = _run(workspace, "--model", "model", "--dataset", "dataset.json",
             "--output", "out.rkllm")
    assert p.returncode == 0, p.stderr
    assert "OK: " in p.stdout

    calls = _calls(workspace)
    assert [c["call"] for c in calls] == [
        "load_huggingface", "build", "export_rkllm"
    ]
    build = next(c for c in calls if c["call"] == "build")["kwargs"]
    assert build["target_platform"] == "RK3576"
    assert build["quantized_dtype"] == "W4A16"
    assert build["quantized_algorithm"] == "grq"
    assert build["num_npu_core"] == 2
    assert build["optimization_level"] == 0

    manifest = json.loads(
        (tmp_path / "out.rkllm.manifest.json").read_text(encoding="utf-8"))
    output = Path(manifest["output"]["path"])
    assert manifest["dataset"]["samples"] == 2
    assert manifest["output"]["sha256"] == hashlib.sha256(
        output.read_bytes()).hexdigest()


def test_quiet_dry_run_is_json(workspace):
    p = _run(workspace, "--quiet", "--dry-run", "--model", "model",
             "--dataset", "dataset.json", "--output", "q.rkllm")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["dry_run"] is True
    assert data["samples"] == 2


def test_validation_errors(workspace):
    tmp_path, _ = workspace
    # bad output suffix
    p = _run(workspace, "--model", "model", "--dataset", "dataset.json",
             "--output", "out.txt")
    assert p.returncode == 2
    assert "Output must end with .rkllm" in p.stderr

    # existing output without --force
    p = _run(workspace, "--model", "model", "--dataset", "dataset.json",
             "--output", "out.rkllm")
    assert p.returncode == 0
    p = _run(workspace, "--model", "model", "--dataset", "dataset.json",
             "--output", "out.rkllm")
    assert p.returncode == 2
    assert "already exists" in p.stderr

    # dataset item missing target
    (tmp_path / "bad.json").write_text(
        json.dumps([{"input": "x"}]), encoding="utf-8")
    p = _run(workspace, "--model", "model", "--dataset", "bad.json",
             "--output", "bad.rkllm")
    assert p.returncode == 2
    assert "string fields" in p.stderr


def test_missing_toolkit_is_actionable(workspace):
    tmp_path, _ = workspace
    blocker = tmp_path / "blocker"
    blocker.mkdir()
    (blocker / "rkllm.py").write_text("raise ImportError('blocked by test')\n",
                                      encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(blocker)
    p = _run(workspace, "--model", "model", "--dataset", "dataset.json",
             "--output", "missing.rkllm", env=env)
    assert p.returncode == 2
    assert "RKLLM-Toolkit import failed" in p.stderr
    assert "git clone https://github.com/airockchip/rknn-llm.git" in p.stderr


def test_force_overwrites_existing_output(workspace):
    p = _run(workspace, "--model", "model", "--dataset", "dataset.json",
             "--output", "out.rkllm")
    assert p.returncode == 0
    p = _run(workspace, "--model", "model", "--dataset", "dataset.json",
             "--output", "out.rkllm", "--force")
    assert p.returncode == 0, p.stderr
    assert "OK: " in p.stdout