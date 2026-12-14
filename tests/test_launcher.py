import socket
from pathlib import Path

import pytest

from submission import main
from tools import launcher

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("answers", "expected"),
    [(["1"], "demo"), (["2"], "real"), (["", "3", " 2 "], "real")],
)
def test_menu_repeats_until_a_listed_number(answers, expected):
    replies = iter(answers)

    assert launcher.choose_mode(lambda _prompt: next(replies)) == expected


def test_detects_a_port_that_is_already_taken():
    with socket.socket() as taken:
        taken.bind((launcher.HOST, 0))
        taken.listen()

        assert not launcher.port_is_free(taken.getsockname()[1])


def test_batch_file_is_ascii_with_windows_line_endings():
    content = (ROOT / "RubriQ실행.bat").read_bytes()

    assert content.isascii()
    assert content.count(b"\r\n") == content.count(b"\n")
    assert b"tools\\launcher.py" in content
    assert b"--frozen --no-dev" in content


def test_batch_pins_python_for_install_and_launch_and_defaults_to_demo():
    content = (ROOT / "RubriQ실행.bat").read_text(encoding="ascii")

    assert "sync --frozen --no-dev --python 3.13" in content
    run_command = 'run --frozen --no-dev --python 3.13 python tools\\launcher.py --mode "%MODE%"'
    assert run_command in content
    assert 'set "MODE=demo"' in content
    assert 'if /i "%~1"=="real" set "MODE=real"' in content


def test_explicit_demo_mode_starts_server_without_reading_console(monkeypatch):
    app = object()
    configs = []
    monkeypatch.setattr(launcher, "port_is_free", lambda _port: True)
    monkeypatch.setattr(launcher, "choose_mode", lambda _ask: pytest.fail("Unexpected prompt"))
    monkeypatch.setattr(launcher.threading.Thread, "start", lambda _thread: None)
    monkeypatch.setattr(main, "create_app", lambda: app)
    monkeypatch.setattr("uvicorn.Server.run", lambda server: configs.append(server.config))
    monkeypatch.setenv("RUBRIQ_MODE", "real")
    monkeypatch.setattr(launcher.sys, "path", launcher.sys.path.copy())

    assert launcher.main("demo") == 0
    assert launcher.os.environ["RUBRIQ_MODE"] == "demo"
    assert [(config.app, config.host, config.port) for config in configs] == [
        (app, launcher.HOST, launcher.PORT)
    ]


def test_announce_opens_browser_only_after_server_starts(monkeypatch, capsys):
    started = iter([False, True])
    opened_urls = []
    monkeypatch.setattr(launcher.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(launcher.webbrowser, "open", opened_urls.append)

    launcher.announce(lambda: next(started))

    assert opened_urls == [launcher.URL]
    assert launcher.URL in capsys.readouterr().out


def test_main_refuses_to_start_when_port_is_taken(monkeypatch, capsys):
    monkeypatch.setattr(launcher, "port_is_free", lambda _port: False)

    assert launcher.main("demo") == 1
    assert str(launcher.PORT) in capsys.readouterr().out


def test_public_copy_includes_everything_the_professor_runs():
    listed = (ROOT / "tools/public-files.txt").read_text(encoding="utf-8").splitlines()

    for name in (
        "RubriQ실행.bat",
        "사용설명서.txt",
        "tools/launcher.py",
        "tools/run_submission_check_demo.py",
        "src/submission/demo_ai.py",
        "src/submission/file_flags.py",
        "src/submission/pdfium_page.py",
        "samples/requirements/guide-offline-response.json",
    ):
        assert name in listed
