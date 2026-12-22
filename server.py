"""Dependency-free HTTP/SSE server for the Christmas Game Edition 2026."""
import argparse
import hashlib
import hmac
import io
import json
import mimetypes
import os
import secrets
import socket
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from data import DRINK_IMAGES
from engine import Game

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DATA_DIR", ROOT / "runtime")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
UPLOADS = DATA / "uploads"
UPLOADS.mkdir(exist_ok=True)
INSTAGRAM_SOURCES = ROOT / "bronmateriaal" / "instagram"
INSTAGRAM_SOURCES.mkdir(parents=True, exist_ok=True)
LOCATION_SOURCES = ROOT / "bronmateriaal" / "locaties"
LOCATION_SOURCES.mkdir(parents=True, exist_ok=True)
MINORITY_SOURCES = ROOT / "bronmateriaal" / "minority"
MINORITY_SOURCES.mkdir(parents=True, exist_ok=True)
REBUS_SOURCES = ROOT / "bronmateriaal" / "rebus"
REBUS_SOURCES.mkdir(parents=True, exist_ok=True)
SOURCE_IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                      ".webp": "image/webp", ".gif": "image/gif"}
LOCATION_TYPES = {**SOURCE_IMAGE_TYPES, ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm"}
AUDIO_TYPES = {".m4a": "audio/mp4"}
AUDIO_LOCK = threading.Lock()

def ensure_audio_sidecar(path, root):
    """Extract a separate AAC track for browser playback of a local video."""
    if path.exists() or path.parent != root / "audio" or path.suffix.lower() != ".m4a":
        return
    with AUDIO_LOCK:
        if path.exists():
            return
        source = next((candidate for candidate in root.iterdir()
                       if candidate.is_file() and candidate.stem == path.stem
                       and candidate.suffix.lower() in (".mp4", ".m4v")), None)
        if not source:
            return
        path.parent.mkdir(exist_ok=True)
        temporary = path.with_name(path.stem + "-converting.m4a")
        try:
            subprocess.run(["avconvert", "--source", str(source), "--preset", "PresetAppleM4A",
                            "--output", str(temporary), "--replace"], check=True, timeout=120,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            temporary.replace(path)
        except (OSError, subprocess.SubprocessError):
            temporary.unlink(missing_ok=True)
GAME = Game(DATA / "game.sqlite3")
PIN_FILE = DATA / "host-pin.sha256"
PIN_TEXT_FILE = DATA / "host-pin.txt"
CONFIGURED_HOST_PIN = os.environ.get("HOST_PIN", "").strip()
if CONFIGURED_HOST_PIN:
    HOST_PIN = CONFIGURED_HOST_PIN
    PIN_TEXT_FILE.write_text(HOST_PIN)
    os.chmod(PIN_TEXT_FILE, 0o600)
    PIN_FILE.write_text(hashlib.sha256(HOST_PIN.encode()).hexdigest())
    os.chmod(PIN_FILE, 0o600)
elif not PIN_TEXT_FILE.exists():
    HOST_PIN = "".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(8))
    PIN_TEXT_FILE.write_text(HOST_PIN)
    os.chmod(PIN_TEXT_FILE, 0o600)
    PIN_FILE.write_text(hashlib.sha256(HOST_PIN.encode()).hexdigest())
    os.chmod(PIN_FILE, 0o600)
else:
    HOST_PIN = PIN_TEXT_FILE.read_text().strip()

def local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()

class Handler(BaseHTTPRequestHandler):
    server_version = "DeAapjes/2026"

    def _join_url(self, state):
        base_url = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
        if not base_url:
            scheme = self.headers.get("X-Forwarded-Proto", "http").split(",", 1)[0].strip()
            host = self.headers.get("X-Forwarded-Host", self.headers.get("Host", "")).split(",", 1)[0].strip()
            if not host:
                host = f"{local_ip()}:{self.server.server_port}"
            base_url = f"{scheme}://{host}"
        return f"{base_url}/?room={state['room']}"

    def log_message(self, fmt, *args):
        if not self.path.startswith("/api/"):
            super().log_message(fmt, *args)

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, mime=None):
        if not path.is_file():
            self.send_error(404)
            return
        size = path.stat().st_size
        start, end = 0, size - 1
        range_header = self.headers.get("Range", "")
        if range_header.startswith("bytes="):
            try:
                first, last = range_header[6:].split("-", 1)
                start = int(first) if first else max(0, size - int(last))
                end = min(size - 1, int(last)) if first and last else size - 1
                if not 0 <= start <= end < size:
                    raise ValueError
            except ValueError:
                self.send_error(416)
                return
        partial = range_header.startswith("bytes=")
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-store" if path.suffix in (".html", ".js", ".css") else "public, max-age=3600")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        with path.open("rb") as source:
            source.seek(start)
            remaining = end - start + 1
            while remaining:
                chunk = source.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def _body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 55_000_000:
            raise ValueError("Bestand is te groot")
        return self.rfile.read(length)

    def do_GET(self):
        route = urlparse(self.path)
        query = parse_qs(route.query)
        token = query.get("token", [""])[0]
        if route.path == "/api/state":
            state = GAME.public_state(token)
            state["join_url"] = self._join_url(state)
            self._json(state)
        elif route.path == "/api/events":
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            revision = -1
            try:
                while True:
                    with GAME.condition:
                        GAME.tick()
                        if GAME.s["revision"] == revision:
                            GAME.condition.wait(timeout=0.4)
                        state = GAME.public_state(token)
                        state["join_url"] = self._join_url(state)
                    if state["revision"] != revision:
                        self.wfile.write(("data: " + json.dumps(state, ensure_ascii=False) + "\n\n").encode())
                        self.wfile.flush()
                        revision = state["revision"]
                    else:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
        elif route.path == "/api/export":
            if not GAME.is_host(token):
                self._json({"error": "Hosttoegang nodig"}, 403)
                return
            self._json({"catalog": GAME.s["catalog"], "schedule": GAME.s["schedule"], "settings": GAME.s["settings"],
                        "players": [{"name": p["name"], "photo": p["photo"], "instagram": p["instagram"]} for p in GAME.s["players"]]})
        elif route.path == "/api/source-files":
            if not GAME.is_host(token):
                self._json({"error": "Hosttoegang nodig"}, 403)
                return
            kind = query.get("kind", ["instagram"])[0]
            if kind not in ("instagram", "geo"):
                self._json({"error": "Onbekend bronmateriaal"}, 400)
                return
            source_dir = LOCATION_SOURCES if kind == "geo" else INSTAGRAM_SOURCES
            types = LOCATION_TYPES if kind == "geo" else SOURCE_IMAGE_TYPES
            files = sorted((p for p in source_dir.iterdir()
                            if p.is_file() and not p.is_symlink() and p.suffix.lower() in types),
                           key=lambda p: p.name.casefold())
            self._json({"files": [{"name": p.name,
                                    "type": types[p.suffix.lower()],
                                    "url": "/bronmateriaal/" + ("locaties" if kind == "geo" else "instagram") + "/" + quote(p.name, safe="") + "?v=" + str(p.stat().st_mtime_ns)}
                                   for p in files]})
        elif route.path == "/api/qr":
            url = query.get("url", [""])[0]
            if len(url) > 400 or not url.startswith(("http://", "https://")):
                self.send_error(400)
                return
            try:
                import qrcode
                from qrcode.image.svg import SvgPathImage

                code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
                code.add_data(url)
                code.make(fit=True)
                image = code.make_image(image_factory=SvgPathImage)
                output = io.BytesIO()
                image.save(output)
            except ImportError:
                self.send_error(503, "Installeer de QR-code-dependency uit requirements.txt")
                return
            body = output.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
        elif route.path.startswith("/uploads/"):
            relative = unquote(route.path[len("/uploads/"):])
            root = UPLOADS.resolve()
            path = (root / relative).resolve()
            if root not in path.parents or path.suffix.lower() not in {**LOCATION_TYPES, **AUDIO_TYPES}:
                self.send_error(404)
                return
            ensure_audio_sidecar(path, root)
            self._file(path, {**LOCATION_TYPES, **AUDIO_TYPES}[path.suffix.lower()])
        elif route.path in DRINK_IMAGES:
            self._file(ROOT / route.path.lstrip("/"), "image/png")
        elif route.path.startswith("/bronmateriaal/instagram/"):
            relative = unquote(route.path[len("/bronmateriaal/instagram/"):])
            root = INSTAGRAM_SOURCES.resolve()
            path = (root / relative).resolve()
            if root not in path.parents or path.suffix.lower() not in SOURCE_IMAGE_TYPES:
                self.send_error(404)
                return
            self._file(path, SOURCE_IMAGE_TYPES[path.suffix.lower()])
        elif route.path.startswith("/bronmateriaal/minority/"):
            relative = unquote(route.path[len("/bronmateriaal/minority/"):])
            root = MINORITY_SOURCES.resolve()
            path = (root / relative).resolve()
            if root not in path.parents or path.suffix.lower() not in SOURCE_IMAGE_TYPES:
                self.send_error(404)
                return
            self._file(path, SOURCE_IMAGE_TYPES[path.suffix.lower()])
        elif route.path.startswith("/bronmateriaal/rebus/"):
            relative = unquote(route.path[len("/bronmateriaal/rebus/"):])
            root = REBUS_SOURCES.resolve()
            path = (root / relative).resolve()
            if root not in path.parents or path.suffix.lower() not in SOURCE_IMAGE_TYPES:
                self.send_error(404)
                return
            captions = {item.get("caption_image") for item in GAME.s["catalog"].get("rebus", []) if item.get("caption_image")}
            if route.path in captions and not GAME.is_host(query.get("token", [""])[0]):
                current = GAME.s.get("current") or {}
                if current.get("kind") != "rebus" or current.get("phase") != "results" or current.get("content", {}).get("caption_image") != route.path:
                    self.send_error(403, "De originele caption verschijnt pas na de uitslag")
                    return
            self._file(path, SOURCE_IMAGE_TYPES[path.suffix.lower()])
        elif route.path.startswith("/bronmateriaal/locaties/"):
            relative = unquote(route.path[len("/bronmateriaal/locaties/"):])
            root = LOCATION_SOURCES.resolve()
            path = (root / relative).resolve()
            if root not in path.parents or path.suffix.lower() not in {**LOCATION_TYPES, **AUDIO_TYPES}:
                self.send_error(404)
                return
            ensure_audio_sidecar(path, root)
            self._file(path, {**LOCATION_TYPES, **AUDIO_TYPES}[path.suffix.lower()])
        else:
            allowed = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js",
                       "/series-ui.js": "series-ui.js", "/style.css": "style.css"}
            name = allowed.get(route.path)
            if route.path.startswith("/assets/"):
                self._file(ROOT / "web" / "assets" / Path(route.path).name)
            else:
                self._file(ROOT / "web" / name) if name else self.send_error(404)

    def do_POST(self):
        route = urlparse(self.path)
        try:
            if route.path == "/api/upload":
                token = self.headers.get("X-Game-Token", "")
                if not GAME.is_host(token):
                    self._json({"error": "Hosttoegang nodig"}, 403)
                    return
                mime = self.headers.get("Content-Type", "")
                ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif",
                       "video/mp4": ".mp4", "video/webm": ".webm"}.get(mime)
                if not ext:
                    raise ValueError("Upload een JPG, PNG, WebP, GIF, MP4 of WebM")
                raw = self._body()
                limit = 50_000_000 if mime.startswith("video/") else 5_000_000
                if not raw or len(raw) > limit:
                    raise ValueError("Bestand is te groot (foto max 5 MB, video max 50 MB)")
                name = secrets.token_hex(12) + ext
                (UPLOADS / name).write_bytes(raw)
                self._json({"url": "/uploads/" + name})
                return
            body = json.loads(self._body() or b"{}")
            if route.path == "/api/login":
                pin_hash = hashlib.sha256(str(body.get("pin", "")).encode()).hexdigest()
                if not hmac.compare_digest(pin_hash, PIN_FILE.read_text().strip()):
                    self._json({"error": "Onjuiste hostcode"}, 403)
                    return
                self._json({"token": GAME.s["host_token"]})
            elif route.path == "/api/join":
                p = GAME.join(str(body.get("room", "")), body.get("name", ""), body.get("token"))
                self._json({"token": p["token"], "id": p["id"]})
            elif route.path == "/api/submit":
                result = GAME.submit(body.get("token"), body.get("round_id"), body.get("value"), body.get("step", 0), body.get("elapsed_ms"), body.get("draft_revision"))
                self._json(result or {"ok": True})
            elif route.path == "/api/host":
                if not GAME.is_host(body.get("token")):
                    self._json({"error": "Hosttoegang nodig"}, 403)
                    return
                GAME.host_action(body.get("action"), body.get("payload", {}))
                self._json({"ok": True})
            else:
                self.send_error(404)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self._json({"error": str(exc)}, 400)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8765")))
    args = parser.parse_args()
    server = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    ip = local_ip()
    print("\nDE AAPJES 🙈🙊🐒🐵 — Christmas Game Edition 2026", flush=True)
    print(f"TV met regie: http://localhost:{args.port}/?screen=control", flush=True)
    print(f"Host: http://localhost:{args.port}/?screen=host", flush=True)
    print(f"TV: http://localhost:{args.port}/?screen=tv", flush=True)
    print(f"Telefoons: http://{ip}:{args.port}/?room={GAME.s['room']}", flush=True)
    print(f"Roomcode: {GAME.s['room']}", flush=True)
    print(f"Hostcode: {HOST_PIN} (ook in runtime/host-pin.txt)", flush=True)
    print("Druk Ctrl+C om te stoppen.\n", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
