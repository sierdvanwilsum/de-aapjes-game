"""Editable example content for DE AAPJES. Imported into SQLite on first launch."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

def amsterdam_today():
    return datetime.now(ZoneInfo("Europe/Amsterdam")).date()

KINDS = {
    "auction": "The Auction",
    "perfect20": "Perfect 20",
    "rebus": "Rebus Race",
    "higherlower": "Instagram Higher or Lower",
    "reaction": "Reaction Battle",
    "memory": "Memory Madness",
    "closest": "Closest Wins",
    "minority": "Minority Game",
    "geo": "GeoGuessr: De Aapjes Edition",
}

COUNTS = {"auction": 9, "perfect20": 1, "rebus": 1, "higherlower": 1,
          "reaction": 1, "memory": 1, "closest": 1, "minority": 1, "geo": 1}

def schedule():
    games = ["perfect20", "rebus", "higherlower", "geo", "memory", "closest", "minority", "reaction"]
    order = [kind for game in games for kind in ("auction", game)] + ["auction"]
    assert len(order) == 17 and {kind: order.count(kind) for kind in COUNTS} == COUNTS
    return order

# Values transcribed from the eleven screenshots in bronmateriaal/instagram.
# Screenshot URLs stay on the host side until a question is revealed: the
# screenshots themselves include the follower count being guessed.
INSTAGRAM_ACCOUNTS = [
    {"username": "rijkharmsen", "name": "Rijk", "followers": 575, "following": 654, "posts": 7, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2723.jpg"},
    {"username": "goos.vm", "name": "Goos", "followers": 361, "following": 446, "posts": 19, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2724.jpg"},
    {"username": "maartenoh", "name": "Maarten", "followers": 939, "following": 844, "posts": 1, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2725.jpg"},
    {"username": "willemnicolaas_", "name": "willem", "followers": 758, "following": 1352, "posts": 7, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2726.jpg"},
    {"username": "semknopjes_", "name": "Sem Knopjes", "followers": 2000, "following": 1298, "posts": 12, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2727.jpg"},
    {"username": "larskeijzerr", "name": "Lars keijzer", "followers": 580, "following": 543, "posts": 0, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2728.jpg"},
    {"username": "bramsijbesma_", "name": "Bram", "followers": 583, "following": 1189, "posts": 5, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2729.jpg"},
    {"username": "ties.keijzer", "name": "Ties Keijzer", "followers": 634, "following": 698, "posts": 1, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2730.jpg"},
    {"username": "reyer.vb", "name": "Reyer VB", "followers": 732, "following": 791, "posts": 12, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2731.jpg"},
    {"username": "david._11", "name": "David", "followers": 369, "following": 926, "posts": 0, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2732.jpg"},
    {"username": "sierd.vw", "name": "Sierd Van Wilsum", "followers": 447, "following": 526, "posts": 5, "photo": "", "source_image": "/bronmateriaal/instagram/IMG_2733.jpg"},
]
for account in INSTAGRAM_ACCOUNTS:
    account["photo"] = f"/bronmateriaal/instagram/profieluitsneden/{account['username']}.png"

CATALOG = {
    "auction": [
        {"title": "TikTok Challenge", "text": "Maak een TikTok exact na. De speler die de meeste slokken heeft geboden, bepaalt welke TikTok je moet namaken. Je hoeft hem niet te posten.", "alternative": "Speel de TikTok alleen voor de groep na; posten is nooit nodig.", "decider_rule": "Bepaalt welke TikTok wordt nagemaakt."},
        {"title": "Instagram Takeover", "text": "Laat je Instagram-profielfoto voor 24 uur bepalen door de speler die de meeste slokken heeft geboden.", "alternative": "Kies samen een tijdelijke profielfoto zonder je account te wijzigen.", "decider_rule": "Bepaalt de tijdelijke Instagram-profielfoto."},
        {"title": "Restaurant Roulette", "text": "Bel een restaurant dat nog open is om te vertellen dat je .... in je eten hebt gevonden. De Aapjes bepalen samen wat op de puntjes komt.", "alternative": "Speel het telefoongesprek als rollenspel aan tafel, zonder een echt restaurant te bellen."},
        {"title": "Karaoke Solo", "text": "Voer helemaal zelfstandig een volledig karaokenummer naar eigen keuze uit.", "alternative": "Doe een korte, gesproken of geplaybackte versie."},
        {"title": "Shaffy's Snack", "text": "Eet een hondenbrok van Shaffy.", "alternative": "Kies een gewoon eetbaar snackje of sla over."},
        {"title": "Instagram Like Roulette", "text": "De speler die de meeste slokken heeft geboden, kiest een willekeurige Instagram-post die jij met jouw account moet liken.", "alternative": "Wijs een post aan zonder echt te liken.", "decider_rule": "Kiest welke Instagram-post wordt geliket."},
        {"title": "Adje Schoen", "text": "De klassieke Adje Schoen.", "alternative": "Gebruik een schone beker met een alcoholvrije drank, neem rustig een slok of sla over."},
        {"title": "Pink Prison", "text": "Draag het aankomende uur de roze handboeien.", "alternative": "Leg ze naast je neer of draag ze kort zonder vast te zitten."},
        {"title": "Gefeliciteerd!", "text": "Stuur een voice memo in je familiegroep waarin je iemand uitgebreid feliciteert die helemaal niet jarig is.", "alternative": "Spreek de memo alleen voor de groep in zonder hem te versturen."},
    ],
    "perfect20": [{"title": "De klok liegt niet"}],
    "rebus": [{"title": "De originele caption", "clue": "Los de beeldrebus op", "image": "/bronmateriaal/rebus/voetbalrebus.png", "caption_image": "/bronmateriaal/rebus/originele-instagram-caption.png", "answers": ["Bro net uit de bios #captain amarica #sival wat"]}],
    "higherlower": INSTAGRAM_ACCOUNTS,
    "reaction": [{"title": "Wacht op groen"}],
    "memory": [{"title": "De Aapjes-geheugentest", "items": ["Lowlands", "Mallorca", "Scoop", "Woeste", "Melanie", "Skate Cafe", "Gay", "Stripper", "Portugal", "Gogetter", "Latjetrap", "DOB", "Meester Nick", "Meester Menno", "Nigger", "360 No Scope", "Poker", "Beverbende", "21 Diner"]}],
    "closest": [
        {"title": "Nigtevecht naar Maastricht", "question": "Hoeveel kilometer is het hemelsbreed van Nigtevecht naar Maastricht?", "answer": 165, "unit": "kilometer", "source": "Spelantwoord opgegeven door de host"},
        {"title": "Elf Snapscores", "question": "Hoe hoog zijn alle elf Snapscores van De Aapjes bij elkaar opgeteld?", "answer": 2059976, "unit": "punten", "source": "Spelantwoord opgegeven door de host"},
        {"title": "XTC-pil", "question": "Hoeveel calorieën zitten er in een XTC-pil?", "answer": 0, "unit": "calorieën", "source": "Spelantwoord: 0. Dit is een schatvraag, geen gebruiksopdracht."},
        {"title": "Lowlands vorig jaar", "question": "Hoeveel bezoekers had Lowlands afgelopen jaar?", "answer": 60500, "unit": "bezoekers", "source": "Spelantwoord opgegeven door de host"},
    ],
    "minority": [
        {"title": "XTC vs. MDMA", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["XTC", "MDMA"], "images": ["/bronmateriaal/minority/xtc-pillen.jpg", "/bronmateriaal/minority/mdma-poeder.jpg"]},
        {"title": "Mims vs. Fleur", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Mims", "Fleur"], "images": ["/bronmateriaal/minority/mims.jpg", "/bronmateriaal/minority/fleur.jpg"]},
        {"title": "Shaffy vs. Pinko", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Shaffy", "Pinko"], "images": ["/bronmateriaal/minority/shaffy-kersttrui.jpg", "/bronmateriaal/minority/pinko-tong.jpg"]},
        {"title": "Rob van Nood vs. Adne", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Rob van Nood", "Adne"], "images": ["/bronmateriaal/minority/rob-van-nood.jpg", "/bronmateriaal/minority/adne-rugzak.jpg"]},
        {"title": "Prr Prr Patapim vs. Tum Tum Tum Sahur", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Prr Prr Patapim", "Tum Tum Tum Sahur"], "images": ["/bronmateriaal/minority/prr-prr-patapim.webp", "/bronmateriaal/minority/tum-tum-tum-sahur.jpg"]},
        {"title": "Feyenoord vs. Ajax", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Feyenoord", "Ajax"], "images": ["/bronmateriaal/minority/feyenoord.png", "/bronmateriaal/minority/ajax.png"]},
    ],
    "geo": [],
}

def personal_geo_content():
    """Keep supplied video/address matches reviewable and portable as JSON."""
    path = Path(__file__).resolve().parent / "bronmateriaal" / "locaties" / "koppelingen.json"
    if not path.is_file():
        return []
    content = []
    for row in json.loads(path.read_text(encoding="utf-8")):
        located = row.get("lat") is not None and row.get("lng") is not None
        content.append({"title": row["beschrijving"], "hint": "Waar gebeurde dit?",
                        "image": "", "video": row["video"], "local_file": row.get("local_file", ""), "location": row["adres"],
                        "lat": row["lat"] if located else 0, "lng": row["lng"] if located else 0,
                        "needs_pin": not located, "needs_match": row["match"].startswith("onzeker"),
                        "edit_center_lat": row.get("kaartcentrum", [None, None])[0],
                        "edit_center_lng": row.get("kaartcentrum", [None, None])[1],
                        "personal_id": Path(row["video"]).stem,
                        "coordinate_source": row.get("coordinatenbron", "")})
    return content

def merge_personal_geo(existing):
    supplied = personal_geo_content()
    supplied_videos = {item["video"] for item in supplied}
    already_added = [item for item in existing if item.get("video") in supplied_videos]
    present = {item["video"] for item in already_added}
    return already_added + [item for item in supplied if item["video"] not in present] + [
        item for item in existing if item.get("video") not in supplied_videos]

CATALOG["geo"] = merge_personal_geo(CATALOG["geo"])

TEST_NAMES = ["Sem", "Milan", "Bram", "Jurre", "Daan", "Niek", "Cas", "Timo", "Luuk"]

DEFAULT_TIMERS = {"auction": 30, "perfect20": 35, "rebus": 300, "higherlower": 10,
                  "reaction": 25, "memory": 80, "closest": 30, "minority": 25, "geo": 40}
