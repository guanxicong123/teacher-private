from types import SimpleNamespace
import os
import socket
import json

import pytest

from config import runtime


@pytest.mark.skipif(os.name != "nt", reason="Windows desktop startup")
@pytest.mark.parametrize("port", [54321, "54321"])
def test_repeated_desktop_launch_accepts_saved_port_types(
    settings, tmp_path, monkeypatch, port
):
    settings.DATA_DIR = tmp_path
    (tmp_path / "instance.json").write_text(
        json.dumps({"port": port}), encoding="utf-8"
    )
    monkeypatch.setattr(runtime, "windows_lock", lambda: (None, None, True))
    seen = []

    def running(url, allowed_host):
        seen.append(url)
        return True

    def unexpected_wait(delay):
        pytest.fail("A valid running instance should open immediately")

    monkeypatch.setattr(runtime, "is_running", running)
    monkeypatch.setattr(runtime.time, "sleep", unexpected_wait)
    runtime.serve(SimpleNamespace(mode="desktop", check=False, no_browser=True))
    assert seen == ["http://127.0.0.1:54321/"]


@pytest.mark.skipif(os.name != "nt", reason="Windows socket exclusivity")
def test_windows_listener_rejects_a_port_already_used_with_reuse_enabled():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as existing:
        existing.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        existing.bind(("127.0.0.1", 0))
        existing.listen(1)
        with pytest.raises(OSError):
            runtime.create_http_server(
                lambda environ, start_response: [],
                "127.0.0.1",
                existing.getsockname()[1],
            )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.2", "0.0.0.0"])
def test_server_check_with_domain_only_allowed_host(settings, tmp_path, host):
    settings.ALLOWED_HOSTS = ["teacher.example.invalid"]
    settings.WEB_DIR = tmp_path
    (tmp_path / "index.html").write_text('<div id="app"></div>', encoding="utf-8")
    runtime.serve(
        SimpleNamespace(mode="server", host=host, port=0, check=True, no_browser=True)
    )


@pytest.mark.django_db(transaction=True)
def test_desktop_check_leaves_running_instance_untouched(
    settings, tmp_path, monkeypatch
):
    settings.DATA_DIR = tmp_path
    settings.WEB_DIR = tmp_path
    (tmp_path / "index.html").write_text('<div id="app"></div>', encoding="utf-8")
    instance = tmp_path / "instance.json"
    instance.write_text('{"port": 18680}', encoding="utf-8")

    def reject_lock():
        raise AssertionError("Verification must not acquire the production mutex")

    monkeypatch.setattr(runtime, "windows_lock", reject_lock)
    monkeypatch.setattr(runtime, "prepare_database", lambda: None)
    runtime.serve(
        SimpleNamespace(
            mode="desktop", host="127.0.0.1", port=0, check=True, no_browser=True
        )
    )
    assert instance.read_text(encoding="utf-8") == '{"port": 18680}'
