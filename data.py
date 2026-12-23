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

START_SIPS = 4
MEMORY_VIEW = 120
MEMORY_ANSWER = 80
INSTAGRAM_SECONDS = 25
WHEEL_OPTIONS = ["👟 Adje Schoen", "-3 biedslokken", "-2 biedslokken", "🔄 Nog een keer draaien"]

SHOT_OPTIONS = (("Shotje voor de quizmaster", 10, "shot_host"),
                ("Zelf aan het Shotjesrad draaien", 10, "shot_self"))
DRINKS = [
    {"id": slug, "name": name, "image": f"/bronmateriaal/shotjesrad/{slug}.png", "stock": stock,
     "weight": 1.25 if slug.startswith("la-trappe-") else 1}
    for slug, name, stock in (
        ("la-trappe-bockbier", "La Trappe Bockbier", 1),
        ("la-trappe-tripel", "La Trappe Tripel", 1),
        ("la-trappe-quadrupel", "La Trappe Quadrupel", 1),
        ("jack-daniels-mini", "Jack Daniel's Tennessee Whiskey Mini", 1),
        ("jagermeister-mini", "Jägermeister Original Mini", 1),
        ("flugel", "Flügel", 1),
        ("martini-rosso", "Martini Rosso", None),
        ("bacardi-carta-blanca", "Bacardi Carta Blanca", None),
        ("absolut-vodka", "Absolut Vodka", None),
        ("kraft-saft-limoncello", "Kraft Saft Limoncello", None),
        ("jagermeister-orange", "Jägermeister Orange", None),
        ("salmari", "Salmari", None),
    )
]
DRINK_IMAGES = {drink["image"] for drink in DRINKS} | {"/bronmateriaal/shotjesrad/la-trappe-dubbel.png"}

FORTUNE_OPTIONS = (
    ("+2 biedslokken", 11.5, "add2"), ("+1 biedslok", 7.5, "add1"),
    ("4 slokken uitdelen", 7.5, "share4"), ("2 slokken uitdelen", 9.5, "share2"),
    ("Joker voor een toekomstige veiling", 0, "joker"),
    ("Hint van de quizmaster", 7.5, "hint"),
    ("Steel 2 biedslokken van een andere Aap", 10, "steal"),
    ("Laat 3 biedslokken van een andere Aap verdwijnen", 15, "remove"),
    ("Helaas, niets gewonnen", 4, "none"), ("Nog een keer draaien", 7.5, "reroll"),
    *SHOT_OPTIONS,
)
MYSTERY_OPTIONS = (
    ("Bankoverval", 15, "heist"), ("€20 cash · decoratieve jackpot", 0, "cash"),
    ("Verlies de helft van je biedslokken", 30, "half"),
    ("De Aapjes kiezen je Instagram-profielfoto voor 24 uur", 10, "photo"),
    ("Adje Schoen", 10, "shoe"),
    (SHOT_OPTIONS[0][0], 15, "shot_host"), (SHOT_OPTIONS[1][0], 20, "shot_self"),
)

SINGALONG_TEXT = "Zing 'If I Tell You' van René Le Blanc en blijf doorzingen wanneer de muziek stilvalt."
MEMORY_ADDITIONS = (
    "Paskie", "club nl", "pontje", "Scoop", "Sanne Blind", "Floortje", "Vijzelgracht",
    "Anne Frank", "Tobacco", "DOB", "Vechtstede", "Roland Holst",
)
MEMORY_LAST = MEMORY_ADDITIONS[-1]


def removed_memory_word(word):
    return str(word).strip().casefold() == "nigger"


def updated_memory_items(items):
    additions = {word.casefold() for word in MEMORY_ADDITIONS}
    return [word for word in items if not removed_memory_word(word) and word.strip().casefold() not in additions] + list(MEMORY_ADDITIONS)


