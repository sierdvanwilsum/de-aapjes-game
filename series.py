"""Rules shared by the multi-question party games."""
from copy import deepcopy
from math import isfinite

SERIES_KINDS = {"higherlower", "minority", "geo", "closest"}
GEO_TIMEOUT_KM = 20040.0  # More than the greatest possible surface distance on Earth.
INSTAGRAM_ORDER = (
    "semknopjes_", "maartenoh", "reyer.vb", "willemnicolaas_", "ties.keijzer",
    "rijkharmsen", "larskeijzerr", "bramsijbesma_", "goos.vm", "david._11", "sierd.vw",
)

def higherlower_sequence(accounts):
    """Play the approved shared account order, then any later additions."""
    valid = []
    seen = set()
    for account in accounts:
        try:
            followers = int(account["followers"])
        except (KeyError, TypeError, ValueError):
            continue
        identity = str(account.get("username") or account.get("name") or "").casefold()
        if followers < 0 or not identity or identity in seen:
            continue
        seen.add(identity)
        valid.append(deepcopy(account))
    if len(valid) < 2:
        raise ValueError("Voeg minstens twee accounts met verschillende volgeraantallen toe")
    rank = {username: index for index, username in enumerate(INSTAGRAM_ORDER)}
    ordered = sorted(valid, key=lambda account: (rank.get(str(account.get("username", "")).casefold(), len(rank)), int(account["followers"])))
    if any(int(a["followers"]) == int(b["followers"]) for a, b in zip(ordered, ordered[1:])):
        raise ValueError("Twee opeenvolgende Instagram-accounts hebben evenveel volgers")
    gaps = [abs(int(b["followers"]) - int(a["followers"])) for a, b in zip(ordered, ordered[1:])]
    rewards = {key: accounts[0][key] for key in ("reward_first", "reward_second", "reward_third", "penalty_last", "other_consequences") if accounts[0].get(key)}
    return [{"title": "Volgersduel", **rewards, "first": deepcopy(a), "second": deepcopy(b),
             "difficulty_gap": gap} for a, b, gap in zip(ordered, ordered[1:], gaps)]

def normalized(value):
    import unicodedata
    plain = unicodedata.normalize("NFKD", str(value).casefold())
    return "".join(c for c in plain if c.isalnum() and not unicodedata.combining(c))

def one_edit_apart(a, b):
    if abs(len(a) - len(b)) > 1:
        return False
    i = j = differences = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i += 1; j += 1
        else:
            differences += 1
            if differences > 1:
                return False
            if len(a) > len(b):
                i += 1
            elif len(a) < len(b):
                j += 1
            else:
                i += 1; j += 1
    return differences + (len(a)-i) + (len(b)-j) <= 1

def memory_labels(content):
    labels = []
    for item in content.get("items", []):
        options = [part.strip() for part in str(item).split("|") if part.strip()]
        if options:
            labels.append((options[0], options))
    for card in content.get("cards", []):
        name = str(card.get("label", "")).strip()
        if name:
            labels.append((name, [name] + [str(alias) for alias in card.get("aliases", [])]))
    return labels

def memory_results(answers, content):
    labels = memory_labels(content)
    aliases = [(canonical, normalized(alias)) for canonical, options in labels for alias in options]
    counted = set()
    responses = []
    for raw in answers or []:
        key = normalized(raw)
        exact = [canonical for canonical, alias in aliases if key and key == alias]
        if exact:
            match = exact[0]
        elif len(key) >= 5:
            fuzzy = {canonical for canonical, alias in aliases if len(alias) >= 5 and one_edit_apart(key, alias)}
            match = next(iter(fuzzy)) if len(fuzzy) == 1 else None
        else:
            match = None
        duplicate = bool(match and match in counted)
        correct = bool(match and not duplicate)
        if correct:
            counted.add(match)
        responses.append({"value": str(raw), "correct": correct, "duplicate": duplicate,
                          "matched": match if match else None})
    return {"responses": responses, "matched": sorted(counted), "forgotten": [name for name, _ in labels if name not in counted], "count": len(counted), "total": len(labels)}

def rank_values(values, score_config, reverse=True):
    """Rank numeric or tuple metrics; missing values always rank last."""
    def key(player_id):
        value = values[player_id]
        if value is None:
            return (1,)
        parts = value if isinstance(value, tuple) else (value,)
        return (0,) + tuple(-float(part) if reverse else float(part) for part in parts)
    ordered = sorted(values, key=key)
    result = {}
    i = 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and values[ordered[j]] == values[ordered[i]]:
            j += 1
        points = [score_config[-1] if rank == len(ordered)-1 else score_config[min(rank, len(score_config)-2)]
                  for rank in range(i, j)]
        shared = round(sum(points) / len(points), 2)
        for player_id in ordered[i:j]:
            result[player_id] = {"rank": i+1, "points": shared}
        i = j
    return result
