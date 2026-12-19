import pytest

from idun.providers import _SUPPORT_VISION
from idun_cli import build_parser
from idun_multi import cmd_support


def test_idun_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["--version"])

    assert exc.value.code == 0
    assert capsys.readouterr().out.startswith("idun ")


def test_support_footer_vision_is_derived(capsys):
    assert cmd_support(None) == 0
    out = capsys.readouterr().out

    assert "vision:" in out
    if _SUPPORT_VISION:
        assert "vision: wired for" in out
        assert "vision: not wired into complete() for any provider yet" not in out
    else:
        assert "vision: not wired" in out