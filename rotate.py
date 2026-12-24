"""Move the first titles of every row to the back, so different ones lead each day.

Run daily by .github/workflows/rotate.yml. Titles are only reordered, never added or removed.
"""
import glob
import json
import os

STEP = 10  # titles that change at the front each day


def rotate(metas):
    n = min(STEP, len(metas) // 2)  # short rows swap half
    return metas[n:] + metas[:n]


def main(root):
    for path in sorted(glob.glob(os.path.join(root, "catalog", "*", "*.json"))):
        with open(path, encoding="utf-8") as f:
            row = json.load(f)
        row["metas"] = rotate(row["metas"])
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(row, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(os.path.dirname(os.path.abspath(__file__)))
