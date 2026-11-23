"""Tiny read-only HTTP server for the review page's 3D model inspector.

Streamlit can't hand a 40 MB GLB to an iframe, so the page starts this once (in a thread) and embeds
http://<same host>:<port>/viewer#... . It serves only sm/viewer/index.html and model/texture files
inside assets/models; nothing can be written or listed."""
from __future__ import annotations

import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from sm import models

VIEWER = Path(__file__).resolve().parent / "viewer" / "index.html"
SERVE_EXTS = {".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".bin": "application/octet-stream",
              ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
PORT = 8512


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):          # keep the Streamlit console quiet
        pass

    def _send(self, path: Path, ctype: str):
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionError, OSError):  # page closed mid-download
            pass

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/viewer", "/viewer/"):
            return self._send(VIEWER, "text/html; charset=utf-8")
        if url.path.startswith("/m/"):
            root = models.MODELS.resolve()
            p = (root / unquote(url.path[3:])).resolve()
            if p.is_relative_to(root) and p.is_file() and p.suffix.lower() in SERVE_EXTS:
                return self._send(p, SERVE_EXTS[p.suffix.lower()])
        self.send_error(404)


def _free(port: int, host: str) -> bool:
    with socket.socket() as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def start(host: str = "") -> int:
    """Start the server in a daemon thread; returns its port (PORT, or a free one if that's taken)."""
    srv = ThreadingHTTPServer((host, PORT if _free(PORT, host) else 0), Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True, name="sm-model-server").start()
    return srv.server_address[1]


def url_for(path: Path) -> str:
    """Server path for a file inside assets/models."""
    rel = path.resolve().relative_to(models.MODELS.resolve()).as_posix()
    return "/m/" + quote(rel)
