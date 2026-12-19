"""Provider-key isolation (D2, 22.11.2026).

Every provider resolves its own key. Azure keeps a legacy generic env name but
must advertise a provider-specific name first, and the Foundry Agent Service
path must use Entra -- not a silently ignored API key.
"""
from typing import ClassVar

import idun.client as client_mod
from idun import providers as P

AZURE_ENV = ("IDUN_AZURE_KEY", "AZURE_API_KEY", "IDUN_TOKEN", "AZURE_TOKEN")


def _azure(monkeypatch, tmp_path):
    for key in AZURE_ENV:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(
        type(P.get_provider("azure")), "token_file",
        property(lambda self: str(tmp_path / f"{self.id}.token")),
    )
    return P.get_provider("azure")


def test_azure_prefers_provider_specific_env_key(monkeypatch, tmp_path):
    """A provider-specific Azure key must win over legacy generic names."""
    p = _azure(monkeypatch, tmp_path)
    monkeypatch.setenv("IDUN_AZURE_KEY", "azure-key")
    monkeypatch.setenv("IDUN_TOKEN", "legacy-key")
    assert P.resolve_credential(p) == "azure-key"
    assert P.credential_status(p) == "env:IDUN_AZURE_KEY"


def test_azure_legacy_env_is_flagged_as_legacy(monkeypatch, tmp_path):
    """Old generic names still work, but are visibly marked as legacy."""
    p = _azure(monkeypatch, tmp_path)
    monkeypatch.setenv("IDUN_TOKEN", "legacy-key")
    assert P.resolve_credential(p) == "legacy-key"
    assert "legacy" in P.credential_status(p)


def test_other_provider_ignores_azure_legacy_env(monkeypatch, tmp_path):
    """A generic IDUN_TOKEN must never become another provider's key."""
    monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("IDUN_TOKEN", "not-an-openai-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_TOKEN", raising=False)
    monkeypatch.setattr(
        type(P.get_provider("openai")), "token_file",
        property(lambda self: str(tmp_path / f"{self.id}.token")),
    )
    assert P.resolve_credential(P.get_provider("openai")) == ""


def test_azure_complete_uses_entra_and_does_not_read_an_api_key(monkeypatch, tmp_path):
    """Foundry Agent Service uses Entra; the API key must not be consulted."""
    _azure(monkeypatch, tmp_path)
    consulted = []

    def _never(p):
        consulted.append(p.id)
        return "unused-api-key"

    monkeypatch.setattr(P, "resolve_credential", _never)

    class _Result:
        text = "entra-ok"
        steps: ClassVar[list] = []

    class _FakeClient:
        def complete(self, prompt, max_output_tokens=None):
            return _Result()

    monkeypatch.setattr(client_mod, "IdunClient", _FakeClient)
    result = P.complete("azure", "hi")
    assert result.text == "entra-ok"
    assert consulted == [], "azure agent path must not read an API key"
