"""Analyze TeslaCam SentryClips and SavedClips event.json metadata."""
import argparse
import json
from collections import Counter
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("root", nargs="?", default=r"D:\TeslaCam", help="Path to TeslaCam folder")
args = parser.parse_args()
root = Path(args.root)
for folder_name in ("SentryClips", "SavedClips"):
    folder = root / folder_name
    if not folder.exists():
        print(f"{folder_name}: not found")
        continue
    events = list(folder.rglob("event.json"))
    reasons = Counter()
    cameras = Counter()
    cities = Counter()
    samples = {}
    for ej in events:
        try:
            data = json.loads(ej.read_text(encoding="utf-8"))
        except Exception as e:
            reasons[f"parse_error:{e}"] += 1
            continue
        r = data.get("reason", "unknown")
        c = data.get("camera", "unknown")
        city = data.get("city", "unknown")
        reasons[r] += 1
        cameras[c] += 1
        cities[city] += 1
        if r not in samples:
            samples[r] = {
                "folder": ej.parent.name,
                "timestamp": data.get("timestamp"),
                "city": city,
                "camera": c,
            }

    print(f"\n=== {folder_name} ({len(events)} event.json files) ===")
    print("Reasons:", dict(reasons.most_common()))
    print("Cameras:", dict(cameras.most_common()))
    print("Top Cities:", dict(cities.most_common(8)))
    print("Sample per reason:")
    for r, s in samples.items():
        print(f"  {r}: {s}")
