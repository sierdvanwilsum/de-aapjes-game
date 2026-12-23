"""Server-authoritative rules and persistent game state."""
import copy
import json
import math
import random
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

from data import CATALOG, DEFAULT_TIMERS, INSTAGRAM_ACCOUNTS, KINDS, TEST_NAMES, amsterdam_today, merge_personal_geo, replace_recap_geo, schedule
from data import START_SIPS, MEMORY_VIEW, MEMORY_ANSWER, INSTAGRAM_SECONDS, WHEEL_OPTIONS, FORTUNE_OPTIONS, SINGALONG_TEXT, SHOT_OPTIONS, DRINKS, MYSTERY_OPTIONS, MEMORY_LAST, removed_memory_word, updated_memory_items
from series import GEO_TIMEOUT_KM, SERIES_KINDS, higherlower_sequence, memory_results, rank_values

def now():
    return time.time()

def normalized(value):
    plain = unicodedata.normalize("NFKD", str(value).casefold())
    return "".join(c for c in plain if c.isalnum() and not unicodedata.combining(c))

def normalized_rebus(value):
    """Ignore case, whitespace and hashtags; preserve every letter's spelling."""
    return "".join(c for c in str(value).casefold() if not c.isspace() and c != "#")

def haversine(lat1, lon1, lat2, lon2):
    r1, r2 = math.radians(float(lat1)), math.radians(float(lat2))
    dr = r2 - r1
    dl = math.radians(float(lon2) - float(lon1))
    a = math.sin(dr / 2) ** 2 + math.cos(r1) * math.cos(r2) * math.sin(dl / 2) ** 2
    return 6371.0088 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def settle_auction(players, bids, loser_id):
    """Returns a new player list; only non-losers pay their own valid bid."""
    result = copy.deepcopy(players)
    ids = {p["id"] for p in result}
    if loser_id not in ids or set(bids) != ids:
        raise ValueError("Onvolledige veiling")
    for player in result:
        bid = bids[player["id"]]
        if type(bid) is not int or not 0 <= bid <= max(0, player["budget"]):
            raise ValueError("Ongeldig bod")
    winner_ids = auction_winner_ids(bids, loser_id)
    for player in result:
        bid = bids[player["id"]]
        player["stats"]["bid_total"] = player["stats"].get("bid_total", 0) + bid
        if player["id"] == loser_id:
            player["stats"]["auctions"] += 1
        else:
            player["budget"] -= bid
            player["stats"]["spent"] += bid
            if player["id"] in winner_ids:
                player["stats"]["auction_wins"] = player["stats"].get("auction_wins", 0) + 1
    return result

def auction_winner_ids(bids, assigned_id):
    """The cheapest successful escape wins the tactical auction."""
    paid = {pid: bid for pid, bid in bids.items() if pid != assigned_id}
    return {pid for pid, bid in paid.items() if bid == min(paid.values())} if paid else set()

def position_points(values, score_config, reverse=True):
    """Shared ranks receive the average of occupied places."""
    return rank_values(values, score_config, reverse)

def timed_positions(values, times_ms, reverse=True):
    """Unique final places: performance, then measured response time."""
    def key(pid):
        value = values[pid]
        if value is None:
            return (1, float(times_ms.get(pid, float("inf"))), pid)
        parts = value if isinstance(value, tuple) else (value,)
        return (0, *( -float(part) if reverse else float(part) for part in parts), float(times_ms.get(pid, float("inf"))), pid)
    ordered = sorted(values, key=key)
    return {pid: {"rank": index + 1} for index, pid in enumerate(ordered)}

SIP_REWARDS = (8, 6, 5, 4, 3, 2, 1, 1, 0, 0)

def default_state():
    return {"room": "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(5)),
            "players": [], "host_token": secrets.token_urlsafe(32), "catalog": copy.deepcopy(CATALOG),
            "schedule": schedule(), "cursor": 0, "counts": {k: 0 for k in KINDS}, "current": None,
            "history": [], "settings": {"budget": START_SIPS, "wheel": WHEEL_OPTIONS[:], "drinks": copy.deepcopy(DRINKS), "points": [10, 7, 5, 3, 1, 0],
                                      "timers": DEFAULT_TIMERS.copy(), "series_rounds": {"geo": 7, "minority": 6},
                                      "sound": True},
            "awards_stage": -1, "revision": 0, "schema_version": 19,
            "drink_stock": {},
            "session_id": secrets.token_urlsafe(16), "mode": "test"}

DOOM_REPLACEMENTS = {"vrijstelling": "-2 biedslokken", "mystery smaakchallenge": "-1 biedslok"}
WHEEL_BUDGET_DELTAS = {"add1": 1, "add2": 2, "lose1": -1, "lose2": -2, "lose3": -3}
DOOM_CATALOG_LABELS = {
    "la trappe dubbel", "jägermeister", "stëlz", "salmari", "kersenmix", "zure citroenchallenge", "alcoholvrije mysterymix",
    *(drink["name"].casefold() for drink in DRINKS),
}
DOOM_FIXED_LABELS = {
    "adje schoen", "nog een keer draaien", "vrijstelling", "mystery smaakchallenge",
    *(f"{amount} bied{unit}" for amount in (1, 2, 3) for unit in ("slok", "slokken")),
    *(option[0].casefold() for option in SHOT_OPTIONS),
}


def doom_catalog_options(options):
    extra = [option for option in options
             if re.sub(r"^[^\w]+", "", option.strip()).casefold() not in DOOM_CATALOG_LABELS | DOOM_FIXED_LABELS]
    return [*WHEEL_OPTIONS, *dict.fromkeys(extra)]

def updated_doom_options(options):
    return [DOOM_REPLACEMENTS.get(re.sub(r"^[^\w]+", "", option.strip()).casefold(), option)
            for option in options]


def migrate_state(state):
    """Keep old scores/history while updating only future content and schedule."""
    version = state.get("schema_version", 1)
    if version >= 19:
        return False
    if version == 18:
        state["settings"]["drinks"] = copy.deepcopy(DRINKS)
        state["schema_version"] = 19
        return True
    if version == 17:
        state["settings"]["drinks"] = copy.deepcopy(DRINKS)
        for drink in DRINKS:
            if drink["id"].startswith("la-trappe-"):
                stock = state["drink_stock"].get(drink["id"], {})
                state["drink_stock"][drink["id"]] = {
                    "selected": stock.get("selected", 0), "remaining": drink["stock"],
                }
        state["schema_version"] = 18
        return migrate_state(state)
    if version == 16:
        wheel = (state.get("current") or {}).get("wheel")
        if wheel:
            wheel.pop("automatic", None)
            wheel.pop("auto_at", None)
            if wheel.pop("fortune_first", False):
                if not wheel["attempts"] and not wheel["done"]:
                    wheel["players"] = [*wheel["players"][1:], wheel["players"][0]]
                    wheel["fortune_index"] = len(wheel["players"]) - 1
                else:
                    wheel["fortune_index"] = 0
        state["schema_version"] = 17
        return migrate_state(state)
    if version == 15:
        for item in state["catalog"].get("memory", []):
            item["items"] = updated_memory_items(item.get("items", []))
        current = state.get("current") or {}
        if current.get("kind") == "memory":
            content = current["content"]
            if current["phase"] in ("intro", "countdown"):
                content["items"] = updated_memory_items(content.get("items", []))
            else:
                content["items"] = [word for word in content.get("items", []) if not removed_memory_word(word)]
        for item in [*state["catalog"].get("auction", []), current.get("content", {})]:
            if item.get("singalong"):
                item["text"] = SINGALONG_TEXT
        state["schema_version"] = 16
        return migrate_state(state)
    if version == 14:
        state["settings"]["budget"] = START_SIPS
        state["schema_version"] = 15
        return migrate_state(state)
    if version == 13:
        settings = state["settings"]
        settings["wheel"] = doom_catalog_options(settings.get("wheel", []))
        wheel = (state.get("current") or {}).get("wheel")
        if wheel and not wheel["done"]:
            wheel["options"] = doom_catalog_options(wheel["options"])
        if wheel and wheel.get("mystery"):
            for attempt in wheel["attempts"]:
                attempt["labels"] = [
                    "Adje Schoen" if label.startswith("Adje Schoen ·") else label
                    for label in attempt["labels"]
                ]
                if attempt["outcome"].startswith("Adje Schoen ·"):
                    attempt["outcome"] = "Adje Schoen"
        state["schema_version"] = 14
        return migrate_state(state)
    if version == 12:
        state["settings"]["drinks"] = copy.deepcopy(DRINKS)
        state["drink_stock"] = {}
        state["schema_version"] = 13
        return migrate_state(state)
    if version == 11:
        catalog = state["catalog"]["auction"]
        if not any(item.get("mystery_wheel") for item in catalog):
            catalog.insert(2, copy.deepcopy(CATALOG["auction"][2]))
            if state["counts"]["auction"] >= 3:
                state["counts"]["auction"] += 1
        old_order = schedule()
        old_order.pop(10)
        if state["schedule"] == old_order and state["cursor"] <= 8:
            state["schedule"] = schedule()
        state["settings"].setdefault("drinks", copy.deepcopy(DRINKS))
        state["schema_version"] = 12
        return migrate_state(state)
    if version == 10:
        settings = state["settings"]
        settings["wheel"] = updated_doom_options(settings.get("wheel", WHEEL_OPTIONS))
        wheel = (state.get("current") or {}).get("wheel")
        if wheel and not wheel["done"]:
            wheel["options"] = updated_doom_options(wheel["options"])
        state["schema_version"] = 11
        return migrate_state(state)
    if version == 9:
        current = state.get("current") or {}
        if current.get("phase") == "intro":
            current.pop("auto_intro", None)
            current["ends_at"] = None
        for item in [*state["catalog"].get("auction", []), current.get("content", {})]:
            if item.get("singalong"):
                item["text"] = SINGALONG_TEXT
        state["schema_version"] = 10
        return migrate_state(state)
    if version == 8:
        state["catalog"]["auction"] = copy.deepcopy(CATALOG["auction"])
        state["settings"]["budget"] = START_SIPS
        state["settings"].setdefault("wheel", WHEEL_OPTIONS[:])
        past = state["schedule"][:state["cursor"]]
        remaining = schedule()
        for kind in past:
            if kind in remaining:
                remaining.remove(kind)
        state["schedule"] = past + remaining
        state["schema_version"] = 9
        return migrate_state(state)
    if version == 7:
        catalog = state.setdefault("catalog", {})
        catalog["geo"] = replace_recap_geo(catalog.get("geo", []))
        current = state.get("current") or {}
        if current.get("kind") == "geo" and current.get("step_index", 0) <= 5 and len(current.get("series_items", [])) > 5:
            current["series_items"] = replace_recap_geo(current["series_items"])
            if current.get("step_index") == 5 and current.get("phase") in ("intro", "preview", "countdown"):
                current["content"] = copy.deepcopy(current["series_items"][5])
        state["schema_version"] = 8
        return True
    if version == 6:
        for item in state.get("catalog", {}).get("auction", []):
            item.pop("alternative", None)
        current = state.get("current") or {}
        if current.get("kind") == "auction":
            current.get("content", {}).pop("alternative", None)
        for round_ in state.get("history", []):
            if round_.get("kind") == "auction":
                round_.get("content", {}).pop("alternative", None)
        state["schema_version"] = 7
        return True
    if version == 5:
        for player in state.get("players", []):
            player["score"] = player.get("stats", {}).get("sips_earned", 0)
        state["schema_version"] = 6
        return True
    if version == 4:
        state.setdefault("catalog", {})["auction"] = copy.deepcopy(CATALOG["auction"])
        state["schema_version"] = 5
        return migrate_state(state)
    if version == 3:
        state["settings"]["budget"] = 20
        past = state["schedule"][:state["cursor"]]
        future = schedule()
        for kind in past:
            if kind in future:
                future.remove(kind)
        already_scheduled = Counter(past)
        completed = Counter(item.get("kind") for item in state.get("history", []))
        for kind, count in completed.items():
            for _ in range(max(0, count - already_scheduled[kind])):
                if kind in future:
                    future.remove(kind)
        current = state.get("current") or {}
        if current and current.get("phase") not in ("results", "subresults") and not any(item.get("id") == current.get("id") for item in state.get("history", [])):
            kind = current.get("kind")
            if completed[kind] >= already_scheduled[kind] and kind in future:
                future.remove(kind)
        state["schedule"] = past + future
        for player in state.get("players", []):
            player.setdefault("stats", {}).setdefault("sips_earned", 0)
            pid = player.get("id")
            player["stats"].setdefault("bid_total", sum(item.get("results", {}).get("bids", {}).get(pid, 0) for item in state.get("history", []) if item.get("kind") == "auction"))
            player["stats"].setdefault("auction_wins", sum(pid in auction_winner_ids(item.get("results", {}).get("bids", {}), item.get("results", {}).get("loser")) for item in state.get("history", []) if item.get("kind") == "auction"))
        state["schema_version"] = 4
        return migrate_state(state)
    if version == 2:
        state.setdefault("session_id", secrets.token_urlsafe(16))
        state["schema_version"] = 3
        return migrate_state(state)
    settings = state.setdefault("settings", {})
    settings.setdefault("series_rounds", {"geo": 8, "minority": 6})
    settings["series_rounds"]["minority"] = 6
    settings.setdefault("timers", {})["perfect20"] = 35
    settings["timers"]["memory"] = 80
    catalog = state.setdefault("catalog", copy.deepcopy(CATALOG))
    old_accounts = catalog.get("higherlower", [])
    if old_accounts and "first" in old_accounts[0]:
        # The shipped pair examples were fictional. Replace them with transcribed
        # screenshots; retain genuinely edited pairs as additional accounts.
        accounts = copy.deepcopy(INSTAGRAM_ACCOUNTS)
        shipped_names = {"Sem", "Milan", "Bram", "Jurre", "Daan", "Niek", "Cas", "Timo", "Luuk"}
        for pair in old_accounts:
            for side in ("first", "second"):
                person = pair.get(side, {})
                if person.get("name") not in shipped_names and person.get("name"):
                    if not any(a.get("name") == person["name"] for a in accounts):
                        accounts.append({"username": "", "name": person["name"],
                                         "followers": person.get("followers", 0), "following": 0,
                                         "posts": 0, "photo": person.get("photo", ""), "source_image": ""})
        catalog["higherlower"] = accounts
    for kind, field in (("minority", "question"), ("geo", "location")):
        existing = {item.get(field) for item in catalog.get(kind, [])}
        for item in CATALOG[kind]:
            if item.get(field) not in existing:
                catalog.setdefault(kind, []).append(copy.deepcopy(item))
    catalog["geo"] = merge_personal_geo(catalog.get("geo", []))
    past, future = state["schedule"][:state["cursor"]], state["schedule"][state["cursor"]:]
    seen = set()
    new_future = []
    for kind in future:
        if kind in SERIES_KINDS:
            if kind in seen:
                continue
            seen.add(kind)
        new_future.append(kind)
    state["schedule"] = past + new_future
    for p in state.get("players", []):
        p["stats"].setdefault("geo_total", None)
        p["stats"].setdefault("geo_rounds", [])
        p["stats"].setdefault("higherlower_best_streak", 0)
    state["schema_version"] = 3
    state.setdefault("session_id", secrets.token_urlsafe(16))
    return migrate_state(state)

