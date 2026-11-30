import pytest

from duskit.__main__ import main


def test_version_flag_prints_version_and_exits(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "duskit 0.1.0"


def test_no_flags_returns_zero() -> None:
    assert main([]) == 0
