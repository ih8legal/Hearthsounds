"""Scratch: what card texts and types look like in the public card data."""
import collections, json, re, urllib.request
URL = "https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"
request = urllib.request.Request(URL, headers={"User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"})
cards = json.loads(urllib.request.urlopen(request, timeout=60).read())
print("CARDS", len(cards), sorted(collections.Counter(k for c in cards for k in c).items(), key=lambda x: -x[1]))
print("RACES", collections.Counter(r for c in cards for r in c.get("races", [c["race"]] if "race" in c else [])))
print("RACE NOT IN RACES", sum(1 for c in cards if "race" in c and c["race"] not in c.get("races", [])), sum(1 for c in cards if "races" in c and "race" not in c))
print("SCHOOLS", collections.Counter(c.get("spellSchool") for c in cards if c["type"] == "SPELL"))
odd = [c for c in cards if re.search(r"[@{|]", c.get("text", ""))]
print("ODD", len(odd), "with collectionText", sum("collectionText" in c for c in odd), "others with it", sum("collectionText" in c for c in cards) - sum("collectionText" in c for c in odd))
for c in odd[:400:7]:
    print("  T", json.dumps([c["id"], c["text"], c.get("collectionText")], ensure_ascii=False))
left = [c for c in cards if re.search(r"[@{|]", c.get("collectionText", c.get("text", "")))]
print("LEFT", len(left))
for c in left[:40]:
    print("  L", json.dumps([c["id"], c.get("text"), c.get("collectionText")], ensure_ascii=False))