def validate_content(kind, item):
    if kind not in KINDS or not isinstance(item, dict):
        raise ValueError("Ongeldig speltype of content")
    def text_field(key):
        if not str(item.get(key, "")).strip():
            raise ValueError(f"Vul {key} in")
    for field in ("bonus_points_first", "bonus_points_second", "bonus_points_third"):
        value = item.get(field, 0) or 0
        if not math.isfinite(float(value)) or not 0 <= float(value) <= 1000:
            raise ValueError("Gebruik 0 tot 1000 virtuele bonuspunten")
    if kind == "auction":
        text_field("text")
    elif kind == "rebus":
        if not item.get("image") and not item.get("clue"):
            raise ValueError("Rebus heeft een afbeelding of tekst nodig")
        if not isinstance(item.get("answers"), list) or not item["answers"]:
            raise ValueError("Vul minstens één rebusantwoord in")
    elif kind == "higherlower":
        if not str(item.get("name") or item.get("username") or "").strip():
            raise ValueError("Vul een naam of Instagram-gebruikersnaam in")
        if int(item.get("followers", -1)) < 0:
            raise ValueError("Vul het aantal volgers in")
    elif kind == "memory":
        if not (item.get("items") or item.get("cards")):
            raise ValueError("Voeg voorwerpen of afbeeldingen toe")
    elif kind == "closest":
        text_field("question")
        if not math.isfinite(float(item.get("answer", float("nan")))):
            raise ValueError("Ongeldig juiste antwoord")
        if item.get("date_origin"):
            try:
                date.fromisoformat(item["date_origin"])
            except (TypeError, ValueError):
                raise ValueError("Gebruik JJJJ-MM-DD voor de oprichtingsdatum")
    elif kind == "minority":
        text_field("question")
        if not isinstance(item.get("options"), list) or len(item["options"]) != 2 or not all(item["options"]):
            raise ValueError("Precies twee antwoordopties nodig")
        if "images" in item and (not isinstance(item["images"], list) or len(item["images"]) != 2):
            raise ValueError("Voeg twee afbeeldingen toe")
    elif kind == "geo":
        if not any(item.get(field) for field in ("image", "video", "tv_video", "local_file")):
            raise ValueError("Voeg een foto, video of lokale bestandsnaam van de locatie toe")
        if "tv_video" in item and not isinstance(item["tv_video"], str):
            raise ValueError("Ongeldige tv-video")
        lat, lng = float(item.get("lat", 999)), float(item.get("lng", 999))
        if not -90 <= lat <= 90 or not -180 <= lng <= 180:
            raise ValueError("Zet de juiste pin op de kaart")
    return item

def new_player(name, budget, bot=False, claimable=False):
    return {"id": secrets.token_hex(6), "token": secrets.token_urlsafe(24), "name": name[:30],
            "photo": "", "instagram": {"followers": 0, "following": 0, "posts": 0},
            "budget": budget, "score": 0, "bot": bot, "claimable": claimable,
            "stats": {"wins": 0, "losses": 0, "auctions": 0, "spent": 0, "sips_earned": 0, "auction_wins": 0, "bid_total": 0,
                      "positions": [], "reaction_best": None, "geo_best": None, "memory_best": 0,
                      "higherlower_correct": 0, "higherlower_best_streak": 0,
                      "geo_total": None, "geo_rounds": []}}