def schedule():
    return ["perfect20", "rebus", "auction", "higherlower", "geo", "auction",
            "memory", "closest", "auction", "minority", "auction", "reaction", "auction"]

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
        {"title": "Pink Prison", "text": "Draag gedurende 35 minuten de roze handboeien, die je op ieder moment zelf kunt losmaken."},
        {"title": "Mystery Auction", "text": "Deze keer wint de HOOGSTE bieder!", "mystery": True},
        {"title": "Mystery Auction", "text": "Deze keer wint de HOOGSTE bieder!", "mystery": True, "mystery_wheel": True},
        {"title": "TikTok Challenge", "text": "Maak een TikTok exact na. De speler die de meeste slokken heeft geboden, bepaalt welke TikTok je moet namaken. Je hoeft hem niet te posten.", "decider_rule": "Bepaalt welke TikTok wordt nagemaakt."},
        {"title": "René Le Blanc Challenge", "text": SINGALONG_TEXT, "singalong": True},
    ],
    "perfect20": [{"title": "De klok liegt niet"}],
    "rebus": [{"title": "De originele caption", "clue": "Los de beeldrebus op", "image": "/bronmateriaal/rebus/voetbalrebus.png", "caption_image": "/bronmateriaal/rebus/originele-instagram-caption.png", "answers": ["Bro net uit de bios #captain amarica #sival wat"]}],
    "higherlower": INSTAGRAM_ACCOUNTS,
    "reaction": [{"title": "Wacht op groen"}],
    "memory": [{"title": "De Aapjes-geheugentest", "items": updated_memory_items(["Lowlands", "Mallorca", "Scoop", "Woeste", "Melanie", "Skate Cafe", "Gay", "Stripper", "Portugal", "Gogetter", "Latjetrap", "DOB", "Meester Nick", "Meester Menno", "360 No Scope", "Poker", "Beverbende", "21 Diner"])}],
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

GEO_REPLACEMENT = {
    "title": "Shotje met slagroom",
    "hint": "Waar gebeurde dit?",
    "image": "",
    "video": "",
    "local_file": "Videos geoguesser /shotje-met-slagroom.mp4",
    "location": "Pau de Pita, R. Cmte. Matoso 76, 8650-357 Sagres, Portugal",
    "lat": 37.008419,
    "lng": -8.9384279,
    "needs_pin": False,
    "needs_match": False,
    "personal_id": "shotje-met-slagroom-pau-de-pita",
    "coordinate_source": "https://www.freguesias.pt/portal/onde_comer_dormir.php?cod=081504&pageNum_comer_dormir=3&totalRows_comer_dormir=16",
}

def replace_recap_geo(items):
    """Replace only the former sixth Recap location; keep all other rounds intact."""
    result = list(items)
    for index, item in enumerate(result):
        if item.get("personal_id") == "copy_88162C3B-9ACB-4870-90A1-ED25C6A6C4A5" or (
            item.get("title") == "Caption: Recap" and "Basisweg 63" in item.get("location", "")
        ):
            result[index] = dict(GEO_REPLACEMENT)
            break
    return result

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
    return replace_recap_geo(content)

def merge_personal_geo(existing):
    supplied = personal_geo_content()
    supplied_videos = {item["video"] for item in supplied}
    already_added = [item for item in existing if item.get("video") in supplied_videos]
    present = {item["video"] for item in already_added}
    return already_added + [item for item in supplied if item["video"] not in present] + [
        item for item in existing if item.get("video") not in supplied_videos]

CATALOG["geo"] = merge_personal_geo(CATALOG["geo"])

TEST_NAMES = ["Sem", "Milan", "Bram", "Jurre", "Daan", "Niek", "Cas", "Timo", "Luuk"]

DEFAULT_TIMERS = {"auction": 30, "perfect20": 35, "rebus": 300, "higherlower": INSTAGRAM_SECONDS,
                  "reaction": 25, "memory": MEMORY_VIEW + MEMORY_ANSWER, "closest": 30, "minority": 25, "geo": 40}
