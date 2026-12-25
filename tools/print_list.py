"""Scratch: put the list of game_art.py into the log."""
import base64, gzip, json
raw = gzip.compress(open("game-art.json", "rb").read(), 9)
text = base64.b64encode(raw).decode()
print("LIST-BEGIN", len(raw))
for i in range(0, len(text), 4000): print(text[i:i + 4000])
print("LIST-END")