class Game:
    def __init__(self, path=None, initial_state=None):
        self.lock = threading.RLock()
        self.condition = threading.Condition(self.lock)
        self.db = Path(path) if path is not None else None
        if self.db is not None:
            self.db.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(str(self.db)) as con:
                con.execute("CREATE TABLE IF NOT EXISTS game (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                row = con.execute("SELECT value FROM game WHERE key='state'").fetchone()
                self.s = json.loads(row[0]) if row else default_state()
                if not row or migrate_state(self.s):
                    self._save()
        else:
            self.s = copy.deepcopy(initial_state) if initial_state is not None else default_state()
            if migrate_state(self.s):
                self._save()

    def _save(self):
        with self.condition:
            self.s["revision"] += 1
            if self.db is not None:
                with sqlite3.connect(str(self.db)) as con:
                    con.execute("REPLACE INTO game VALUES ('state', ?)", (json.dumps(self.s, ensure_ascii=False),))
            self.condition.notify_all()

    def is_host(self, token):
        return bool(token) and secrets.compare_digest(token, self.s["host_token"])

    def player(self, token):
        return next((p for p in self.s["players"] if token and secrets.compare_digest(token, p["token"])), None)

    def join(self, room, name, token=None):
        with self.lock:
            if room.upper() != self.s["room"]:
                raise ValueError("Roomcode bestaat niet")
            existing = self.player(token)
            if existing:
                return existing
            if self.s["current"] and self.s["current"]["phase"] not in ("results", "awards"):
                raise ValueError("Wacht tot de huidige ronde is afgelopen")
            name = re.sub(r"\s+", " ", str(name).strip())[:30]
            if not name:
                raise ValueError("Vul je naam in")
            reserved = next((p for p in self.s["players"] if p.get("claimable") and normalized(p["name"]) == normalized(name)), None)
            if reserved:
                reserved["token"] = secrets.token_urlsafe(24)
                reserved["claimable"] = False
                self._save()
                return reserved
            if len(self.s["players"]) >= 10:
                raise ValueError("De kamer is vol")
            if any(normalized(p["name"]) == normalized(name) for p in self.s["players"]):
                raise ValueError("Deze naam is al bezet")
            p = new_player(name, self.s["settings"]["budget"])
            self.s["players"].append(p)
            self._save()
            return p

    def _active_players(self):
        return self.s["players"]

    def start_round(self, kind=None, replay=False):
        with self.lock:
            if self.s["current"] and self.s["current"]["phase"] not in ("results", "awards"):
                raise ValueError("Ronde is nog bezig")
            if (self.s["current"] or {}).get("wheel", {}).get("open"):
                raise ValueError("Rond eerst het radmoment af")
            if len(self.s["players"]) < 2:
                raise ValueError("Minimaal twee spelers nodig")
            if any(p.get("claimable") for p in self.s["players"]):
                raise ValueError("Laat alle vooraf toegevoegde spelers eerst deelnemen of verwijder hun plek")
            if replay and self.s["current"]:
                previous = self.s["current"]
                if {p["id"] for p in self.s["players"]} != {p["id"] for p in previous["before_players"]}:
                    raise ValueError("Opnieuw spelen kan alleen met dezelfde spelers")
                if self.s["history"] and self.s["history"][-1]["id"] == previous["id"]:
                    self.s["history"].pop()
                self.s["players"] = copy.deepcopy(previous["before_players"])
                kind = previous["kind"]
                series_items = copy.deepcopy(previous.get("series_items", []))
                content = copy.deepcopy(series_items[0] if series_items else previous["content"])
                for pid in previous.get("exempt", []):
                    next(p for p in self.s["players"] if p["id"] == pid)["joker"] = True
            else:
                kind = kind or (self.s["schedule"][self.s["cursor"]] if self.s["cursor"] < len(self.s["schedule"]) else None)
                if kind not in KINDS:
                    raise ValueError("Geen ronde meer in het schema")
                options = self.s["catalog"].get(kind, [])
                if not options:
                    raise ValueError("Voeg eerst content voor dit spel toe")
                if kind == "higherlower":
                    for account in options:
                        validate_content(kind, account)
                    series_items = higherlower_sequence(options)
                    self.s["counts"][kind] += 1
                elif kind in ("minority", "geo", "closest"):
                    total = len(options) if kind == "closest" else int(self.s["settings"]["series_rounds"][kind])
                    available = ([item for item in options if item.get("enabled", True) and not item.get("needs_pin") and not item.get("needs_match")]
                                 if kind == "geo" else options)
                    if len(available) < total:
                        raise ValueError(f"Voeg minstens {total} verschillende {kind}-rondes toe")
                    offset = self.s["counts"][kind] % len(available) if kind == "minority" else 0
                    series_items = [copy.deepcopy(available[(offset + i) % len(available)]) for i in range(total)]
                    for item in series_items:
                        validate_content(kind, item)
                    self.s["counts"][kind] += total
                else:
                    series_items = []
                    content = copy.deepcopy(options[self.s["counts"][kind] % len(options)])
                    validate_content(kind, content)
                    self.s["counts"][kind] += 1
                if series_items:
                    reward_fields = ("reward_first", "reward_second", "reward_third", "penalty_last", "other_consequences",
                                     "bonus_points_first", "bonus_points_second", "bonus_points_third")
                    reward_settings = {field: options[0][field] for field in reward_fields if options[0].get(field)}
                    for item in series_items:
                        item.update(reward_settings)
                    content = copy.deepcopy(series_items[0])
                if self.s["cursor"] < len(self.s["schedule"]) and kind == self.s["schedule"][self.s["cursor"]]:
                    self.s["cursor"] += 1
            if kind == "auction" and self.s["counts"]["auction"] == 1 and not replay:
                auction_intro = True
            else:
                auction_intro = False
            if kind == "memory":
                items = [word for word in content.get("items", []) if not removed_memory_word(word)]
                final = [word for word in items if normalized(word) == normalized(MEMORY_LAST)]
                content["items"] = [word for word in items if normalized(word) != normalized(MEMORY_LAST)]
                random.shuffle(content["items"])
                content["items"].extend(final)
            if kind == "closest":
                for item in series_items:
                    if item.get("date_origin"):
                        item["answer"] = (amsterdam_today() - date.fromisoformat(item["date_origin"])).days
                content = copy.deepcopy(series_items[0])
            self.s["current"] = {"id": secrets.token_hex(6), "kind": kind, "number": len(self.s["history"]) + 1,
                                 "auction_number": self.s["counts"]["auction"] if kind == "auction" else None,
                                 "content": content, "phase": "auction_rules" if auction_intro else "intro", "started_at": None, "ends_at": None,
                                 "submissions": {}, "results": None, "paused_remaining": None,
                                 "go_at": None, "tie_ids": [], "duel": {}, "reveal_at": None,
                                 "before_players": copy.deepcopy(self.s["players"]),
                                 "step_index": 0, "series_total": len(series_items) if series_items else 1,
                                 "series_items": series_items, "rounds": [], "aggregate": {}, "attempts": {},
                                 "answer_times": {}, "total_answer_ms": {p["id"]: 0.0 for p in self.s["players"]}}
            if series_items:
                for p in self.s["players"]:
                    self.s["current"]["aggregate"][p["id"]] = (
                        {"streak": 0, "best_streak": 0, "correct": 0, "wrong": 0, "answers": []}
                        if kind == "higherlower" else {"points": 0, "answers": []}
                        if kind == "minority" else {"points": 0, "answers": []}
                        if kind == "closest" else {"total_km": 0.0, "distances": []})
            self._save()

    def advance(self):
        with self.lock:
            c = self.s["current"]
            if not c:
                self.start_round()
                return
            if c["phase"] == "auction_rules":
                c["phase"] = "intro"
            elif c["phase"] == "intro":
                if c["kind"] == "geo":
                    c["phase"] = "preview"
                    c["ends_at"] = None
                elif c["kind"] == "reaction":
                    self._activate(c)
                else:
                    c["phase"] = "countdown"
                    c["ends_at"] = now() + 3
            elif c["phase"] == "preview" and c["kind"] == "geo":
                if c["step_index"]:
                    self._activate(c)
                else:
                    c["phase"] = "countdown"
                    c["ends_at"] = now() + 3
            elif c["phase"] == "countdown":
                self._activate(c)
            elif c["phase"] == "active":
                if c["kind"] == "higherlower":
                    raise ValueError("De Instagramreeks loopt automatisch")
                if c["kind"] == "rebus":
                    if now() < c["ends_at"] and len(c["submissions"]) < len(self.s["players"]):
                        raise ValueError("Wacht tot iedereen de rebus heeft opgelost of de tijd voorbij is")
                    c["phase"] = "reveal_pending"
                    c["ends_at"] = None
                else:
                    self._finalize(c)
            elif c["phase"] == "reveal_pending" and c["kind"] == "rebus":
                c["phase"] = "active"
                self._finalize(c)
            elif c["phase"] == "subresults":
                if c["step_index"] + 1 >= c["series_total"]:
                    self._finish_series(c)
                else:
                    c["step_index"] += 1
                    c["content"] = copy.deepcopy(c["series_items"][c["step_index"]])
                    c["phase"] = "intro"
                    c["started_at"] = c["ends_at"] = c["reveal_at"] = None
                    c["submissions"] = {}
                    c["answer_times"] = {}
                    c["results"] = None
                    c["content"].pop("mystery_wheel", None)
                    c.pop("auto_intro", None)
                    if c["kind"] == "geo":
                        c["phase"] = "preview"
                    elif c["kind"] in ("minority", "closest", "higherlower"):
                        self._activate(c)
            elif c["phase"] == "tie_reveal":
                c["phase"] = "tie_prepare"
                c["prepare_until"] = now() + 8
            elif c["phase"] == "tie_prepare":
                if now() < c["prepare_until"]:
                    raise ValueError("Geef spelers minstens acht seconden voorbereiding")
                c["phase"] = "tie_duel"
                c["go_at"] = now() + random.uniform(10, 20)
                c["ends_at"] = c["go_at"] + 7
            elif c["phase"] == "tie_duel":
                self._finish_auction(c)
            elif c["phase"] == "results":
                self.start_round()
                return
            self._save()

    def _activate(self, c):
        c["phase"] = "active"
        # A shared lead-in lets phones start their local stopwatches together.
        c["started_at"] = now() + (1.5 if c["kind"] == "perfect20" else 0)
        duration = 35 if c["kind"] == "perfect20" else MEMORY_VIEW + MEMORY_ANSWER if c["kind"] == "memory" else 300 if c["kind"] == "rebus" else self.s["settings"]["timers"].get(c["kind"], 30)
        if c["kind"] == "reaction":
            duration = max(20, duration)
        c["ends_at"] = c["started_at"] + duration
        if c["kind"] == "reaction":
            c["go_at"] = c["started_at"] + random.uniform(10, 20)
            c["ends_at"] = max(c["ends_at"], c["go_at"] + 7)
        if c["kind"] == "memory":
            c["memory_view"] = MEMORY_VIEW
        if c["kind"] == "higherlower":
            c["ends_at"] = c["started_at"] + INSTAGRAM_SECONDS

    def _higherlower_answer(self, c, player_id, guess, elapsed_ms=None):
        progress = c["individual"][player_id]
        if progress["done"] or progress["reveal_until"] is not None:
            raise ValueError("Wacht op de volgende vraag")
        item = c["series_items"][progress["step"]]
        actual = "higher" if int(item["second"]["followers"]) > int(item["first"]["followers"]) else "lower"
        correct = guess == actual
        tally = c["aggregate"][player_id]
        measured = min(10000.0, max(0.0, float(elapsed_ms))) if elapsed_ms is not None else min(10000.0, max(0.0, (now() - progress["started_at"]) * 1000))
        tally["total_answer_ms"] = tally.get("total_answer_ms", 0.0) + measured
        tally["current_streak_ms"] = tally.get("current_streak_ms", 0.0) + measured if correct else 0.0
        tally["streak"] = tally["streak"] + 1 if correct else 0
        if tally["streak"] > tally["best_streak"] or (tally["streak"] == tally["best_streak"] and tally["streak"] > 0 and tally["current_streak_ms"] < tally.get("best_streak_ms", float("inf"))):
            tally["best_streak_ms"] = tally["current_streak_ms"]
        tally["best_streak"] = max(tally["best_streak"], tally["streak"])
        tally["correct" if correct else "wrong"] += 1
        tally["answers"].append({"guess": guess, "correct": correct, "elapsed_ms": round(measured, 3), "streak": tally["streak"],
                                  "best_streak": tally["best_streak"],
                                  "target": item["second"].get("name") or item["second"].get("username")})
        progress["reveal"] = {"correct": correct, "guess": guess, "followers": item["second"]["followers"],
                              "streak": tally["streak"], "best_streak": tally["best_streak"]}
        progress["reveal_until"] = now() + 1.5

    def _tick_higherlower(self, c):
        changed = False
        for p in self.s["players"]:
            progress = c["individual"][p["id"]]
            if progress["done"]:
                continue
            if progress["reveal_until"] is not None:
                if now() >= progress["reveal_until"]:
                    if progress["step"] + 1 == len(c["series_items"]):
                        progress["done"] = True
                        c["submissions"][p["id"]] = True
                    else:
                        progress["step"] += 1
                        progress["started_at"] = now()
                    progress["reveal_until"] = None
                    progress["reveal"] = None
                    changed = True
            elif now() >= progress["started_at"] + 10:
                self._higherlower_answer(c, p["id"], None)
                changed = True
            elif p["bot"] and self.s.get("mode", "test") == "test" and now() >= progress["started_at"] + 1:
                self._higherlower_answer(c, p["id"], self._bot_answer(c, p))
                changed = True
        if all(progress["done"] for progress in c["individual"].values()):
            c["rounds"] = [{"content": copy.deepcopy(item),
                            "detail": {pid: copy.deepcopy(c["aggregate"][pid]["answers"][index])
                                       for pid in c["individual"]}}
                           for index, item in enumerate(c["series_items"])]
            self._finish_series(c)
            changed = True
        return changed

    def tick(self):
        with self.lock:
            c = self.s["current"]
            if not c or c["phase"] == "paused":
                return
            changed = False
            if c["phase"] == "countdown" and now() >= c["ends_at"]:
                self._activate(c)
                changed = True
            elif c["phase"] == "results":
                changed = self._reveal_wheel_reward(c)
            elif c["phase"] == "active" and c["kind"] == "higherlower" and c.get("individual"):
                changed = self._tick_higherlower(c)
            elif c["phase"] == "subresults" and c["kind"] == "higherlower" and now() >= c["reveal_at"] + 4:
                self.advance()
                return
            elif c["phase"] == "active":
                if c["kind"] == "memory" and not c.get("memory_hidden") and now() >= c["started_at"] + c.get("memory_view", 20):
                    c["memory_hidden"] = True
                    changed = True
                # Bots make a solo test run possible without faking a human response.
                bot_delay = 21 if c["kind"] == "perfect20" else MEMORY_VIEW + 5 if c["kind"] == "memory" else 4
                if c["kind"] == "reaction":
                    bot_delay = c["go_at"] - c["started_at"] + 0.6
                if now() >= c["started_at"] + bot_delay:
                    for p in self.s["players"]:
                        if p["bot"] and p["id"] not in c["submissions"] and p["id"] not in c.get("exempt", []):
                            c["submissions"][p["id"]] = self._bot_answer(c, p)
                            changed = True
                all_done = self._all_submitted(c)
                reaction_ready = c["kind"] != "reaction" or now() >= max(c["started_at"] + 20, c["go_at"] + 3)
                if now() >= c["ends_at"] or (all_done and reaction_ready):
                    if c["kind"] == "rebus":
                        c["phase"] = "reveal_pending"
                        c["ends_at"] = None
                    else:
                        self._finalize(c)
                    changed = True
            elif c["phase"] == "tie_duel":
                if now() >= c["go_at"] + 0.6:
                    for p in self.s["players"]:
                        if p["bot"] and p["id"] in c["tie_ids"] and p["id"] not in c["duel"]:
                            c["duel"][p["id"]] = random.randint(180, 600)
                            changed = True
                if now() >= c["ends_at"] or len(c["duel"]) == len(c["tie_ids"]):
                    self._finish_auction(c)
                    changed = True
            if changed:
                self._save()

    def _bot_answer(self, c, p):
        kind = c["kind"]
        content = c["content"]
        if kind == "auction":
            return min(max(0, p["budget"]), random.randint(0, 12))
        if kind == "perfect20":
            return round(random.uniform(18.5, 22.0), 3)
        if kind == "rebus":
            return {"value": content["answers"][0], "elapsed": random.uniform(4, 20)}
        if kind == "higherlower":
            return random.choice(["higher", "lower"])
        if kind == "reaction":
            return {"ms": random.randint(180, 600), "false": False}
        if kind == "memory":
            items = list(content.get("items", [])) + [card.get("label", "") for card in content.get("cards", [])]
            return random.sample(items, min(len(items), random.randint(4, 10)))
        if kind == "closest":
            return round(float(content["answer"]) * random.uniform(.6, 1.4))
        if kind == "minority":
            return random.choice([0, 1])
        if kind == "geo":
            return {"lat": max(-85, min(85, content["lat"] + random.uniform(-8, 8))),
                    "lng": max(-180, min(180, content["lng"] + random.uniform(-12, 12)))}

    def submit(self, token, round_id, value, step=0, elapsed_ms=None, draft_revision=None):
        with self.lock:
            self.tick()
            p = self.player(token)
            c = self.s["current"]
            if value == "use-joker":
                self.use_joker(token, round_id)
                return {"ok": True}
            if p and c and c["id"] == round_id and c["kind"] == "auction" and c["phase"] == "results":
                if p["id"] != c["results"]["loser"] or value != "accept":
                    raise ValueError("Alleen de speler met de opdracht kan deze keuze maken")
                c["results"]["choice"] = value
                if self.s["history"] and self.s["history"][-1]["id"] == c["id"]:
                    self.s["history"][-1]["results"]["choice"] = value
                self._save()
                return {"ok": True}
            if not p or not c or c["id"] != round_id or c["phase"] not in ("active", "tie_duel"):
                raise ValueError("Deze inzending is niet meer geldig")
            if p["id"] in c.get("exempt", []):
                raise ValueError("Je Joker geeft je vrijstelling voor deze veiling")
            expected_step = c["individual"][p["id"]]["step"] if c.get("individual") else c.get("step_index", 0)
            if int(step) != expected_step:
                raise ValueError("Deze vraag is al voorbij")
            if elapsed_ms is not None:
                elapsed_ms = float(elapsed_ms)
                if not math.isfinite(elapsed_ms) or not 0 <= elapsed_ms <= 600000:
                    raise ValueError("Ongeldige antwoordtijd")
            if c["phase"] == "active" and c["kind"] == "higherlower" and c.get("individual"):
                if value not in ("higher", "lower"):
                    raise ValueError("Kies hoger of lager")
                progress = c["individual"][p["id"]]
                if now() >= progress["started_at"] + 10:
                    raise ValueError("De tien seconden zijn voorbij")
                self._higherlower_answer(c, p["id"], value, elapsed_ms)
                self._save()
                return {"correct": progress["reveal"]["correct"]}
            if c["phase"] == "tie_duel":
                if p["id"] not in c["tie_ids"] or p["id"] in c["duel"]:
                    raise ValueError("Duel al gespeeld")
                ms = float(value)
                if not 0 <= ms <= 7000 or now() < c["go_at"]:
                    raise ValueError("Wacht op groen")
                c["duel"][p["id"]] = ms
                if len(c["duel"]) == len(c["tie_ids"]):
                    self._finish_auction(c)
                self._save()
                return
            if p["id"] in c["submissions"]:
                raise ValueError("Je hebt al bevestigd")
            kind = c["kind"]
            feedback = None
            if kind == "auction":
                if type(value) is not int or value < 0 or value > max(0, p["budget"]):
                    raise ValueError("Je bod moet binnen je resterende budget vallen")
            elif kind == "perfect20":
                if now() < c["started_at"]:
                    raise ValueError("Wacht tot de timer start")
                value = round(float(value), 3)
                if not 0 <= value <= 35:
                    raise ValueError("Ongeldige tijd")
            elif kind == "rebus":
                answer = normalized_rebus(value)
                if not answer or len(answer) > 100:
                    raise ValueError("Ongeldig antwoord")
                correct = answer in [normalized_rebus(a) for a in c["content"]["answers"]]
                elapsed = round(now() - c["started_at"], 3)
                c["attempts"].setdefault(p["id"], []).append({"value": str(value)[:100], "correct": correct,
                                                               "elapsed": elapsed})
                if not correct:
                    self._save()
                    return {"correct": False}
                value = {"value": str(value)[:100], "elapsed": elapsed}
                feedback = True
            elif kind == "higherlower":
                if value not in ("higher", "lower"):
                    raise ValueError("Kies hoger of lager")
                first, second = c["content"]["first"], c["content"]["second"]
                actual = "higher" if int(second["followers"]) > int(first["followers"]) else "lower"
                feedback = None
            elif kind == "reaction":
                if not isinstance(value, dict):
                    raise ValueError("Ongeldige reactietijd")
                ms = float(value.get("ms", -1))
                false = bool(value.get("false", False))
                if not 0 <= ms <= 10000:
                    raise ValueError("Ongeldige reactietijd")
                if not false and now() < c["go_at"]:
                    raise ValueError("Wacht op groen")
                value = {"ms": round(ms), "false": false}
            elif kind == "memory":
                if now() < c["started_at"] + c.get("memory_view", 20):
                    raise ValueError("Wacht tot de voorwerpen verdwenen zijn")
                if not isinstance(value, list) or len(value) > 40:
                    raise ValueError("Ongeldige lijst")
                value = [str(x)[:60] for x in value]
            elif kind == "closest":
                value = float(value)
                if not math.isfinite(value) or abs(value) > 1e15:
                    raise ValueError("Ongeldig getal")
            elif kind == "minority":
                if type(value) is not int or value not in (0, 1):
                    raise ValueError("Kies een optie")
            elif kind == "geo":
                if not isinstance(value, dict):
                    raise ValueError("Plaats een pin")
                lat, lng = float(value.get("lat", 999)), float(value.get("lng", 999))
                if not -90 <= lat <= 90 or not -180 <= lng <= 180:
                    raise ValueError("Ongeldige locatie")
                value = {"lat": lat, "lng": lng}
            if draft_revision is not None:
                if kind not in ("geo", "memory") or type(draft_revision) is not int or not 0 <= draft_revision <= 2**53 - 1:
                    raise ValueError("Ongeldige voorlopige inzending")
                drafts = c.setdefault("drafts", {})
                old = drafts.get(p["id"], {})
                if draft_revision > old.get("revision", -1):
                    drafts[p["id"]] = {"value": value, "revision": draft_revision, "time": round((now() - c["started_at"]) * 1000, 3)}
                    self._save()
                return {"ok": True}
            c["submissions"][p["id"]] = value
            if kind != "auction":
                measured = elapsed_ms if elapsed_ms is not None else max(0.0, (now() - c["started_at"]) * 1000)
                c.setdefault("answer_times", {})[p["id"]] = round(measured, 3)
            if self._all_submitted(c) and (c["kind"] != "reaction" or now() >= max(c["started_at"] + 20, c["go_at"] + 3)):
                if c["kind"] == "rebus":
                    c["phase"] = "reveal_pending"
                    c["ends_at"] = None
                else:
                    self._finalize(c)
            self._save()
            return {"correct": feedback}

    def _finalize(self, c):
        if c["phase"] != "active":
            return
        for pid, draft in c.pop("drafts", {}).items():
            if pid not in c["submissions"]:
                c["submissions"][pid] = draft["value"]
                c["answer_times"][pid] = draft["time"]
        if c["kind"] == "auction":
            bids = c["submissions"]
            for p in self.s["players"]:
                if p["id"] not in c.get("exempt", []):
                    bids.setdefault(p["id"], 0)
            target = (max if c["content"].get("mystery") else min)(bids.values())
            tied = [pid for pid, bid in bids.items() if bid == target]
            if len(tied) > 1:
                c["tie_ids"] = tied
                c["phase"] = "tie_reveal"
                c["ends_at"] = None
            else:
                self._finish_auction(c, tied[0])
            return
        if c["kind"] in SERIES_KINDS:
            self._finalize_series_step(c)
            return
        kind = c["kind"]
        answers = c["submissions"]
        content = c["content"]
        values = {}
        detail = {}
        for p in self.s["players"]:
            pid = p["id"]
            answer = answers.get(pid)
            if kind == "perfect20":
                metric = abs(answer - 20) if answer is not None else None
                detail[pid] = {"answer": answer, "deviation": metric, "timeout": answer is None}
            elif kind == "rebus":
                metric = answer["elapsed"] if answer else None
                detail[pid] = {"answer": answer["value"] if answer else None, "seconds": metric,
                               "attempts": copy.deepcopy(c.get("attempts", {}).get(pid, []))}
            elif kind == "higherlower":
                a, b = content["first"]["followers"], content["second"]["followers"]
                actual = "higher" if b > a else "lower" if b < a else "equal"
                metric = 1 if answer == actual else 0
                detail[pid] = {"answer": answer, "correct": bool(metric)}
                p["stats"]["higherlower_correct"] = p["stats"].get("higherlower_correct", 0) + metric
            elif kind == "reaction":
                metric = answer["ms"] if answer and not answer["false"] else None
                detail[pid] = answer or {"ms": None, "false": False}
                if metric is not None:
                    old = p["stats"]["reaction_best"]
                    p["stats"]["reaction_best"] = min(old, metric) if old is not None else metric
            elif kind == "memory":
                detail[pid] = memory_results(answer, content)
                detail[pid]["answers"] = answer or []
                metric = detail[pid]["count"]
                p["stats"]["memory_best"] = max(p["stats"]["memory_best"], metric)
            elif kind == "closest":
                metric = abs(answer - float(content["answer"])) if answer is not None else None
                detail[pid] = {"answer": answer, "deviation": metric}
            elif kind == "minority":
                counts = [list(answers.values()).count(0), list(answers.values()).count(1)]
                minority = 0 if counts[0] < counts[1] else 1 if counts[1] < counts[0] else None
                if not counts[0] or not counts[1]:
                    minority = None
                metric = 1 if minority is not None and answer == minority else 0
                detail[pid] = {"answer": answer, "minority": minority}
            elif kind == "geo":
                metric = haversine(answer["lat"], answer["lng"], content["lat"], content["lng"]) if answer else None
                detail[pid] = {"answer": answer, "km": metric}
                if metric is not None:
                    old = p["stats"]["geo_best"]
                    p["stats"]["geo_best"] = min(old, metric) if old is not None else metric
            values[pid] = metric
        lower_best = kind in ("perfect20", "rebus", "reaction", "closest", "geo")
        timeout_ms = max(0.0, ((c.get("ends_at") or now()) - (c.get("started_at") or now())) * 1000)
        times = {pid: (answer["ms"] if kind == "reaction" and (answer := answers.get(pid)) and not answer["false"] else
                       answer * 1000 if kind == "perfect20" and (answer := answers.get(pid)) is not None else
                       c.get("answer_times", {}).get(pid, timeout_ms)) for pid in values}
        ranks = timed_positions(values, times, reverse=not lower_best)
        if kind == "minority":
            counts = [list(answers.values()).count(0), list(answers.values()).count(1)]
            if not counts[0] or not counts[1] or counts[0] == counts[1]:
                ranks = {p["id"]: {"rank": None} for p in self.s["players"]}
        valid_ranks = [r["rank"] for r in ranks.values() if r["rank"] is not None]
        last_rank = max(valid_ranks) if valid_ranks else None
        for p in self.s["players"]:
            r = ranks[p["id"]]
            if r["rank"] is not None:
                p["stats"]["positions"].append(r["rank"])
                if r["rank"] == 1:
                    p["stats"]["wins"] += 1
                if last_rank and last_rank > 1 and r["rank"] == last_rank:
                    p["stats"]["losses"] += 1
        c["results"] = {"detail": detail, "ranks": ranks, "values": values, "tie_times_ms": times}
        self._complete(c)

    def _finalize_series_step(self, c):
        kind, content, answers = c["kind"], c["content"], c["submissions"]
        timeout_ms = max(0.0, ((c.get("ends_at") or now()) - (c.get("started_at") or now())) * 1000)
        for player in self.s["players"]:
            pid = player["id"]
            c.setdefault("total_answer_ms", {})[pid] = c.get("total_answer_ms", {}).get(pid, 0.0) + c.get("answer_times", {}).get(pid, timeout_ms)
        details = {}
        result = {"step": c["step_index"] + 1, "total": c["series_total"],
                  "content": copy.deepcopy(content), "detail": details}
        if kind == "higherlower":
            first, second = content["first"], content["second"]
            actual = "higher" if int(second["followers"]) > int(first["followers"]) else "lower"
            result["actual"] = actual
            for p in self.s["players"]:
                pid, choice = p["id"], answers.get(p["id"])
                tally = c["aggregate"][pid]
                correct = choice == actual
                tally["streak"] = tally["streak"] + 1 if correct else 0
                elapsed = c.get("answer_times", {}).get(pid, timeout_ms)
                tally["total_answer_ms"] = tally.get("total_answer_ms", 0.0) + elapsed
                tally["current_streak_ms"] = tally.get("current_streak_ms", 0.0) + elapsed if correct else 0.0
                if correct and tally["streak"] >= tally["best_streak"]:
                    prior = tally.get("best_streak_ms", float("inf")) if tally["streak"] == tally["best_streak"] else float("inf")
                    tally["best_streak_ms"] = min(prior, tally["current_streak_ms"])
                tally["best_streak"] = max(tally["best_streak"], tally["streak"])
                tally["correct" if correct else "wrong"] += 1
                entry = {"guess": choice, "correct": correct, "streak": tally["streak"],
                         "best_streak": tally["best_streak"], "target": second.get("name") or second.get("username")}
                tally["answers"].append(entry)
                details[pid] = entry
            result["standings"] = {pid: {"best_streak": t["best_streak"], "correct": t["correct"],
                                         "wrong": t["wrong"]} for pid, t in c["aggregate"].items()}
        elif kind == "minority":
            counts = [list(answers.values()).count(0), list(answers.values()).count(1)]
            winning = 0 if 0 < counts[0] < counts[1] else 1 if 0 < counts[1] < counts[0] else None
            result.update({"counts": counts, "minority": winning,
                           "groups": [[pid for pid, choice in answers.items() if choice == i] for i in (0, 1)]})
            for p in self.s["players"]:
                pid, choice = p["id"], answers.get(p["id"])
                earned = int(winning is not None and choice == winning)
                tally = c["aggregate"][pid]
                tally["points"] += earned
                entry = {"answer": choice, "earned": earned}
                tally["answers"].append(entry)
                details[pid] = entry
            result["standings"] = {pid: t["points"] for pid, t in c["aggregate"].items()}
        elif kind == "closest":
            deviations = {p["id"]: abs(float(answers[p["id"]]) - float(content["answer"]))
                          if p["id"] in answers else None for p in self.s["players"]}
            ranks = position_points(deviations, self.s["settings"]["points"], reverse=False)
            for p in self.s["players"]:
                pid = p["id"]
                earned = ranks[pid]["points"] if deviations[pid] is not None else 0
                tally = c["aggregate"][pid]
                tally["points"] = round(tally["points"] + earned, 2)
                entry = {"answer": answers.get(pid), "deviation": deviations[pid],
                         "rank": ranks[pid]["rank"], "earned": earned}
                tally["answers"].append(entry)
                details[pid] = entry
            result["ranks"] = ranks
            result["standings"] = {pid: t["points"] for pid, t in c["aggregate"].items()}
        elif kind == "geo":
            for p in self.s["players"]:
                pid, guess = p["id"], answers.get(p["id"])
                distance = (haversine(guess["lat"], guess["lng"], content["lat"], content["lng"])
                            if guess else GEO_TIMEOUT_KM)
                tally = c["aggregate"][pid]
                tally["total_km"] = round(tally["total_km"] + distance, 6)
                tally["distances"].append(round(distance, 6))
                details[pid] = {"answer": guess, "km": round(distance, 6), "timeout": guess is None}
            if c["step_index"] + 1 < c["series_total"]:
                result["standings"] = {pid: t["total_km"] for pid, t in c["aggregate"].items()}
        c["rounds"].append(copy.deepcopy(result))
        c["results"] = result
        c["phase"] = "subresults"
        c["reveal_at"] = now()
        c["ends_at"] = None

    def _finish_series(self, c):
        kind, tally = c["kind"], c["aggregate"]
        if kind == "higherlower":
            values = {pid: t["best_streak"] for pid, t in tally.items()}
            reverse = True
        elif kind == "minority":
            values = {pid: t["points"] for pid, t in tally.items()}
            reverse = True
        elif kind == "closest":
            values = {pid: t["points"] for pid, t in tally.items()}
            reverse = True
        else:
            values = {pid: t["total_km"] for pid, t in tally.items()}
            reverse = False
        times = ({pid: (t.get("best_streak_ms", t.get("total_answer_ms", 0.0)) if t["best_streak"] else t.get("total_answer_ms", 0.0)) for pid, t in tally.items()}
                 if kind == "higherlower" else c.get("total_answer_ms", {}))
        ranks = timed_positions(values, times, reverse)
        last_rank = max((value["rank"] for value in ranks.values()), default=None)
        for p in self.s["players"]:
            pid, rank = p["id"], ranks[p["id"]]
            p["stats"]["positions"].append(rank["rank"])
            if rank["rank"] == 1:
                p["stats"]["wins"] += 1
            if last_rank and last_rank > 1 and rank["rank"] == last_rank:
                p["stats"]["losses"] += 1
            if kind == "higherlower":
                p["stats"]["higherlower_correct"] = p["stats"].get("higherlower_correct", 0) + tally[pid]["correct"]
                p["stats"]["higherlower_best_streak"] = max(p["stats"].get("higherlower_best_streak", 0), tally[pid]["best_streak"])
            elif kind == "geo":
                p["stats"]["geo_total"] = tally[pid]["total_km"]
                p["stats"]["geo_rounds"] = tally[pid]["distances"][:]
                valid = [distance for distance in tally[pid]["distances"] if distance < GEO_TIMEOUT_KM]
                if valid:
                    previous = p["stats"].get("geo_best")
                    p["stats"]["geo_best"] = min(min(valid), previous) if previous is not None else min(valid)
        c["results"] = {"detail": copy.deepcopy(tally), "ranks": ranks, "values": values, "tie_times_ms": times,
                        "rounds": copy.deepcopy(c["rounds"])}
        self._complete(c)

    def _finish_auction(self, c, selected=None):
        mystery = c["content"].get("mystery", False)
        bids = c["submissions"]
        if selected is None:
            fallback = float("inf")
            times = {pid: c["duel"].get(pid, fallback) for pid in c["tie_ids"]}
            deciding_time = (min if mystery else max)(times.values())
            selected = random.choice([pid for pid, elapsed in times.items() if elapsed == deciding_time])
        highest_ids = [pid for pid, bid in bids.items() if bid == max(bids.values())]
        c["results"] = {
            "bids": bids.copy(), "duel": c["duel"].copy(), "duel_ids": c["tie_ids"][:],
            "highest_ids": highest_ids, "choice": None,
        }
        if mystery:
            winner = next(p for p in self.s["players"] if p["id"] == selected)
            paid = bids[selected]
            winner["budget"] -= paid
            winner["stats"]["spent"] += paid
            winner["stats"]["auction_wins"] = winner["stats"].get("auction_wins", 0) + 1
            special = c["content"].get("mystery_wheel", False)
            if special:
                c["wheel"] = self._wheel([selected])
                c["wheel"]["mystery"] = True
            else:
                winner["joker"] = True
            for player in self.s["players"]:
                player["stats"]["bid_total"] = player["stats"].get("bid_total", 0) + bids[player["id"]]
            c["results"].update(mystery=True, winner=selected, paid=paid, loser=None, prize="Mystery Wheel" if special else "DE GOUDEN JOKER – IMMUNITEIT")
        else:
            settled = settle_auction([p for p in self.s["players"] if p["id"] in bids], bids, selected)
            by_id = {p["id"]: p for p in settled}
            self.s["players"] = [by_id.get(p["id"], p) for p in self.s["players"]]
            c["results"].update(loser=selected, exempt=c.get("exempt", [])[:],
                                auction_winners=sorted(auction_winner_ids(bids, selected)),
                                decider=highest_ids[0] if len(highest_ids) == 1 and c["content"].get("decider_rule") else None)
        self._complete(c)

    def _all_submitted(self, c):
        if len(c["submissions"]) != len(self.s["players"]) - len(c.get("exempt", [])):
            return False
        # A Joker holder can still withdraw a bid until the host or timer closes the auction.
        return not (c["kind"] == "auction" and not c["content"].get("mystery") and
                    any(p.get("joker") and not p["bot"] for p in self.s["players"]))

    def use_joker(self, token, round_id):
        p = self.player(token)
        c = self.s["current"]
        if not p or not p.get("joker") or not c or c["id"] != round_id or c["kind"] != "auction" or c["phase"] not in ("intro", "active") or c["content"].get("mystery"):
            raise ValueError("Je kunt de Joker alleen inzetten zolang de open veiling niet gesloten is")
        if len(self.s["players"]) - len(c.get("exempt", [])) <= 1:
            raise ValueError("Er moet minstens één bieder overblijven")
        p["joker"] = False
        c.setdefault("exempt", []).append(p["id"])
        c["submissions"].pop(p["id"], None)
        if c["phase"] == "active" and self._all_submitted(c):
            self._finalize(c)
        self._save()

    def _complete(self, c):
        if c["kind"] != "auction" and c.get("results", {}).get("ranks") and not c.get("sips_awarded"):
            rewards = {}
            for player in self.s["players"]:
                rank = c["results"]["ranks"][player["id"]]["rank"]
                earned = SIP_REWARDS[rank - 1] if isinstance(rank, int) and 1 <= rank <= len(SIP_REWARDS) else 0
                player["budget"] += earned
                player["stats"]["sips_earned"] = player["stats"].get("sips_earned", 0) + earned
                player["score"] = player["stats"]["sips_earned"]
                rewards[player["id"]] = earned
            c["results"]["sips"] = rewards
            c["sips_awarded"] = True
        c["phase"] = "results"
        c["reveal_at"] = now()
        c["ends_at"] = None
        if c["kind"] != "auction" and c["results"].get("ranks"):
            ordered = sorted(c["results"]["ranks"], key=lambda pid: c["results"]["ranks"][pid]["rank"], reverse=True)
            doom = ordered[:-1][:2]
            c["wheel"] = self._wheel([*doom, ordered[-1]], fortune_index=len(doom))
        self.s["history"].append({"id": c["id"], "kind": c["kind"], "number": c["number"], "results": copy.deepcopy(c["results"])})

    def _wheel(self, players, *, fortune_index=None, opened=False):
        return {"players": players, "index": 0, "options": self.s["settings"].get("wheel", WHEEL_OPTIONS)[:],
                "fortune_index": fortune_index, "attempts": [], "open": opened, "done": False}

    def _wheel_entries(self, wheel):
        if wheel.get("mystery"):
            return MYSTERY_OPTIONS
        if wheel["index"] == wheel.get("fortune_index"):
            return FORTUNE_OPTIONS
        drinks = self._available_drinks()
        weight = 80 / (len(wheel["options"]) + sum(drink["weight"] for drink in drinks))
        entries = [(name, weight, "reroll" if name.startswith("🔄") else
                    {"-3 biedslokken": "lose3", "-2 biedslokken": "lose2"}.get(name, "doom"))
                   for name in wheel["options"]]
        entries.extend((drink["name"], weight * drink["weight"], "drink", drink) for drink in drinks)
        return [*entries, *SHOT_OPTIONS]

    @staticmethod
    def _wheel_images(entries):
        return [entry[3]["image"] if len(entry) == 4 else "" for entry in entries]

    def _spin(self, wheel, entries, player, kind):
        index = random.choices(range(len(entries)), weights=[item[1] for item in entries])[0]
        outcome, _, effect, *selected = entries[index]
        start = now()
        attempt = {"id": secrets.token_hex(8), "player": player, "slot": wheel["index"], "kind": kind,
                   "labels": [item[0] for item in entries], "index": index, "outcome": outcome,
                   "effect": effect, "start_at": start, "reveal_at": start + 10}
        images = self._wheel_images(entries)
        if any(images):
            attempt["images"] = images
        if selected:
            chosen = selected[0]
            remaining = chosen["remaining"]
            self.s["drink_stock"][chosen["id"]] = {
                "selected": chosen["selected"] + 1,
                "remaining": None if remaining is None else remaining - 1,
            }
            attempt["drink_id"] = chosen["id"]
        wheel["attempts"].append(attempt)
        return attempt

    def _sync_wheel_history(self, c):
        c["results"]["wheel_attempts"] = copy.deepcopy(c["wheel"]["attempts"])
        if self.s["history"] and self.s["history"][-1]["id"] == c["id"]:
            self.s["history"][-1]["results"] = copy.deepcopy(c["results"])

    def _drink_inventory(self):
        return [
            {**drink, "remaining": drink["stock"], "selected": 0,
             **self.s["drink_stock"].get(drink["id"], {})}
            for drink in self.s["settings"]["drinks"]
        ]

    def _available_drinks(self):
        return [drink for drink in self._drink_inventory() if drink["remaining"] != 0]

    def _advance_wheel(self, c):
        wheel = c["wheel"]
        wheel["index"] += 1
        wheel["done"] = wheel["index"] == len(wheel["players"])
        wheel["open"] = not wheel["done"]
        if wheel["done"] and c["results"].get("singalong", {}).get("verdict") == "fail":
            if self.s["cursor"] >= len(self.s["schedule"]):
                self.s["awards_stage"] = 0

    def _shot_entries(self):
        return [(drink["name"], drink["weight"], "drink", drink) for drink in self._available_drinks()]

    def _spin_shot(self, wheel):
        shot = wheel.pop("shot_pending")
        entries = self._shot_entries()
        if entries:
            attempt = self._spin(wheel, entries, shot["player"], "shot")
        else:
            attempt = {"id": secrets.token_hex(8), "player": shot["player"], "slot": wheel["index"],
                       "kind": "shot", "labels": [], "revealed": True, "reveal_at": now(),
                       "outcome": "Geen drank beschikbaar", "effect": "empty_stock"}
            wheel["attempts"].append(attempt)
        attempt.update(shot)

    def _reveal_wheel_reward(self, c):
        wheel = c.get("wheel")
        if not wheel or wheel["done"] or not wheel["attempts"]:
            return False
        attempt = wheel["attempts"][-1]
        if (not wheel.get("shot_pending") and attempt.get("revealed")
                and attempt.get("effect") in ("shot_host", "shot_self") and now() >= attempt["reveal_at"] + 3):
            quizmaster = attempt["effect"] == "shot_host"
            recipient = self.s["settings"].get("quizmaster") if quizmaster else attempt["player"]
            wheel["shot_pending"] = {"player": recipient, "quizmaster": quizmaster, "parent": attempt["id"]}
            return True
        if attempt.get("revealed") or now() < attempt["reveal_at"]:
            return False
        attempt["revealed"] = True
        delta = WHEEL_BUDGET_DELTAS.get(attempt.get("effect"))
        effect = attempt.get("effect")
        if delta is not None or effect in ("heist", "half"):
            player = next(p for p in self.s["players"] if p["id"] == attempt["player"])
            before = player["budget"]
            if effect == "heist":
                donors = [p for p in self.s["players"] if p["id"] != player["id"]]
                attempt["transfers"] = []
                for donor in donors:
                    donor["budget"] -= 2
                    attempt["transfers"].append({"id": donor["id"], "balance": donor["budget"]})
                delta = 2 * len(donors)
            elif effect == "half":
                delta = -(max(0, before) // 2)
            player["budget"] += max(delta, -max(0, before))
            attempt["budget_change"] = {"winner_before": before, "winner_after": player["budget"]}
        self._sync_wheel_history(c)
        return True

    def public_state(self, token="", *, tick=True):
        with self.lock:
            if tick:
                self.tick()
            host = self.is_host(token)
            me = self.player(token)
            c = copy.deepcopy(self.s["current"])
            if c:
                if c["kind"] == "higherlower" and c["phase"] == "active" and me and c.get("individual"):
                    progress = c["individual"][me["id"]]
                    c["content"] = copy.deepcopy(c["series_items"][progress["step"]])
                    c["step_index"] = progress["step"]
                    c["started_at"] = progress["started_at"]
                    c["ends_at"] = progress["reveal_until"] or progress["started_at"] + 10
                    c["individual_done"] = progress["done"]
                    if progress["reveal"] is not None:
                        c["my_feedback"] = copy.deepcopy(progress["reveal"])
                        c["my_feedback"]["reveal"] = True
                if c.get("wheel"):
                    if me:
                        wheel = c.pop("wheel")
                        attempts = [item for item in wheel["attempts"] if item["player"] == me["id"] and item.get("revealed", False)]
                        if attempts:
                            c["my_wheel"] = attempts[-1]
                            c["my_wheel_active"] = wheel["open"] and attempts[-1] is wheel["attempts"][-1]
                    else:
                        c["wheel"]["fortune_options"] = [option[0] for option in FORTUNE_OPTIONS]
                        if not c["wheel"]["done"]:
                            entries = self._shot_entries() if c["wheel"].get("shot_pending") else self._wheel_entries(c["wheel"])
                            c["wheel"]["labels"] = [entry[0] for entry in entries]
                            images = self._wheel_images(entries)
                            if any(images):
                                c["wheel"]["images"] = images
                        for attempt in c["wheel"]["attempts"]:
                            if not attempt.get("revealed"):
                                attempt.pop("outcome", None)
                                attempt.pop("effect", None)
                                attempt.pop("drink_id", None)
                    c["results"].pop("wheel_attempts", None)
                if c["kind"] == "memory" and c["phase"] == "results":
                    for detail in (c["results"] or {}).get("detail", {}).values():
                        detail["responses"] = [
                            item for item in detail.get("responses", [])
                            if not removed_memory_word(item.get("value")) and not removed_memory_word(item.get("matched"))
                        ]
                        for field in ("matched", "forgotten"):
                            detail[field] = [word for word in detail.get(field, []) if not removed_memory_word(word)]
                c.pop("individual", None)
                c.pop("before_players", None)
                c.pop("series_items", None)
                if c["phase"] != "results":
                    c.pop("aggregate", None)
                drafts = c.pop("drafts", {})
                if me and me["id"] in drafts:
                    c["my_draft"] = drafts[me["id"]]
                hidden = c["phase"] not in ("results", "subresults", "awards")
                if hidden:
                    c["results"] = None
                    c["content"].pop("mystery_wheel", None)
                    c.pop("answer_times", None)
                    c.pop("total_answer_ms", None)
                    # The answer image/clue must not reach players before GO, even in JSON.
                    if c["kind"] == "rebus" and c["phase"] in ("intro", "countdown") and not host:
                        c["content"].pop("clue", None)
                        c["content"].pop("image", None)
                    if c["phase"] not in ("tie_reveal", "tie_prepare", "tie_duel"):
                        c["submissions"] = {me["id"]: c["submissions"].get(me["id"])} if me and me["id"] in c["submissions"] else {}
                    if c["kind"] == "perfect20" and c["submissions"]:
                        c["submissions"] = {me["id"]: True}
                    c["attempts"] = {me["id"]: c["attempts"].get(me["id"], [])} if me else {}
                    c["duel"] = {me["id"]: c["duel"].get(me["id"])} if me and me["id"] in c["duel"] else {}
                    for field in ("answer", "answers", "lat", "lng", "location", "source", "date_origin", "caption_image"):
                        c["content"].pop(field, None)
                    if c["kind"] == "geo" and me:
                        c["content"].pop("image", None)
                        c["content"].pop("video", None)
                        c["content"].pop("tv_video", None)
                        c["content"].pop("local_file", None)
                    if c["kind"] == "higherlower":
                        if not c.get("my_feedback", {}).get("reveal"):
                            c["content"]["second"].pop("followers", None)
                        for side in ("first", "second"):
                            c["content"][side].pop("source_image", None)
                    if c["kind"] == "memory" and c["phase"] == "active" and now() >= c["started_at"] + MEMORY_VIEW:
                        c["content"].pop("items", None)
                        c["content"].pop("cards", None)
                    elif c["kind"] == "memory" and c["phase"] != "active":
                        c["content"].pop("items", None)
                        c["content"].pop("cards", None)
                c["submitted_count"] = (None if c["kind"] == "perfect20" and hidden
                                        else len(self.s["current"]["submissions"]))
                c["total_count"] = len(self.s["players"]) - len(c.get("exempt", []))
                c["duel_count"] = len(self.s["current"]["duel"])
                if c["phase"] in ("results", "subresults"):
                    c["submissions"] = self.s["current"]["submissions"]
            players = [{k: copy.deepcopy(v) for k, v in p.items() if k not in ("token", "instagram")} for p in self.s["players"]]
            if host:
                for public, private in zip(players, self.s["players"]):
                    public["instagram"] = copy.deepcopy(private["instagram"])
            output = {"room": self.s["room"], "players": players, "current": c,
                      "server_now": now(), "revision": self.s["revision"], "cursor": self.s["cursor"],
                      "schedule_count": len(self.s["schedule"]), "kinds": KINDS,
                      "settings": {"sound": self.s["settings"]["sound"]}, "sip_rewards": list(SIP_REWARDS),
                      "me": me["id"] if me else None, "host": host,
                      "awards_stage": self.s["awards_stage"], "mode": self.s.get("mode", "test")}
            if host:
                output["admin"] = {
                    "catalog": copy.deepcopy(self.s["catalog"]), "schedule": self.s["schedule"][:],
                    "default_schedule": schedule(), "auction_count": self.s["counts"]["auction"],
                    "default_start_budget": START_SIPS,
                    "settings": copy.deepcopy(self.s["settings"]), "history": copy.deepcopy(self.s["history"]),
                    "drink_inventory": self._drink_inventory(), "session_id": self.s["session_id"],
                }
            if self.s["awards_stage"] >= 0:
                output["awards"] = self.awards()
                output["award_steps"] = self.award_steps()
            return output

    def award_steps(self):
        ranked = sorted(self.s["players"], key=lambda p: (-p["score"], p["name"].casefold()))
        total = len(ranked)
        steps = []
        for place in (3, 2, 1):
            if place <= total:
                steps.append({"type": "podium", "rank": place, "player": ranked[place-1]["id"]})
        if total >= 4:
            for index in range(3, total-2):
                steps.append({"type": "placement", "rank": index+1, "player": ranked[index]["id"]})
            steps.append({"type": "last_two", "players": [ranked[-2]["id"], ranked[-1]["id"]]})
            steps.append({"type": "placement", "rank": total-1, "player": ranked[-2]["id"]})
            steps.append({"type": "underaap", "rank": total, "player": ranked[-1]["id"]})
        steps.append({"type": "full"})
        for index in range(len(self.awards())):
            steps.append({"type": "award", "index": index})
        return steps

    def awards(self):
        ps = self.s["players"]
        if not ps:
            return []
        def winner(key, reverse=True):
            return sorted(ps, key=lambda p: (key(p) is None,
                          -(key(p) if key(p) is not None else 0) if reverse else (key(p) if key(p) is not None else 0)))[0]
        rules = [
            ("🏆", "De Opperaap", lambda p: p["score"], True, "slokken verdiend"),
            ("🐒", "De Domste Aap", lambda p: p["score"], False, "slokken verdiend"),
            ("🍌", "De Gierige Aap", lambda p: p["budget"], True, "slokken over"),
            ("💸", "De Big Spender", lambda p: p["stats"]["spent"], True, "slokken betaald"),
            ("🧾", "De Meesterbieder", lambda p: p["stats"].get("bid_total", 0), True, "slokken ingezet"),
            ("🤡", "De Clown", lambda p: p["stats"]["auctions"], True, "opdrachten"),
            ("🍺", "De Slokkenkoning", lambda p: p["stats"].get("sips_earned", 0), True, "slokken verdiend"),
            ("🎯", "De Veilingvos", lambda p: p["stats"].get("auction_wins", 0), True, "Auctions tactisch gewonnen"),
            ("🎮", "De Minigamekoning", lambda p: p["stats"]["wins"], True, "minigames gewonnen"),
            ("⚡", "De Snelste Aap", lambda p: p["stats"]["reaction_best"], False, "ms"),
            ("🌍", "De Wereldreiziger", lambda p: p["stats"].get("geo_total") if p["stats"].get("geo_total") is not None else p["stats"]["geo_best"], False, "km"),
            ("🧠", "De Professor", lambda p: p["stats"]["memory_best"], True, "voorwerpen"),
        ]
        awards = [{"emoji": emoji, "title": title, "player": winner(fn, rev)["id"],
                 "value": fn(winner(fn, rev)), "unit": unit} for emoji, title, fn, rev, unit in rules]
        for player in ps:
            challenge = player["stats"].get("singalong")
            if challenge:
                passed = challenge["verdict"] == "pass"
                awards.append({"emoji": "🎤", "title": "René Le Blanc · " + ("geslaagd" if passed else "mislukt"),
                               "player": player["id"], "value": challenge.get("penalty"),
                               "unit": "slokken afgetrokken" if "penalty" in challenge else ("Wheel of Doom" if not passed else "")})
        return awards

    def host_action(self, action, payload):
        with self.lock:
            c = self.s["current"]
            if action == "drinks_config":
                quizmaster = payload.get("quizmaster")
                if quizmaster and not any(p["id"] == quizmaster for p in self.s["players"]):
                    raise ValueError("Kies een aanwezige quizmaster")
                self.s["settings"]["quizmaster"] = quizmaster or None
                self._save()
                return
            if action == "drink_stock":
                if payload.get("session_id") != self.s["session_id"]:
                    raise ValueError("De speelsessie is gewijzigd")
                drink = next((item for item in self._drink_inventory() if item["id"] == payload.get("id")), None)
                available = payload.get("available")
                if drink is None or type(available) is not bool:
                    raise ValueError("Ongeldige voorraadwijziging")
                if (drink["remaining"] != 0) != available:
                    if drink["selected"] != payload.get("selected"):
                        raise ValueError("De voorraad is inmiddels gewijzigd")
                    self.s["drink_stock"][drink["id"]] = {
                        "selected": drink["selected"], "remaining": drink["stock"] if available else 0,
                    }
                    self._save()
                return
            if action == "wheel_config":
                options = payload.get("options")
                if not isinstance(options, list) or not 2 <= len(options) <= 16 or any(not isinstance(item, str) or not 1 <= len(item.strip()) <= 60 for item in options) or not any(not item.startswith("🔄") for item in options):
                    raise ValueError("Gebruik 2 tot 16 korte vakken, met minstens één gewone uitkomst")
                self.s["settings"]["wheel"] = doom_catalog_options([item.strip() for item in options])
                self._save()
                return
            if action == "rebus_ranking":
                if not c or c["kind"] != "rebus" or c["phase"] != "results" or c["results"].get("skipped") or c["id"] != payload.get("round_id"):
                    raise ValueError("Er is geen rebusonthulling")
                c["rebus_ranking"] = True
                self._save()
                return
            if action in ("wheel_open", "wheel_spin", "wheel_next", "wheel_target", "singalong_result"):
                if not c or c["phase"] != "results" or c["id"] != payload.get("round_id"):
                    raise ValueError("Deze uitslag is niet meer actief")
                r = c["results"]
                if action == "singalong_result":
                    verdict = payload.get("verdict")
                    if not c["content"].get("singalong") or r.get("singalong") or not r.get("loser") or verdict not in ("pass", "fail"):
                        raise ValueError("Deze challenge is niet beschikbaar")
                    player = next(p for p in self.s["players"] if p["id"] == r["loser"])
                    player["stats"]["singalong"] = {"verdict": verdict, "wheel": verdict == "fail"}
                    r["singalong"] = copy.deepcopy(player["stats"]["singalong"])
                    if verdict == "fail":
                        c["wheel"] = self._wheel([player["id"]], opened=True)
                    elif self.s["cursor"] >= len(self.s["schedule"]):
                        self.s["awards_stage"] = 0
                else:
                    wheel = c.get("wheel")
                    if not wheel or wheel["done"]:
                        raise ValueError("Dit radmoment is al afgerond")
                    self._reveal_wheel_reward(c)
                    slot = wheel["index"]
                    last = wheel["attempts"][-1] if wheel["attempts"] else None
                    attempt = last if last and last.get("slot", slot if last["player"] == wheel["players"][slot] else -1) == slot else None
                    if payload.get("slot", slot) != slot:
                        raise ValueError("Dit radmoment is niet meer actief")
                    if action == "wheel_open":
                        wheel["open"] = True
                    elif not wheel["open"]:
                        raise ValueError("Open eerst het rad")
                    elif attempt and now() < attempt["reveal_at"]:
                        raise ValueError("Het rad draait nog")
                    elif action == "wheel_spin":
                        if "attempt_id" in payload and payload["attempt_id"] != (attempt["id"] if attempt else None):
                            raise ValueError("Dit radmoment is niet meer actief")
                        if wheel.get("shot_pending"):
                            self._spin_shot(wheel)
                        elif not attempt or attempt.get("effect") == "reroll" or attempt["outcome"].startswith("🔄"):
                            self._spin(wheel, self._wheel_entries(wheel), wheel["players"][slot], "parent")
                        else:
                            raise ValueError("Ga eerst naar de volgende uitkomst")
                    elif action == "wheel_target" and attempt and attempt.get("effect") in ("steal", "remove"):
                        if "budget_change" in attempt or payload.get("attempt_id") != attempt.get("id"):
                            raise ValueError("Deze budgetactie is al afgehandeld of verlopen")
                        winner_id = attempt["player"]
                        target = next((p for p in self.s["players"] if p["id"] == payload.get("target") and p["id"] != winner_id), None)
                        if target is None:
                            raise ValueError("Kies een andere Aap")
                        winner = next(p for p in self.s["players"] if p["id"] == winner_id)
                        stolen = attempt["effect"] == "steal"
                        amount = min(max(0, target["budget"]), 2 if stolen else 3)
                        before = {"winner_before": winner["budget"], "target_before": target["budget"]}
                        target["budget"] -= amount
                        if stolen:
                            winner["budget"] += amount
                        attempt["budget_change"] = {**before, "target": target["id"], "amount": amount,
                                                    "winner_after": winner["budget"], "target_after": target["budget"]}
                    elif action == "wheel_next" and attempt and attempt.get("effect") != "reroll" and not attempt["outcome"].startswith("🔄"):
                        if attempt.get("effect") in ("steal", "remove") and "budget_change" not in attempt:
                            raise ValueError("Kies eerst een Aap")
                        if attempt.get("effect") in ("shot_host", "shot_self") or (payload.get("attempt_id") and payload["attempt_id"] != attempt["id"]):
                            raise ValueError("Wacht op de actuele raduitkomst")
                        self._advance_wheel(c)
                    else:
                        raise ValueError("Draai eerst het rad voor deze speler")
                    self._sync_wheel_history(c)
                if self.s["history"] and self.s["history"][-1]["id"] == c["id"]:
                    self.s["history"][-1]["results"] = copy.deepcopy(r)
                self._save()
                return
            if action == "start":
                self.start_round(payload.get("kind"))
                return
            if action == "finish_round":
                if not c or c["phase"] not in ("active", "paused", "reveal_pending", "tie_duel") or (c["phase"] == "paused" and c.get("previous_phase") not in ("active", "tie_duel")):
                    raise ValueError("Start eerst de speelronde")
                if c["phase"] == "paused":
                    c["phase"] = c.pop("previous_phase")
                    c.pop("paused_remaining", None)
                    c.pop("paused_at", None)
                if c["phase"] == "reveal_pending":
                    c["phase"] = "active"
                if c["phase"] == "tie_duel":
                    self._finish_auction(c)
                elif c["kind"] == "higherlower" and c.get("individual"):
                    for p in self.s["players"]:
                        pid = p["id"]
                        progress = c["individual"][pid]
                        for step in range(len(c["aggregate"][pid]["answers"]), len(c["series_items"])):
                            progress["step"] = step
                            progress["reveal_until"] = None
                            self._higherlower_answer(c, pid, None, 10000)
                        progress["done"] = True
                        c["submissions"][pid] = True
                    c["rounds"] = [{"content": copy.deepcopy(item),
                                    "detail": {pid: copy.deepcopy(c["aggregate"][pid]["answers"][index])
                                               for pid in c["individual"]}}
                                   for index, item in enumerate(c["series_items"])]
                    self._finish_series(c)
                elif c["kind"] == "higherlower":
                    while True:
                        self._finalize_series_step(c)
                        self.advance()
                        if c["phase"] == "results":
                            break
                else:
                    self._finalize(c)
                self._save()
                return
            if action == "advance":
                self.advance()
                return
            if action == "start_duel":
                if not c or c["phase"] != "tie_prepare":
                    raise ValueError("Er staat geen beslissingsduel klaar")
                self.advance()
                return
            if action == "next":
                wheel = (c or {}).get("wheel", {})
                if wheel.get("open"):
                    raise ValueError("Rond eerst het radmoment af")
                if c and c["phase"] == "results" and self.s["cursor"] >= len(self.s["schedule"]):
                    self.s["awards_stage"] = 0
                    self._save()
                    return
                if not c or c["phase"] in ("results", "subresults"):
                    self.advance()
                else:
                    raise ValueError("Gebruik de startknop voor dit spel")
                return
            if action == "pause":
                if not c or c["phase"] not in ("active", "countdown", "tie_duel"):
                    raise ValueError("Geen lopende ronde")
                c["paused_remaining"] = max(0, c["ends_at"] - now())
                c["paused_at"] = now()
                c["previous_phase"] = c["phase"]
                c["phase"] = "paused"
            elif action == "resume":
                if not c or c["phase"] != "paused":
                    raise ValueError("Ronde is niet gepauzeerd")
                paused_for = now() - c.pop("paused_at")
                c["phase"] = c.pop("previous_phase")
                c["ends_at"] = now() + c.pop("paused_remaining")
                if c["started_at"]:
                    c["started_at"] += paused_for
                if c["go_at"]:
                    c["go_at"] += paused_for
                if c["kind"] == "higherlower" and c.get("individual"):
                    for progress in c["individual"].values():
                        progress["started_at"] += paused_for
                        if progress["reveal_until"] is not None:
                            progress["reveal_until"] += paused_for
            elif action == "skip":
                if c and c["phase"] not in ("results", "awards"):
                    c["phase"] = "results"
                    c["results"] = {"skipped": True}
                    self.s["history"].append({"id": c["id"], "kind": c["kind"], "number": c["number"], "results": c["results"]})
            elif action == "replay":
                self.start_round(replay=True)
                return
            elif action == "settings":
                settings = payload.get("settings", {})
                if "budget" in settings:
                    budget = int(settings["budget"])
                    if not 0 <= budget <= 10000:
                        raise ValueError("Ongeldig budget")
                    self.s["settings"]["budget"] = budget
                if "points" in settings:
                    points = [float(v) for v in settings["points"]]
                    if len(points) != 6 or any(not math.isfinite(v) or v < 0 or v > 1000 for v in points):
                        raise ValueError("Zes geldige puntwaarden nodig")
                    self.s["settings"]["points"] = points
                if "timers" in settings:
                    for kind, seconds in settings["timers"].items():
                        if kind in KINDS and kind not in ("perfect20", "higherlower", "rebus") and 5 <= int(seconds) <= 300:
                            if kind == "reaction" and int(seconds) < 20:
                                raise ValueError("Reaction Battle duurt minstens 20 seconden")
                            self.s["settings"]["timers"][kind] = int(seconds)
                self.s["settings"]["timers"]["perfect20"] = 35
                self.s["settings"]["timers"]["rebus"] = 300
                if "series_rounds" in settings:
                    geo_rounds = int(settings["series_rounds"].get("geo", self.s["settings"]["series_rounds"]["geo"]))
                    if not 1 <= geo_rounds <= len(self.s["catalog"].get("geo", [])):
                        raise ValueError("Het aantal GeoGuessr-rondes moet passen bij de beschikbare locaties")
                    self.s["settings"]["series_rounds"]["geo"] = geo_rounds
                    self.s["settings"]["series_rounds"]["minority"] = 6
                if "sound" in settings:
                    self.s["settings"]["sound"] = bool(settings["sound"])
            elif action == "catalog":
                kind, index, item = payload.get("kind"), payload.get("index"), payload.get("item")
                validate_content(kind, item)
                if kind == "auction":
                    item = {key: value for key, value in item.items() if key != "alternative"}
                if index is None:
                    self.s["catalog"][kind].append(item)
                else:
                    self.s["catalog"][kind][int(index)] = item
            elif action == "move_catalog":
                kind, index, direction = payload.get("kind"), int(payload.get("index", -1)), int(payload.get("direction", 0))
                if kind != "geo" or direction not in (-1, 1) or not 0 <= index < len(self.s["catalog"][kind]) or not 0 <= index + direction < len(self.s["catalog"][kind]):
                    raise ValueError("Ongeldige speelvolgorde")
                items = self.s["catalog"][kind]
                items[index], items[index + direction] = items[index + direction], items[index]
            elif action == "delete_catalog":
                kind, index = payload.get("kind"), int(payload.get("index", -1))
                if kind not in KINDS or not 0 <= index < len(self.s["catalog"][kind]):
                    raise ValueError("Content niet gevonden")
                self.s["catalog"][kind].pop(index)
            elif action == "schedule":
                order = payload.get("schedule")
                if not isinstance(order, list) or any(x not in KINDS for x in order) or len(order) > 200:
                    raise ValueError("Ongeldig speelschema")
                self.s["schedule"] = order
                self.s["cursor"] = min(self.s["cursor"], len(order))
            elif action == "player":
                pid = payload.get("id")
                p = next((p for p in self.s["players"] if p["id"] == pid), None)
                if not p:
                    raise ValueError("Speler niet gevonden")
                if "name" in payload:
                    p["name"] = str(payload["name"]).strip()[:30]
                if "photo" in payload:
                    p["photo"] = str(payload["photo"])[:300]
                if "instagram" in payload:
                    p["instagram"] = {k: max(0, int(payload["instagram"].get(k, 0))) for k in ("followers", "following", "posts")}
                if "budget" in payload:
                    if c and c["phase"] not in ("results", "awards"):
                        raise ValueError("Wijzig budget tussen rondes")
                    p["budget"] = max(0, min(10000, int(payload["budget"])))
            elif action == "add_player":
                if c and c["phase"] not in ("results", "awards"):
                    raise ValueError("Voeg spelers tussen rondes toe")
                if len(self.s["players"]) >= 10:
                    raise ValueError("Maximaal 10 spelers")
                name = str(payload.get("name", "Speler")).strip()[:30]
                if not name or any(normalized(p["name"]) == normalized(name) for p in self.s["players"]):
                    raise ValueError("Kies een unieke spelersnaam")
                self.s["players"].append(new_player(name, self.s["settings"]["budget"], claimable=True))
            elif action == "delete_player":
                if c and c["phase"] not in ("results", "awards"):
                    raise ValueError("Verwijder spelers tussen rondes")
                self.s["players"] = [p for p in self.s["players"] if p["id"] != payload.get("id")]
            elif action == "seed_bots":
                if self.s.get("mode", "test") != "test":
                    raise ValueError("Bots zijn alleen in de testmodus beschikbaar")
                if c and c["phase"] not in ("results", "awards"):
                    raise ValueError("Voeg testspelers tussen rondes toe")
                existing = {normalized(p["name"]) for p in self.s["players"]}
                for name in TEST_NAMES:
                    if len(self.s["players"]) >= 10:
                        break
                    if normalized(name) not in existing:
                        self.s["players"].append(new_player(name, self.s["settings"]["budget"], True))
            elif action == "assignment":
                if not c or c["kind"] != "auction" or c["phase"] != "results" or not c["results"].get("loser"):
                    raise ValueError("Geen afgeronde veiling")
                pid = payload.get("id")
                if pid not in c["results"]["bids"] or c["results"].get("singalong"):
                    raise ValueError("Deze speler kan de opdracht niet overnemen")
                old = c["results"]["loser"]
                if old != pid:
                    before_winners = auction_winner_ids(c["results"]["bids"], old)
                    after_winners = auction_winner_ids(c["results"]["bids"], pid)
                    old_p = next(p for p in self.s["players"] if p["id"] == old)
                    new_p = next(p for p in self.s["players"] if p["id"] == pid)
                    old_bid, new_bid = c["results"]["bids"][old], c["results"]["bids"][pid]
                    if old_p["budget"] < old_bid:
                        raise ValueError("Onvoldoende budget voor deze correctie")
                    old_p["budget"] -= old_bid
                    old_p["stats"]["spent"] += old_bid
                    new_p["budget"] += new_bid
                    new_p["stats"]["spent"] -= new_bid
                    old_p["stats"]["auctions"] -= 1
                    new_p["stats"]["auctions"] += 1
                    for player in self.s["players"]:
                        if player["id"] in before_winners - after_winners:
                            player["stats"]["auction_wins"] = player["stats"].get("auction_wins", 0) - 1
                        if player["id"] in after_winners - before_winners:
                            player["stats"]["auction_wins"] = player["stats"].get("auction_wins", 0) + 1
                    c["results"]["loser"] = pid
                    c["results"]["auction_winners"] = sorted(after_winners)
                    if self.s["history"] and self.s["history"][-1]["id"] == c["id"]:
                        self.s["history"][-1]["results"]["loser"] = pid
                        self.s["history"][-1]["results"]["auction_winners"] = sorted(after_winners)
            elif action == "auction_choice":
                if not c or c["kind"] != "auction" or c["phase"] != "results" or not c["results"].get("loser"):
                    raise ValueError("Geen afgeronde veiling")
                choice = payload.get("choice")
                if choice != "accept":
                    raise ValueError("Ongeldige opdrachtkeuze")
                c["results"]["choice"] = choice
                if self.s["history"] and self.s["history"][-1]["id"] == c["id"]:
                    self.s["history"][-1]["results"]["choice"] = choice
            elif action == "change_task":
                if not c or c["kind"] != "auction" or c["phase"] != "results" or not c["results"].get("loser"):
                    raise ValueError("Geen afgeronde veiling")
                task = str(payload.get("text", "")).strip()[:500]
                if not task:
                    raise ValueError("Vul een opdracht in")
                c["content"]["text"] = task
                c["content"].pop("alternative", None)
            elif action == "correct_score":
                p = next((p for p in self.s["players"] if p["id"] == payload.get("id")), None)
                if not p:
                    raise ValueError("Speler niet gevonden")
                score = float(payload.get("score", 0))
                if not math.isfinite(score) or not score.is_integer() or score < 0 or score > 1e6:
                    raise ValueError("Ongeldig aantal verdiende slokken")
                delta = int(score) - p["stats"].get("sips_earned", 0)
                if p["budget"] + delta < 0:
                    raise ValueError("Correctie zou een negatief slokkenbudget geven")
                p["stats"]["sips_earned"] = int(score)
                p["score"] = int(score)
                p["budget"] += delta
            elif action == "awards":
                self.s["awards_stage"] = min(len(self.award_steps())-1, self.s["awards_stage"] + 1)
            elif action == "awards_reset":
                self.s["awards_stage"] = -1
            elif action == "new_session":
                old_catalog, old_settings, old_token = self.s["catalog"], self.s["settings"], self.s["host_token"]
                self.s = default_state()
                self.s["catalog"], self.s["settings"], self.s["schedule"] = old_catalog, old_settings, schedule()
                self.s["host_token"] = old_token
            elif action == "start_christmas":
                old_catalog, old_settings, old_token, old_room = self.s["catalog"], self.s["settings"], self.s["host_token"], self.s["room"]
                self.s = default_state()
                while self.s["room"] == old_room:
                    self.s = default_state()
                self.s["catalog"], self.s["settings"], self.s["schedule"] = old_catalog, old_settings, schedule()
                self.s["settings"]["budget"] = START_SIPS
                self.s["host_token"] = old_token
                self.s["mode"] = "live"
            elif action == "import":
                data = payload.get("data", {})
                if not isinstance(data, dict):
                    raise ValueError("Ongeldig importbestand")
                if "players" in data:
                    if c and c["phase"] not in ("results", "awards"):
                        raise ValueError("Importeer spelers tussen rondes")
                    roster = data["players"]
                    if not isinstance(roster, list) or len(roster) > 10:
                        raise ValueError("Importeer maximaal tien spelers")
                    for person in roster:
                        if not isinstance(person, dict) or not str(person.get("name", "")).strip():
                            raise ValueError("Iedere speler heeft een naam nodig")
                for kind, items in data.get("catalog", {}).items():
                    if kind in KINDS and isinstance(items, list):
                        for item in items[:100]:
                            validate_content(kind, item)
                for kind, items in data.get("catalog", {}).items():
                    if kind in KINDS and isinstance(items, list):
                        self.s["catalog"][kind] = [{key: value for key, value in item.items() if key != "alternative"} for item in items[:100]] if kind == "auction" else items[:100]
                if isinstance(data.get("schedule"), list):
                    self.s["schedule"] = [k for k in data["schedule"] if k in KINDS][:200]
                if isinstance(data.get("players"), list):
                    for person in data["players"]:
                        name = str(person["name"]).strip()[:30]
                        existing = next((p for p in self.s["players"] if normalized(p["name"]) == normalized(name)), None)
                        if not existing:
                            if len(self.s["players"]) >= 10:
                                raise ValueError("Maximaal twaalf spelers")
                            existing = new_player(name, self.s["settings"]["budget"], claimable=True)
                            self.s["players"].append(existing)
                        existing["photo"] = str(person.get("photo", ""))[:300]
                        source = person.get("instagram", {})
                        existing["instagram"] = {key: max(0, int(source.get(key, 0))) for key in ("followers", "following", "posts")}
                if isinstance(data.get("settings"), dict):
                    incoming = data["settings"]
                    if "budget" in incoming and 0 <= int(incoming["budget"]) <= 10000:
                        self.s["settings"]["budget"] = int(incoming["budget"])
                    if isinstance(incoming.get("points"), list) and len(incoming["points"]) == 6:
                        points = [float(x) for x in incoming["points"]]
                        if all(math.isfinite(x) and 0 <= x <= 1000 for x in points):
                            self.s["settings"]["points"] = points
                    if isinstance(incoming.get("timers"), dict):
                        self.s["settings"]["timers"].update({k: max(20, int(v)) if k == "reaction" else int(v) for k, v in incoming["timers"].items() if k in KINDS and k != "perfect20" and 5 <= int(v) <= 300})
                    self.s["settings"]["timers"]["perfect20"] = 35
                    self.s["settings"]["timers"]["memory"] = MEMORY_VIEW + MEMORY_ANSWER
                    if isinstance(incoming.get("series_rounds"), dict):
                        geo_count = int(incoming["series_rounds"].get("geo", 8))
                        if 1 <= geo_count <= len(self.s["catalog"]["geo"]):
                            self.s["settings"]["series_rounds"]["geo"] = geo_count
            else:
                raise ValueError("Onbekende actie")
            self._save()
