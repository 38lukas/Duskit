import pytest

from duskit.__main__ import main


def test_version_flag_prints_version_and_exits(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "duskit 0.1.0"


def test_no_flags_runs_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []

    def fake_run() -> int:
        calls.append(True)
        return 0

    monkeypatch.setattr("duskit.app.run", fake_run)
    assert main([]) == 0
    assert calls == [True]


def test_version_flag_survives_missing_stdio(monkeypatch: pytest.MonkeyPatch) -> None:
    """A windowed exe has sys.stdout and sys.stderr set to None."""
    monkeypatch.setattr("sys.stdout", None)
    monkeypatch.setattr("sys.stderr", None)
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
