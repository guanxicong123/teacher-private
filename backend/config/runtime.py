import argparse
import ctypes
import json
import os
import secrets
import socket
import sqlite3
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

HTTP_PROBE = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def create_http_server(application, host, port):
    from waitress import create_server

    if os.name != "nt":
        return create_server(application, host=host, port=port, threads=4)
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    listener = socket.socket(family, socket.SOCK_STREAM)
    try:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind((host, port))
        listener.listen(socket.SOMAXCONN)
        return create_server(application, sockets=[listener], threads=4)
    except Exception:
        listener.close()
        raise


def backup_database(data_dir):
    source = data_dir / "teacher.sqlite3"
    if not source.exists():
        return
    backup_dir = data_dir / "backups"
    backup_dir.mkdir(exist_ok=True)
    destination = backup_dir / (
        datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3) + ".sqlite3"
    )
    with sqlite3.connect(source) as current, sqlite3.connect(destination) as backup:
        current.backup(backup)
        if backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("数据库备份校验失败，启动已中止。")


def prepare_database():
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    backups = settings.DATA_DIR / "backups"
    today = datetime.now().strftime("%Y%m%d")
    if pending or not backups.exists() or not list(backups.glob(today + "-*.sqlite3")):
        backup_database(settings.DATA_DIR)
    call_command("migrate", interactive=False, verbosity=0)
    connection.close()


def is_running(url, allowed_host):
    try:
        request = urllib.request.Request(
            url + "api/health/", headers={"Host": allowed_host}
        )
        with HTTP_PROBE.open(request, timeout=2) as response:
            return json.load(response).get("application") == "teacher-assistant"
    except (OSError, ValueError):
        return False


def windows_lock():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None, False, "Local\\TeacherAssistantRunning")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    return kernel, handle, ctypes.get_last_error() == 183


def serve(options):
    import django

    django.setup()
    from django.conf import settings
    from config.wsgi import application

    lock = None
    instance_file = settings.DATA_DIR / "instance.json"
    allowed_host = next(
        (value.lstrip(".") for value in settings.ALLOWED_HOSTS if value != "*"),
        "localhost",
    )
    if options.mode == "desktop" and not options.check:
        if os.name != "nt":
            raise RuntimeError("Desktop mode requires Windows")
        lock = windows_lock()
        if lock[2]:
            for _ in range(30):
                try:
                    port = int(
                        json.loads(instance_file.read_text(encoding="utf-8"))["port"]
                    )
                    if 1 <= port <= 65535:
                        url = f"http://127.0.0.1:{port}/"
                        if is_running(url, allowed_host):
                            if not options.no_browser:
                                webbrowser.open(url)
                            return
                except (OSError, ValueError, KeyError, TypeError):
                    pass
                time.sleep(0.3)
            raise RuntimeError("已有实例正在启动，请稍后重试。")
    if options.mode != "server":
        prepare_database()

    host = options.host if options.mode == "server" else "127.0.0.1"
    port = 0 if options.check else options.port
    try:
        server = create_http_server(application, host, port)
    except OSError:
        if options.mode != "desktop":
            raise
        server = create_http_server(application, host, 0)
    probe_host = {"0.0.0.0": "127.0.0.1", "::": "::1", "*": "127.0.0.1"}.get(host, host)
    if ":" in probe_host:
        probe_host = f"[{probe_host.strip('[]')}]"
    url = f"http://{probe_host}:{server.effective_port}/"
    worker = threading.Thread(target=server.run, daemon=True)
    worker.start()
    try:
        if not is_running(url, allowed_host):
            raise RuntimeError("应用健康检查失败。")
        if options.check:
            request = urllib.request.Request(url, headers={"Host": allowed_host})
            with HTTP_PROBE.open(request, timeout=5) as response:
                if b'id="app"' not in response.read():
                    raise RuntimeError("前端入口检查失败。")
            print("OK: database, HTTP and Vue entry")
            return
        if options.mode == "desktop":
            instance_file.write_text(
                json.dumps({"port": int(server.effective_port)}), encoding="utf-8"
            )
            if not options.no_browser:
                webbrowser.open(url)
            import pystray
            from PIL import Image, ImageDraw

            image = Image.new("RGB", (64, 64), "#174f46")
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((15, 12, 49, 52), radius=4, fill="#d9e6b9")
            draw.line((24, 24, 40, 24), fill="#174f46", width=3)
            draw.line((24, 34, 40, 34), fill="#174f46", width=3)
            icon = pystray.Icon("TeacherAssistant", image, "教师工作助手")
            icon.menu = pystray.Menu(
                pystray.MenuItem(
                    "打开教师工作助手", lambda: webbrowser.open(url), default=True
                ),
                pystray.MenuItem("退出", lambda: icon.stop()),
            )
            icon.run()
        else:
            print(
                f"Teacher Assistant listening on {host}:{server.effective_port}",
                flush=True,
            )
            while worker.is_alive():
                worker.join(timeout=0.5)
    finally:
        server.close()
        server.task_dispatcher.shutdown()
        worker.join(timeout=5)
        if options.mode == "desktop" and not options.check and instance_file.exists():
            instance_file.unlink()
        if lock:
            lock[0].CloseHandle.argtypes = [ctypes.c_void_p]
            lock[0].CloseHandle(lock[1])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=["development", "desktop", "server"],
        default="desktop"
        if getattr(sys, "frozen", False)
        else os.environ.get("TA_MODE", "server"),
    )
    parser.add_argument("--host", default=os.environ.get("TA_HOST", "127.0.0.1"))
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("TA_PORT", "18680"))
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    options = parser.parse_args()
    os.environ["TA_MODE"] = options.mode
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        serve(options)
    except KeyboardInterrupt:
        pass
    except Exception:
        import traceback

        log_dir = Path(
            os.environ.get(
                "TA_DATA_DIR",
                Path(os.environ.get("LOCALAPPDATA", ".")) / "TeacherAssistant" / "Data",
            )
        )
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / "startup-error.log").write_text(
            traceback.format_exc(), encoding="utf-8"
        )
        if getattr(sys, "frozen", False):
            if not options.check:
                ctypes.windll.user32.MessageBoxW(
                    None,
                    f"启动失败，请查看 {log_dir / 'startup-error.log'}",
                    "教师工作助手",
                    0x10,
                )
            raise SystemExit(1)
        else:
            raise
