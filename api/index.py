import hashlib
import json
import mimetypes
import os
import secrets
import uuid
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen

from data import DRINK_IMAGES, KINDS
from engine import Game, default_state


SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
HOST_PIN = os.environ.get("HOST_PIN", "")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
BUCKET = "de-aapjes-media"


class APIError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _supabase(path, method="GET", body=None, content_type="application/json"):
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise APIError("Supabase-serverconfiguratie ontbreekt", 503)
    raw = None
    if body is not None:
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
    request = Request(
        SUPABASE_URL + path,
        data=raw,
        method=method,
        headers={
            "apikey": SUPABASE_SERVICE_KEY,
            "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
            "Content-Type": content_type,
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=15) as response:
            data = response.read()
            return json.loads(data) if data else None
    except HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", "replace")
        raise APIError("Databasefout: " + detail, 502) from exc
    except (TimeoutError, URLError, OSError) as exc:
        raise APIError("Supabase is tijdelijk niet bereikbaar", 503) from exc


def _rpc(name, payload):
    result = _supabase("/rest/v1/rpc/" + name, "POST", payload)
    if isinstance(result, list) and len(result) == 1:
        return result[0]
    return result


def load_state():
    initial = default_state()
    loaded = _rpc(
        "aapjes_load_state",
        {
            "p_room_id": str(uuid.uuid4()),
            "p_initial_state": initial,
            "p_host_token_hash": hashlib.sha256(initial["host_token"].encode()).hexdigest(),
        },
    )
    if not isinstance(loaded, dict) or not isinstance(loaded.get("state"), dict):
        raise APIError("Supabase gaf geen geldige spelstatus terug", 502)
    return loaded


def save_state(room_id, expected_revision, state):
    result = _rpc(
        "aapjes_commit_state",
        {
            "p_room_id": room_id,
            "p_expected_revision": expected_revision,
            "p_state": state,
        },
    )
    return result is True or (isinstance(result, dict) and result.get("aapjes_commit_state") is True)


def _public_url(handler, room):
    if PUBLIC_BASE_URL:
        base = PUBLIC_BASE_URL
    else:
        scheme = handler.headers.get("X-Forwarded-Proto", "https").split(",", 1)[0].strip()
        host = handler.headers.get("X-Forwarded-Host", handler.headers.get("Host", "")).split(",", 1)[0].strip()
        if not host:
            raise APIError("Publieke hostnaam ontbreekt", 500)
        base = scheme + "://" + host
    return base + "/?room=" + quote(room, safe="")


def _run_mutation(room_id, initial_state, action):
    loaded = initial_state
    for _ in range(3):
        game = Game(initial_state=loaded["state"])
        expected = loaded["revision"]
        result = action(game)
        if game.s["revision"] == expected:
            return result, game.s
        if save_state(room_id, expected, game.s):
            return result, game.s
        loaded = load_state()
    raise APIError("Gelijktijdige wijziging; probeer opnieuw", 409)


def _source_media_path(path):
    if path in DRINK_IMAGES:
        return path[1:], path.rsplit("/", 1)[-1]
    prefixes = ("/bronmateriaal/instagram/", "/bronmateriaal/minority/", "/bronmateriaal/locaties/", "/bronmateriaal/rebus/")
    prefix = next((item for item in prefixes if path.startswith(item)), None)
    if prefix:
        return path[len("/"):], path[len(prefix):]
    if path.startswith("/uploads/"):
        return "uploads/" + path[len("/uploads/"):], path[len("/uploads/"):]
    return None, None


def _public_game_media_paths(game):
    current = game.s.get("current") or {}
    paths = {player.get("photo") for player in game.s.get("players", [])}
    if current.get("phase") == "results":
        for attempt in (current.get("wheel") or {}).get("attempts", []):
            paths.update(attempt.get("images", []))
    if current.get("phase") in ("preview", "active", "subresults", "results"):
        content = current.get("content") or {}
        paths.update(content.get(field) for field in ("image", "video", "tv_video"))
        paths.update(content.get("images") or [])
        for account in (content.get("first"), content.get("second")):
            if isinstance(account, dict):
                paths.add(account.get("photo"))
        if current.get("phase") == "results":
            paths.add(content.get("caption_image"))
    return paths


def _signed_media_url(key):
    result = _supabase(
        "/storage/v1/object/sign/" + quote(BUCKET, safe="") + "/" + quote(key, safe="/"),
        "POST",
        {"expiresIn": 3600},
    )
    path = result.get("signedURL") or result.get("signedUrl")
    if not path:
        raise APIError("Supabase kon geen veilige media-URL maken", 502)
    return path if path.startswith("http") else SUPABASE_URL + "/storage/v1" + path


class handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if not self.path.startswith("/api/"):
            super().log_message(fmt, *args)

    def _json(self, data, status=200):
        raw = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise APIError("Ongeldige aanvraaggrootte") from exc
        if length > 60_000:
            raise APIError("Aanvraag is te groot")
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            body = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise APIError("Ongeldige JSON-aanvraag") from exc
        if not isinstance(body, dict):
            raise APIError("Ongeldige aanvraag")
        return body

    def _state(self, token=""):
        loaded = load_state()
        game = Game(initial_state=loaded["state"])
        game.tick()
        if game.s["revision"] != loaded["revision"]:
            if save_state(loaded["room_id"], loaded["revision"], game.s):
                loaded = {"room_id": loaded["room_id"], "revision": game.s["revision"], "state": game.s}
            else:
                loaded = load_state()
                game = Game(initial_state=loaded["state"])
        output = game.public_state(token, tick=False)
        output["join_url"] = _public_url(self, output["room"])
        output["room_id"] = loaded["room_id"]
        return loaded, game, output

    def do_GET(self):
        try:
            route = urlparse(self.path)
            query = parse_qs(route.query)
            if route.path in ("/api/config", "/api/config.js"):
                if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
                    raise APIError("Supabase-clientconfiguratie ontbreekt", 503)
                raw = (
                    "window.AAPJES_SUPABASE_URL="
                    + json.dumps(SUPABASE_URL)
                    + ";window.AAPJES_SUPABASE_KEY="
                    + json.dumps(SUPABASE_PUBLISHABLE_KEY)
                    + ";"
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
                return
            token = query.get("token", [""])[0]
            if route.path == "/api/state":
                _, _, state = self._state(token)
                self._json(state)
            elif route.path == "/api/events":
                self.send_error(404, "Gebruik Supabase Realtime")
            elif route.path == "/api/export":
                _, game, _ = self._state(token)
                if not game.is_host(token):
                    raise APIError("Hosttoegang nodig", 403)
                self._json(
                    {
                        "catalog": game.s["catalog"],
                        "schedule": game.s["schedule"],
                        "settings": game.s["settings"],
                        "players": [
                            {"name": p["name"], "photo": p["photo"], "instagram": p["instagram"]}
                            for p in game.s["players"]
                        ],
                    }
                )
            elif route.path == "/api/source-files":
                _, game, _ = self._state(token)
                if not game.is_host(token):
                    raise APIError("Hosttoegang nodig", 403)
                kind = query.get("kind", ["instagram"])[0]
                if kind not in ("instagram", "geo"):
                    raise APIError("Onbekend bronmateriaal")
                prefixes = (
                    ("/bronmateriaal/locaties/", "/uploads/")
                    if kind == "geo"
                    else ("/bronmateriaal/instagram/", "/uploads/")
                )
                urls = set()
                catalog_kind = "geo" if kind == "geo" else "higherlower"
                for item in game.s["catalog"][catalog_kind]:
                    for value in self._strings(item):
                        if value.startswith(prefixes):
                            urls.add(value.split("?", 1)[0])
                self._json(
                    {
                        "files": [
                            {
                                "name": url.rsplit("/", 1)[-1],
                                "type": "video/mp4" if url.lower().endswith(".m4v") else (mimetypes.guess_type(url)[0] or "application/octet-stream"),
                                "url": url + ("&" if "?" in url else "?") + "token=" + quote(token, safe=""),
                            }
                            for url in sorted(urls)
                        ]
                    }
                )
            elif route.path == "/api/qr":
                from qrcode.image.svg import SvgPathImage
                import qrcode
                url = query.get("url", [""])[0]
                if len(url) > 400 or not url.startswith("https://"):
                    raise APIError("Ongeldige QR-link")
                code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
                code.add_data(url)
                code.make(fit=True)
                output = code.make_image(image_factory=SvgPathImage)
                from io import BytesIO
                buffer = BytesIO()
                output.save(buffer)
                raw = buffer.getvalue()
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
            elif route.path == "/api/media":
                path = query.get("path", [""])[0]
                key, relative = _source_media_path(path)
                if not key or ".." in relative.split("/") or "\\" in relative:
                    raise APIError("Ongeldige mediareferentie", 404)
                media_token = query.get("token", [""])[0]
                if path not in DRINK_IMAGES:
                    loaded = load_state()
                    game = Game(initial_state=loaded["state"])
                    current = game.s.get("current") or {}
                    if not game.is_host(media_token) and not game.player(media_token) and path not in _public_game_media_paths(game):
                        raise APIError("Spelertoegang nodig", 403)
                    caption_paths = {item.get("caption_image") for item in game.s["catalog"].get("rebus", []) if item.get("caption_image")}
                    if path in caption_paths and not game.is_host(media_token):
                        if current.get("kind") != "rebus" or current.get("phase") != "results" or current.get("content", {}).get("caption_image") != path:
                            raise APIError("De originele caption verschijnt pas na de uitslag", 403)
                target = _signed_media_url(key)
                self.send_response(302)
                self.send_header("Location", target)
                self.send_header("Cache-Control", "public, max-age=300" if path in DRINK_IMAGES else "private, no-store")
                self.end_headers()
            else:
                self.send_error(404)
        except APIError as exc:
            self._json({"error": str(exc)}, exc.status)
        except (ValueError, KeyError, TypeError) as exc:
            self._json({"error": str(exc)}, 400)
        except Exception:
            self._json({"error": "Onverwachte serverfout"}, 500)

    @staticmethod
    def _strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for child in value.values():
                yield from handler._strings(child)
        elif isinstance(value, list):
            for child in value:
                yield from handler._strings(child)

    def do_POST(self):
        try:
            route = urlparse(self.path)
            body = self._body()
            if route.path == "/api/upload":
                self._upload_url(body)
                return
            loaded = load_state()
            if route.path == "/api/login":
                if not HOST_PIN:
                    raise APIError("Stel HOST_PIN in Vercel in", 503)
                supplied = hashlib.sha256(str(body.get("pin", "")).encode()).hexdigest()
                expected = hashlib.sha256(HOST_PIN.encode()).hexdigest()
                if not secrets.compare_digest(supplied, expected):
                    raise APIError("Onjuiste hostcode", 403)
                self._json({"token": loaded["state"]["host_token"]})
                return
            if route.path == "/api/join":
                player, state = _run_mutation(
                    loaded["room_id"],
                    loaded,
                    lambda game: game.join(
                        str(body.get("room", "")), body.get("name", ""), body.get("token")
                    ),
                )
                self._json({"token": player["token"], "id": player["id"]})
            elif route.path == "/api/submit":
                result, _ = _run_mutation(
                    loaded["room_id"],
                    loaded,
                    lambda game: game.submit(
                        body.get("token"), body.get("round_id"), body.get("value"), body.get("step", 0), body.get("elapsed_ms"), body.get("draft_revision")
                    ),
                )
                self._json(result or {"ok": True})
            elif route.path == "/api/host":
                if not secrets.compare_digest(
                    str(body.get("token", "")), str(loaded["state"].get("host_token", ""))
                ):
                    raise APIError("Hosttoegang nodig", 403)
                _, state = _run_mutation(
                    loaded["room_id"],
                    loaded,
                    lambda game: game.host_action(body.get("action"), body.get("payload", {})),
                )
                self._json({"ok": True, "revision": state["revision"]})
            else:
                self.send_error(404)
        except APIError as exc:
            self._json({"error": str(exc)}, exc.status)
        except (ValueError, KeyError, TypeError) as exc:
            self._json({"error": str(exc)}, 400)
        except Exception:
            self._json({"error": "Onverwachte serverfout"}, 500)

    def _upload_url(self, body):
        loaded = load_state()
        if not secrets.compare_digest(
            str(self.headers.get("X-Game-Token", "")), str(loaded["state"].get("host_token", ""))
        ):
            raise APIError("Hosttoegang nodig", 403)
        mime = str(body.get("content_type", "")).split(";", 1)[0].lower()
        extensions = {
            "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif",
            "video/mp4": ".mp4", "video/webm": ".webm",
        }
        if mime not in extensions:
            raise APIError("Upload een JPG, PNG, WebP, GIF, MP4 of WebM")
        drink_image = body.get("drink_image")
        if drink_image is not None:
            if mime != "image/png" or drink_image not in DRINK_IMAGES:
                raise APIError("Onbekende flesafbeelding")
            key = drink_image[1:]
        else:
            key = "uploads/" + secrets.token_hex(16) + extensions[mime]
        result = _supabase(
            "/storage/v1/object/upload/sign/" + quote(BUCKET, safe="") + "/" + quote(key, safe="/"),
            "POST",
            {"upsert": False},
        )
        self._json(
            {
                "key": key,
                "token": result.get("token"),
                "url": "/" + quote(key, safe="/"),
            }
        )
