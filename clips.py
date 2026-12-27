"""List NBA plays or fetch a single public MP4 by game and event ID."""

import argparse
import gzip
import hashlib
import json
import re
import sys
from datetime import date
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID


CLIPS = Path(__file__).resolve().parent / "clips"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; nbapics/1.0)",
    "Referer": "https://www.nba.com/",
    "Accept-Language": "en-US,en;q=0.5",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Fetch-Dest": "empty",
}
# The NBA sometimes serves this same unavailable-video MP4 with HTTP 200.
PLACEHOLDER = "afcfdc3190903e3fc13c56c054fa40c39d1775af4a53d40ce040d6a25ea3ad3e"
PLACEHOLDER_UUID = "4549dfbf-fde2-4dcc-8065-afade5ada267"


def stats(endpoint):
    headers = {**HEADERS, "Accept": "application/json, text/plain, */*", "Accept-Encoding": "gzip"}
    request = Request(f"https://stats.nba.com/stats/{endpoint}", headers=headers)
    with urlopen(request, timeout=20) as response:
        data = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    return json.loads(data)


def list_plays(game, search):
    pbp = stats(f"playbyplayv3?EndPeriod=0&GameID={game}&StartPeriod=0")["game"]
    if pbp["gameId"] != game:
        raise ValueError("NBA returned a different game")
    found = False
    for play in pbp["actions"]:
        text = f"{play['teamTricode']} {play['description']}"
        if not play.get("videoAvailable") or search.casefold() not in text.casefold():
            continue
        clock = re.sub(r"PT(\d+)M(\d+).*", r"\1:\2", play["clock"])
        print(f"{play['actionNumber']:>5}  P{play['period']} {clock:>5}  {text}")
        found = True
    if not found:
        print("No matching plays marked for video.", file=sys.stderr)


def clip_url(game, event):
    result = stats(f"videoeventsasset?GameEventID={event}&GameID={game}")["resultSets"]
    for play, video in zip(result["playlist"], result["Meta"]["videoUrls"]):
        if play["gi"] != game or str(play["ei"]) != event:
            continue
        for key in ("lurl", "murl", "surl"):
            url = video.get(key) or ""
            parsed = urlsplit(url)
            if (parsed.scheme == "https" and (parsed.hostname or "").endswith(".nba.com")
                    and parsed.path.lower().endswith(".mp4")):
                return url

        # Recent events carry NBA_<uuid>_Jitp_Reach_HD instead of a direct URL.
        match = re.match(r"NBA_([0-9a-fA-F-]{36})_", video.get("mediaId") or "")
        uid = match[1] if match else video.get("uuid")
        if not uid or uid == PLACEHOLDER_UUID:
            continue
        day = date(int(play["y"]), int(play["m"]), int(play["d"]))
        return (f"https://videos.nba.com/nba/pbp/media/{day:%Y/%m/%d}/"
                f"{game}/{event}/{UUID(uid)}_1280x720.mp4")
    raise ValueError("No public clip available for that event")


def save_clip(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    request = Request(url, headers={**HEADERS, "Accept": "video/mp4, */*"})
    digest = hashlib.sha256()
    with urlopen(request, timeout=30) as response:
        size = response.headers.get("Content-Length")
        first = response.read(64 * 1024)
        if response.status != 200 or first[4:8] != b"ftyp":
            raise ValueError("NBA did not return an MP4")
        temp = NamedTemporaryFile(dir=path.parent, delete=False)
        try:
            with temp:
                block = first
                while block:
                    digest.update(block)
                    temp.write(block)
                    block = response.read(256 * 1024)
                if size and temp.tell() != int(size):
                    raise ValueError("Incomplete MP4 download")
                if digest.hexdigest() == PLACEHOLDER:
                    raise ValueError("NBA returned its unavailable-video placeholder")
            Path(temp.name).replace(path)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def fetch(args):
    game, event = args.game, args.event
    if event is None:
        return list_plays(game, args.search or "")
    path = CLIPS / game / f"{event}.mp4"
    if path.is_file() and not args.refresh and not args.url:
        print(f"Already present: {path}")
        return
    url = clip_url(game, event)
    if args.url:
        print(url)
        return
    save_clip(url, path)
    print(f"Saved: {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", help="10-digit NBA game ID including leading zeros")
    parser.add_argument("event", nargs="?", help="event number from the list of plays")
    parser.add_argument("--search", help="filter plays by team code or description")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--url", action="store_true", help="print the MP4 URL without downloading")
    mode.add_argument("--refresh", action="store_true", help="replace an existing clip on success")
    args = parser.parse_args()
    game, event = args.game, args.event
    if not re.fullmatch(r"[0-9]{10}", game):
        parser.error("Provide a 10-digit NBA game ID")
    if event is None:
        if args.url or args.refresh:
            parser.error("--url and --refresh require an event number")
    elif not re.fullmatch(r"[1-9][0-9]*", event) or args.search is not None:
        parser.error("Use a positive event number or omit it to search plays")

    try:
        fetch(args)
    except (OSError, HTTPException, EOFError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"NBA clip request failed: {exc}\n"
                 f"Game page: https://www.nba.com/game/{game}/play-by-play")


if __name__ == "__main__":
    main()
