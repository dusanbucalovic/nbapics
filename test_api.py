"""Offline checks for the stats catalog and video fallback."""

import gzip
import io
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import clips
import stats


class StatsTests(unittest.TestCase):
    def test_catalog(self):
        catalog = stats.catalog()
        self.assertGreaterEqual(len(catalog), 153)
        for name, spec in catalog.items():
            with self.subTest(endpoint=name):
                supplied = {k: "1" for k, v in spec["params"].items() if v == "$required"}
                url = urlsplit(stats.build_url(name, supplied))
                self.assertEqual(url.hostname, "stats.nba.com")
                self.assertEqual(url.path, f"/stats/{name}")
                params = parse_qs(url.query, keep_blank_values=True)
                self.assertEqual(set(params), {k for k, v in spec["params"].items() if v is not None})
                self.assertFalse(any(v.startswith("$") for values in params.values() for v in values))
                self.assertTrue(spec.get("choices", {}).keys() <= spec["params"].keys())

    def test_season_rollover(self):
        spec = stats.catalog()["leaguedashplayerstats"]
        self.assertEqual(stats.defaults(spec, date(2027, 9, 30))["Season"], "2026-27")
        self.assertEqual(stats.defaults(spec, date(2027, 10, 1))["Season"], "2027-28")

    def test_filters_and_required_ids(self):
        with self.assertRaisesRegex(ValueError, "GameID"):
            stats.build_url("boxscoreadvancedv3", {})
        url = stats.build_url("Leaguedashptstats", {"ptmeasuretype": "Drives", "NewFilter": "A&B"})
        params = parse_qs(urlsplit(url).query, keep_blank_values=True)
        self.assertEqual(params["PtMeasureType"], ["Drives"])
        self.assertEqual(params["LeagueID"], ["00"])
        self.assertEqual(params["NewFilter"], ["A&B"])
        self.assertEqual(params["SeasonType"], ["Regular Season"])

    def test_raw_and_nested_response(self):
        with self.assertRaises(ValueError):
            stats.build_url("https://example.org", {}, raw=True)
        url = stats.build_url("futurefeed", {"GameID": "0022600400"}, raw=True)
        self.assertEqual(url, "https://stats.nba.com/stats/futurefeed?GameID=0022600400")
        response = io.BytesIO(gzip.compress(b'{"game":{"extra":[1,2]},"other":[]}'))
        response.headers = {"Content-Encoding": "gzip"}
        with patch.object(stats, "urlopen", return_value=response):
            self.assertEqual(stats.read_json(url), {"game": {"extra": [1, 2]}, "other": []})


class ClipTests(unittest.TestCase):
    game = "0022600400"
    uid = "bd66b05a-03f1-12f6-0b0d-78fcfce68040"
    cdn = f"https://videos.nba.com/nba/pbp/media/2026/12/20/{game}/7/{uid}_1280x720.mp4"

    def result(self, **video):
        play = dict(gi=self.game, ei=7, y=2026, m=12, d=20)
        return {"resultSets": {"Meta": {"videoUrls": [video]}, "playlist": [play]}}

    def test_cdn_retry(self):
        direct = "https://cdn.nba.com/expired.mp4"
        data = self.result(lurl=direct, mediaId=f"NBA_{self.uid}_Jitp_Reach_HD")
        args = SimpleNamespace(game=self.game, event="7", refresh=True, url=False)
        with patch.object(clips, "query", return_value=data), \
                patch.object(clips, "save_clip", side_effect=[OSError("expired"), None]) as save, \
                patch("sys.stdout", io.StringIO()), patch("sys.stderr", io.StringIO()):
            clips.fetch(args)
            self.assertEqual([call.args[0] for call in save.call_args_list], [direct, self.cdn])

    def test_matching_and_placeholder(self):
        with patch.object(clips, "query", return_value=self.result(uuid=self.uid)):
            self.assertEqual(clips.clip_url(self.game, "7"), self.cdn)
            with self.assertRaises(ValueError):
                clips.clip_url(self.game, "8")
        with patch.object(clips, "query", return_value=self.result(uuid=clips.PLACEHOLDER_UUID)):
            with self.assertRaises(ValueError):
                clips.clip_url(self.game, "7")
