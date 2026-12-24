"""Daily refresh: rotate every row and add titles the feed has not shown before.

New titles come from feed-finds.json, which the for-you-stremio repository rebuilds daily.
Added titles stay for KEEP_DAYS, then make way for newer ones. The original titles always stay.
Run by .github/workflows/refresh.yml.
"""
import datetime as dt
import glob
import json
import os
import re
import urllib.request

FINDS = "https://letigeraso.github.io/for-you-stremio/feed-finds.json"
STEP = 10         # titles that move from the front to the back each day
NEW = 5           # titles added to each row each day
KEEP_DAYS = 8     # how long an added title stays
REMEMBER = 180    # days before an added title may come back


def rotate(metas):
    n = min(STEP, len(metas) // 2)  # short rows swap half
    return metas[n:] + metas[:n]


def refresh(metas, row, finds, added, shown, today):
    """`added` maps this row's added ids to dates; `shown` holds every id the feed may not add."""
    expired = {i for i, d in added.items() if (dt.date.fromisoformat(today) - dt.date.fromisoformat(d)).days >= KEEP_DAYS}
    metas = rotate([m for m in metas if m["id"] not in expired])
    types = ("movie", "series") if row.startswith("all/") else (row.split("/")[0],)
    new = [m for m in finds if re.fullmatch(r"tt\d+", m.get("id", "")) and m.get("type") in types
           and m.get("name") and m["id"] not in shown][:NEW]
    for n, m in enumerate(new):
        metas.insert(n * 2, m)  # every other place, starting with the first
        added[m["id"]] = today
        shown.add(m["id"])
    return metas


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def fetch():
    try:
        with urllib.request.urlopen(FINDS, timeout=30) as r:
            finds = json.load(r)
        if (dt.date.today() - dt.date.fromisoformat(finds["built"])).days > 3:
            print(f"::warning::New titles were last found on {finds['built']}. Check the for-you-stremio job.")
        return finds["rows"]
    except Exception as e:
        print(f"::warning::Could not get new titles ({type(e).__name__}), so rows were only rotated.")
        return {}


def main(root, finds, today):
    state_path = os.path.join(root, "added.json")
    state = load(state_path, {"last": "", "rows": {}})
    if state["last"] == today:
        print("Already refreshed today.")
        return
    cutoff = (dt.date.fromisoformat(today) - dt.timedelta(days=REMEMBER)).isoformat()
    added = {r: {i: d for i, d in ids.items() if d >= cutoff} for r, ids in state["rows"].items()}
    rows = {}
    for path in sorted(glob.glob(os.path.join(root, "catalog", "*", "*.json"))):
        kind, name = path.replace("\\", "/").split("/")[-2:]
        rows[f"{kind}/{name[:-5]}"] = (path, load(path, None))
    shown = {m["id"] for _, d in rows.values() for m in d["metas"]} | {i for ids in added.values() for i in ids}
    for row, (path, data) in rows.items():
        data["metas"] = refresh(data["metas"], row, finds.get(row, []), added.setdefault(row, {}), shown, today)
        save(path, data)
        new = [m["name"] for m in data["metas"] if added[row].get(m["id"]) == today]
        print(f"{row}: {len(data['metas'])} titles, new today: {', '.join(new) or 'none'}")
    save(state_path, {"last": today, "rows": {r: ids for r, ids in added.items() if ids}})


if __name__ == "__main__":
    main(os.path.dirname(os.path.abspath(__file__)), fetch(), dt.date.today().isoformat())
