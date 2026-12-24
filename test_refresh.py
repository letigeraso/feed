"""Offline tests: python -m unittest."""
import contextlib
import datetime as dt
import io
import json
import os
import shutil
import tempfile
import unittest

import refresh as R

HERE = os.path.dirname(os.path.abspath(__file__))


class Test(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        shutil.copytree(os.path.join(HERE, "catalog"), os.path.join(self.root, "catalog"))
        self.day = dt.date(2030, 1, 1)
        self.start = self.rows()

    def rows(self):
        out = {}
        for t in os.listdir(os.path.join(self.root, "catalog")):
            for f in os.listdir(os.path.join(self.root, "catalog", t)):
                with open(os.path.join(self.root, "catalog", t, f), encoding="utf-8") as h:
                    out[f"{t}/{f[:-5]}"] = json.load(h)["metas"]
        return out

    def run_day(self, finds):
        with contextlib.redirect_stdout(io.StringIO()):
            R.main(self.root, finds, self.day.isoformat())
        self.day += dt.timedelta(days=1)
        return {r: [m["id"] for m in ms] for r, ms in self.rows().items()}

    def finds(self, n=300):
        return {r: [{"id": f"tt99{a:02d}{i:04d}", "name": "N", "type": "movie" if r.startswith("all") else r.split("/")[0]}
                    for i in range(n)] for a, r in enumerate(self.start) if r != "all/ryan-unfinished"}

    def test_thirty_days_of_new_titles(self):
        finds, ever = self.finds(), {r: {m["id"] for m in ms} for r, ms in self.start.items()}
        original = {r: set(ids) for r, ids in ever.items()}
        before = {r: [m["id"] for m in ms] for r, ms in self.start.items()}
        for _ in range(30):
            after = self.run_day(finds)
            for r, ids in after.items():
                self.assertEqual(len(ids), len(set(ids)))
                self.assertLessEqual(original[r], set(ids))
                self.assertFalse(set(ids[:10]) & set(before[r][:10]), r)
                self.assertEqual(len(set(ids) - ever[r]), 0 if r == "all/ryan-unfinished" else 5, r)
                self.assertLessEqual(len(ids), len(original[r]) + 5 * R.KEEP_DAYS)
                ever[r] |= set(ids)
            before = after

    def test_no_finds_still_rotates(self):
        after = self.run_day({})
        for r, ids in after.items():
            self.assertEqual(sorted(ids), sorted(m["id"] for m in self.start[r]))
            self.assertNotEqual(ids[0], self.start[r][0]["id"])

    def test_second_run_in_a_day_changes_nothing(self):
        first = self.run_day(self.finds())
        self.day -= dt.timedelta(days=1)
        self.assertEqual(self.run_day(self.finds()), first)

    def test_bad_or_known_finds_are_ignored(self):
        row = "movie/ryan-horror"
        known = self.start["movie/ryan-romps"][0]["id"]
        after = self.run_day({row: [{"id": "../x", "type": "movie", "name": "a"}, {"id": known, "type": "movie", "name": "b"},
                                    {"id": "tt99999999", "type": "series", "name": "c"}]})
        self.assertEqual(len(after[row]), len(self.start[row]))


if __name__ == "__main__":
    unittest.main()
