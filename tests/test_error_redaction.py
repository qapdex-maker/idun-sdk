"""Provider error bodies must not echo OpenAI-style API keys."""
from idun import providers as P


def test_openai_style_keys_are_redacted():
    leak = ("Authorization: Bearer sk-synthetic-secret-value-123 "
            "and sk-proj-syntheticprojectkey456 "
            "from user key=sk-live-synthetic-789")
    clean = P._sanitize_error_body(leak)
    assert "sk-synthetic-secret-value-123" not in clean
    assert "sk-proj-syntheticprojectkey456" not in clean
    assert "sk-live-synthetic-789" not in clean
    assert "<redacted>" in clean
