"""Editable example content for DE AAPJES. Imported into SQLite on first launch."""
import json
from datetime import date, datetime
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

COUNTS = {"auction": 15, "perfect20": 2, "rebus": 3, "higherlower": 1,
          "reaction": 2, "memory": 2, "closest": 3, "minority": 1, "geo": 1}

def schedule():
    remaining = COUNTS.copy()
    original = ["auction", "perfect20", "auction", "rebus", "auction", "higherlower",
             "auction", "reaction", "auction", "memory", "auction", "closest",
             "auction", "minority", "auction", "geo", "auction", "higherlower",
             "auction", "rebus", "auction", "closest", "auction", "minority",
             "auction", "geo", "auction", "perfect20", "auction", "higherlower",
             "rebus", "reaction", "memory", "closest", "minority", "geo",
             "higherlower", "higherlower"]
    seen_series = set()
    order = []
    for kind in original:
        if kind in ("higherlower", "minority", "geo"):
            if kind in seen_series:
                continue
            seen_series.add(kind)
        order.append(kind)
    assert len(order) == 30
    for kind in order:
        remaining[kind] -= 1
    assert all(value == 0 for value in remaining.values())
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
        {"title": "Het kersttoostje", "text": "Breng een dramatische kersttoost uit alsof je een Oscar wint.", "alternative": "Doe het met een glas water of zonder drankje."},
        {"title": "De aap uit de mouw", "text": "Vertel een onschuldig gênant verhaal over jezelf.", "alternative": "Laat de groep een fictief verhaal verzinnen dat je voorleest."},
        {"title": "Kerstkaraoke", "text": "Zing het refrein van een kerstlied met volle overtuiging.", "alternative": "Hum het refrein als stille disco."},
        {"title": "De butler", "text": "Serveer de volgende ronde snacks met een chic accent.", "alternative": "Deel complimenten uit alsof je een butler bent."},
        {"title": "Foute kersttrui", "text": "Geef een modeshow van 20 seconden met wat je nu draagt.", "alternative": "Geef iemand anders een modeshowcommentaar."},
    ],
    "perfect20": [{"title": "De klok liegt niet"}],
    "rebus": [
        {"title": "Rebus 1", "clue": "🌲 + 🎄 + 🍽️", "image": "", "answers": ["kerstdiner", "kerst diner"]},
        {"title": "Rebus 2", "clue": "🐒 + 🏠", "image": "", "answers": ["apenhuis", "apen huis"]},
        {"title": "Rebus 3", "clue": "❄️ + 👨", "image": "", "answers": ["sneeuwman", "sneeuw man"]},
    ],
    "higherlower": INSTAGRAM_ACCOUNTS,
    "reaction": [{"title": "Wacht op groen"}],
    "memory": [{"title": "De Aapjes-geheugentest", "items": ["Lowlands", "Mallorca", "Scoop", "Woeste", "Melanie", "Skate Cafe", "Gay", "Stripper", "Portugal", "Gogetter", "Latjetrap", "DOB", "Meester Nick", "Meester Menno", "Nigger", "360 No Scope", "Poker", "Beverbende", "21 Diner"]}],
    "closest": [
        {"title": "Tijd voor een schatting", "question": "Hoeveel seconden zitten er in één week?", "answer": 604800, "unit": "seconden", "source": "7 × 24 × 60 × 60"},
        {"title": "De kalender", "question": "Hoeveel minuten zitten er in een niet-schrikkeljaar?", "answer": 525600, "unit": "minuten", "source": "365 × 24 × 60"},
        {"title": "De afstand", "question": "Hoeveel meter is een officiële marathon?", "answer": 42195, "unit": "meter", "source": "42,195 km"},
        {"title": "De Aapjes-groepsapp", "question": "Hoeveel dagen bestaat de Aapjes-groepsapp vandaag?", "answer": (amsterdam_today() - date(2022, 6, 20)).days, "unit": "dagen", "source": "Opgericht op 20 juni 2022; berekend op de speeldatum", "date_origin": "2022-06-20"},
        {"title": "Alle Snapscores bij elkaar", "question": "Wat is de gezamenlijke Snapscore van alle Aapjes?", "answer": 2059976, "unit": "punten", "source": "Spelantwoord opgegeven door de host"},
        {"title": "Lowlands 2026", "question": "Hoeveel bezoekers waren er in 2026 op Lowlands?", "answer": 60500, "unit": "bezoekers", "source": "Spelantwoord opgegeven door de host"},
        {"title": "Een XTC-pil", "question": "Hoeveel calorieën zitten er volgens ons spelantwoord in een XTC-pil?", "answer": 0, "unit": "calorieën", "source": "Spelantwoord opgegeven door de host"},
        {"title": "Hemelsbreed", "question": "Hoeveel kilometer is het hemelsbreed van Maastricht naar Nigtevecht?", "answer": 165, "unit": "kilometer", "source": "Spelantwoord opgegeven door de host"},
    ],
    "minority": [
        {"title": "XTC vs. MDMA", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["XTC", "MDMA"], "images": ["/bronmateriaal/minority/xtc-pillen.jpg", "/bronmateriaal/minority/mdma-poeder.jpg"]},
        {"title": "Mims vs. Fleur", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Mims", "Fleur"], "images": ["/bronmateriaal/minority/mims.jpg", "/bronmateriaal/minority/fleur.jpg"]},
        {"title": "Shaffy vs. Pinko", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Shaffy", "Pinko"], "images": ["/bronmateriaal/minority/shaffy-kersttrui.jpg", "/bronmateriaal/minority/pinko-tong.jpg"]},
        {"title": "Rob van Nood vs. Adne", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Rob van Nood", "Adne"], "images": ["/bronmateriaal/minority/rob-van-nood.jpg", "/bronmateriaal/minority/adne-rugzak.jpg"]},
        {"title": "Prr Prr Patapim vs. Tum Tum Tum Sahur", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Prr Prr Patapim", "Tum Tum Tum Sahur"], "images": ["/bronmateriaal/minority/prr-prr-patapim.webp", "/bronmateriaal/minority/tum-tum-tum-sahur.jpg"]},
        {"title": "Feyenoord vs. Ajax", "question": "Welke optie kiezen volgens jou de minste spelers?", "options": ["Feyenoord", "Ajax"], "images": ["/bronmateriaal/minority/feyenoord.png", "/bronmateriaal/minority/ajax.png"]},
    ],
    "geo": [
        {"title": "Waar is dit?", "image": "/assets/geo-paris.svg", "hint": "Een beroemde Europese hoofdstad", "location": "Parijs, Frankrijk", "lat": 48.85837, "lng": 2.29448},
        {"title": "Waar is dit?", "image": "/assets/geo-amsterdam.svg", "hint": "Een bekende stad in Nederland", "location": "Amsterdam, Nederland", "lat": 52.37317, "lng": 4.89066},
        {"title": "Waar is dit?", "image": "/assets/geo-barcelona.svg", "hint": "Zon, zee en Spaanse tapas", "location": "Barcelona, Spanje", "lat": 41.40363, "lng": 2.17436},
        {"title": "Waar is dit?", "image": "/assets/geo-london.svg", "hint": "Een oude stad aan een rivier", "location": "Londen, Verenigd Koninkrijk", "lat": 51.50073, "lng": -0.12462},
        {"title": "Waar is dit?", "image": "/assets/geo-rome.svg", "hint": "Ruïnes en eeuwen geschiedenis", "location": "Rome, Italië", "lat": 41.89021, "lng": 12.49223},
        {"title": "Waar is dit?", "image": "/assets/geo-newyork.svg", "hint": "Een stad die nooit slaapt", "location": "New York, Verenigde Staten", "lat": 40.68925, "lng": -74.0445},
        {"title": "Waar is dit?", "image": "/assets/geo-tokyo.svg", "hint": "Een grote stad in Oost-Azië", "location": "Tokio, Japan", "lat": 35.65858, "lng": 139.74543},
        {"title": "Waar is dit?", "image": "/assets/geo-sydney.svg", "hint": "Een haven aan de andere kant van de wereld", "location": "Sydney, Australië", "lat": -33.85678, "lng": 151.2153},
    ],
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
                        "image": "", "video": row["video"], "location": row["adres"],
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

DEFAULT_TIMERS = {"auction": 30, "perfect20": 35, "rebus": 40, "higherlower": 10,
                  "reaction": 25, "memory": 80, "closest": 30, "minority": 25, "geo": 40}
