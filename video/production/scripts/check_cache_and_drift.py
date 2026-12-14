"""Inspect the film capture cache and measure native versus transcript word drift."""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT.parent / ".cache" / "film-lab" / "capture.sqlite"
VOICE = ROOT / "project" / "assets" / "audio" / "narration"

db = sqlite3.connect(DB)
tables = [row[0] for row in db.execute("select name from sqlite_master where type='table'")]
print("tables:", tables)
for name in ("candles", "pools", "fetch_log"):
    if name in tables:
        cols = [row[1] for row in db.execute(f"pragma table_info({name})")]
        print(name, "cols:", cols)
        if name == "candles":
            for row in db.execute(
                "select pool_id, timeframe, count(*), min(ts), max(ts) from candles group by pool_id, timeframe"
            ):
                print("  ", row)

worst = []
for index in range(1, 7):
    words = json.loads((VOICE / f"braith-0{index}.words.json").read_text())
    transcript = json.loads((VOICE / f"braith-0{index}.transcript.json").read_text())["words"]
    pairs = list(zip(words, transcript))
    if len(words) != len(transcript):
        print(f"braith-0{index}: token count differs native={len(words)} transcript={len(transcript)}")
    for a, b in pairs:
        worst.append((abs(float(a["start"]) - float(b["start"])), index, a["word"], float(a["start"]), float(b["start"])))

worst.sort(reverse=True)
print("largest drift:", [tuple(round(x, 3) if isinstance(x, float) else x for x in row) for row in worst[:6]])
print("word count:", len(worst))
