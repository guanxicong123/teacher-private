"""Packaging test only. Never reads or writes real application data."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import sys
import threading
from http.client import HTTPConnection
import webbrowser

version = (Path(__file__).resolve().parent / "VERSION").read_text().strip()
message = f"TeacherAssistant packaging probe {version} OK".encode("ascii")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(message)))
        self.end_headers()
        self.wfile.write(message)

with HTTPServer(("127.0.0.1", 0), Handler) as server:
    url = f"http://127.0.0.1:{server.server_port}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        local = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            local.request("GET", "/health")
            with local.getresponse() as reply:
                if reply.status != 200 or reply.read() != message:
                    raise RuntimeError("Health check failed")
        finally:
            local.close()
        print(message.decode("ascii"), url, flush=True)
        if "--check" not in sys.argv:
            webbrowser.open(url)
            input("Press Enter to exit the packaging probe.")
    finally:
        server.shutdown()
        t.join()
