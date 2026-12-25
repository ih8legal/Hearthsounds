import collections, json
from build_index import fetch, CARDS_URL
cards = fetch(CARDS_URL)
w = [c for c in cards if c["type"] == "WEAPON"]
print("WEAPONS", collections.Counter((c.get("durability"), c.get("health")) for c in w))
for i in ("RLK_086", "CS2_106", "ICC_828", "CORE_RLK_086"):
    print("CARD", json.dumps(next(c for c in cards if c["id"] == i)))
print("LOCATION", json.dumps(next(c for c in cards if c["type"] == "LOCATION")))
print("HERO", json.dumps([[c["id"], c.get("armor"), c.get("health")] for c in cards if c["type"] == "HERO" and c.get("set") != "HERO_SKINS"]))
