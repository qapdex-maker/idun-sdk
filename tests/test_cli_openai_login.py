"""Regression: the documented `idun login --backend openai` must work.

Real-device finding: OpenAI was reported as "not working" while OpenRouter
worked. The parser advertises `idun login --backend openai`, but cmd_login had
no openai branch and exited with "login not supported for backend 'openai'".
A user following the documented setup therefore never got a usable key.

The test writes into an isolated temp config dir and asserts the real token
file, not a mocked save call. Token value is synthetic.
"""
import getpass
import stat

import idun_cli as cli
import idun.providers as P


class _Args:
    backend = "openai"


def test_login_openai_persists_key_to_own_token_file(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": "sk_synthetic_openai_key")
    monkeypatch.setattr(cli, "do_login",
                        lambda: (_ for _ in ()).throw(
                            AssertionError("azure login must not run for openai")))

    cli.cmd_login(_Args())

    token_file = tmp_path / "openai.token"
    assert token_file.is_file(), "openai login did not persist a token"
    assert token_file.read_text(encoding="utf-8") == "sk_synthetic_openai_key"
    assert stat.S_IMODE(token_file.stat().st_mode) == 0o600
    assert P.resolve_credential(P.get_provider("openai")) == "sk_synthetic_openai_key"


def test_login_openai_empty_input_does_not_write(monkeypatch, tmp_path):
    monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": "   ")
    cli.cmd_login(_Args())
    assert not (tmp_path / "openai.token").exists()
