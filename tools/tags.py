import collections, json
from game_files import Game
from game_sounds import Reader
from card_links import read_tables
reader = Reader(Game())
file = reader.one("dbf.unity3d")
tables = read_tables(file)
print("RUNES", len(tables.runes), list(tables.runes.items())[:5], tables.runes.get("RLK_086"))
rows = {}
for tree in file.scripts({"CARD", "CARD_TAG"}):
    rows[tree["m_Name"]] = next(r for r in tree.values() if isinstance(r, list))
card = next(c for c in rows["CARD"] if c["m_noteMiniGuid"] == "RLK_086")
print("CARD", json.dumps(card)[:1500])
print("TAGS", json.dumps([t for t in rows["CARD_TAG"] if t["m_cardId"] == card["m_ID"]])[:3000])
print("COUNT", collections.Counter(t["m_tagId"] for t in rows["CARD_TAG"] if 2190 <= t["m_tagId"] <= 2200))
