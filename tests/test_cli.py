"""Tests for the Relay Core command-line interface."""

from relay_core.cli import main


def test_no_command_prints_help(capsys) -> None:
    exit_code = main([])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "usage:" in captured.out
    assert "status" in captured.out


def test_status_reports_scaffold_state(capsys) -> None:
    exit_code = main(["status"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Python scaffold is ready" in captured.out
    assert "not implemented yet" in captured.out


def test_version_prints_package_version(capsys) -> None:
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("The argparse version action should exit successfully.")

    captured = capsys.readouterr()
    assert "relay 0.1.0" in captured.out
