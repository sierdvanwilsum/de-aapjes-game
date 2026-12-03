"""Upload missing DE AAPJES source media directly to Supabase via host-signed URLs.

Run with: python3 scripts/restore_media.py
The host PIN is entered interactively and is never written to disk.
"""

import argparse
import getpass
import json
import mimetypes
import re
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
SITE = "https://de-aapjes-game.vercel.app"
BUCKET = "de-aapjes-media"
ALLOWED = ("/bronmateriaal/locaties/", "/bronmateriaal/instagram/", "/bronmateriaal/minority/", "/bronmateriaal/rebus/")


def request(url, method="GET", data=None, headers=None):
    raw = None if data is None else json.dumps(data).encode()
    h = {"Content-Type": "application/json"} if raw else {}
    h.update(headers or {})
    with urlopen(Request(url, data=raw, headers=h, method=method), timeout=180) as response:
        return response.read()


def json_request(path, method="GET", data=None, headers=None):
    return json.loads(request(SITE + path, method, data, headers))


def references(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from references(child)
    elif isinstance(value, list):
        for child in value:
            yield from references(child)
    elif isinstance(value, str) and value.startswith(ALLOWED):
        yield value.split("?", 1)[0]


def upload_references(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from upload_references(child)
    elif isinstance(value, list):
        for child in value:
            yield from upload_references(child)
    elif isinstance(value, str) and value.startswith("/uploads/"):
        yield value.split("?", 1)[0]


def replace_refs(value, replacements):
    if isinstance(value, dict):
        return {key: replace_refs(child, replacements) for key, child in value.items()}
    if isinstance(value, list):
        return [replace_refs(child, replacements) for child in value]
    return replacements.get(value, value)


def main():
    global SITE
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true", help="Test the online catalog media without uploading")
    args = parser.parse_args()
    site = input(f"Vercel-site [{SITE}]: ").strip()
    if site:
        SITE = site.rstrip("/")
    pin = getpass.getpass("Hostcode: ")
    token = json_request("/api/login", "POST", {"pin": pin})["token"]
    del pin
    config = request(SITE + "/api/config.js").decode()
    supabase_url = re.search(r'window\.AAPJES_SUPABASE_URL=("[^"]+")', config)
    publishable_key = re.search(r'window\.AAPJES_SUPABASE_KEY=("[^"]+")', config)
    if not supabase_url or not publishable_key:
        raise RuntimeError("Supabase-clientconfiguratie ontbreekt op Vercel")
    base = json.loads(supabase_url.group(1)).rstrip("/")
    key = json.loads(publishable_key.group(1))
    state = json_request("/api/state?token=" + quote(token))
    if not state.get("host"):
        raise RuntimeError("Hosttoegang ontbreekt")
    catalog = state["admin"]["catalog"]
    paths = sorted(set(references(catalog)))
    if args.verify_only:
        urls = sorted(set(value for items in catalog.values() for value in upload_references(items)))
        failures = []
        for path in urls:
            try:
                with urlopen(Request(SITE + path + "?token=" + quote(token), headers={"Range": "bytes=0-63"}), timeout=30) as response:
                    sample = response.read(64)
                    if not sample:
                        raise RuntimeError("Leeg bestand")
                    if path.lower().endswith(".mp4") and b"ftyp" not in sample:
                        raise RuntimeError("Geen geldig MP4-begin")
            except Exception as error:
                failures.append((path, str(error)))
        print(f"Online gecontroleerd: {len(urls)-len(failures)}/{len(urls)} bestanden")
        for path, error in failures:
            print(f"FOUT {path}: {error}")
        return
    # Detect a previously uploaded video attached to the wrong location.
    old_refs = {}
    source_rows = json.loads((ROOT / "bronmateriaal/locaties/koppelingen.json").read_text())
    expected_by_title = {row["beschrijving"]: row["video"] for row in source_rows}
    for item in catalog.get("geo", []):
        expected = expected_by_title.get(item.get("title"))
        current = item.get("video", "")
        if not expected or not current.startswith("/uploads/"):
            continue
        source = ROOT / expected.lstrip("/")
        if not source.is_file():
            continue
        with urlopen(Request(SITE + current + "?token=" + quote(token), headers={"Range": "bytes=0-0"}), timeout=30) as response:
            content_range = response.headers.get("Content-Range", "")
            remote_size = int(content_range.rsplit("/", 1)[-1]) if "/" in content_range else int(response.headers.get("Content-Length", 0))
        if remote_size and remote_size != source.stat().st_size:
            print(f"Verkeerde videokoppeling ontdekt: {item['title']} ({remote_size} i.p.v. {source.stat().st_size} bytes)")
            paths.append(expected)
            old_refs[expected] = current
    paths = sorted(set(paths))
    replacements = {}
    uploaded = 0
    print(f"{len(paths)} bronbestanden gevonden in de online catalogus")
    for path in paths:
        source = ROOT / path.lstrip("/")
        if not source.is_file():
            print(f"ONTBREEKT lokaal: {path}")
            continue
        mime = "video/mp4" if source.suffix.lower() in (".m4v", ".mp4") else mimetypes.guess_type(source.name)[0]
        if mime not in ("image/jpeg", "image/png", "image/webp", "image/gif", "video/mp4", "video/webm"):
            print(f"Niet ondersteund: {path}")
            continue
        if source.stat().st_size > 50 * 1024 * 1024:
            print(f"Te groot voor Storage: {path}")
            continue
        signed = json_request("/api/upload", "POST", {"name": source.name, "content_type": mime}, {"X-Game-Token": token})
        upload_url = f"{base}/storage/v1/object/upload/sign/{BUCKET}/{quote(signed['key'], safe='/')}?token={quote(signed['token'])}"
        with source.open("rb") as file:
            data = file.read()
        with urlopen(Request(upload_url, data=data, method="PUT", headers={"apikey": key, "Content-Type": mime}), timeout=180) as response:
            response.read()
        replacements[path] = signed["url"]
        uploaded += 1
        if path in old_refs:
            replacements[old_refs[path]] = signed["url"]
        print(f"Geüpload: {source.name} ({source.stat().st_size // 1024} KiB)")
    for kind, items in catalog.items():
        for index, item in enumerate(items):
            updated = replace_refs(item, replacements)
            if updated != item:
                json_request("/api/host", "POST", {"token": token, "action": "catalog", "payload": {"kind": kind, "index": index, "item": updated}})
    print(f"{uploaded}/{len(paths)} bestanden geüpload en online catalogus bijgewerkt")


if __name__ == "__main__":
    main()
