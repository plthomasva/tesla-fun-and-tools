"""Analyze TeslaCam SentryClips and SavedClips event.json metadata."""
import argparse
import json
from collections import Counter
from pathlib import Path

EXPECTED_SUBDIRS = ("SentryClips", "SavedClips")


def analyze_folder(folder_name: str, folder: Path) -> None:
    """Analyze all event.json files under a single TeslaCam subdirectory."""
    if not folder.is_dir():
        print(f"{folder_name}: not found")
        return

    events = list(folder.rglob("event.json"))
    print(f"\n=== {folder_name} ({len(events)} event.json files) ===")
    if not events:
        print("No event.json files found.")
        return

    reasons: Counter[str] = Counter()
    cameras: Counter[str] = Counter()
    cities: Counter[str] = Counter()
    samples: dict[str, dict[str, object]] = {}

    for ej in events:
        try:
            data = json.loads(ej.read_text(encoding="utf-8"))
        except Exception as e:
            reasons[f"parse_error:{e}"] += 1
            continue

        if not isinstance(data, dict):
            reasons["parse_error:expected JSON object"] += 1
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

    print("Reasons:", dict(reasons.most_common()))
    print("Cameras:", dict(cameras.most_common()))
    print("Top Cities:", dict(cities.most_common(8)))
    print("Sample per reason:")
    for r, s in samples.items():
        print(f"  {r}: {s}")


def analyze_teslacam(root: Path) -> int:
    """Analyze expected TeslaCam subdirectories under root gracefully."""
    if not root.is_dir():
        print(f"TeslaCam root not found: {root}")
        return 0

    for folder_name in EXPECTED_SUBDIRS:
        analyze_folder(folder_name, root / folder_name)
    decrypted = root / "DecryptedClips"
    if decrypted.is_dir():
        analyze_folder("DecryptedClips", decrypted)
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for TeslaCam metadata analysis."""
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=r"D:\TeslaCam", help="Path to TeslaCam folder")
    args = parser.parse_args(argv)
    return analyze_teslacam(Path(args.root))


if __name__ == "__main__":
    raise SystemExit(main())
