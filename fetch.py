"""Fetch NBA headshots and logos into this checkout. Run python fetch.py -h."""

import argparse
import hashlib
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
CDN = "https://cdn.nba.com"
SILHOUETTE = "e366885fc4212e3a4100f49ed48ad866fd05b32e2d25898c2c24205e789e2632"
TEAMS = {
    "ATL": "1610612737/hawks", "BOS": "1610612738/celtics",
    "BKN": "1610612751/nets", "CHA": "1610612766/hornets",
    "CHI": "1610612741/bulls", "CLE": "1610612739/cavaliers",
    "DAL": "1610612742/mavericks", "DEN": "1610612743/nuggets",
    "DET": "1610612765/pistons", "GSW": "1610612744/warriors",
    "HOU": "1610612745/rockets", "IND": "1610612754/pacers",
    "LAC": "1610612746/clippers", "LAL": "1610612747/lakers",
    "MEM": "1610612763/grizzlies", "MIA": "1610612748/heat",
    "MIL": "1610612749/bucks", "MIN": "1610612750/timberwolves",
    "NOP": "1610612740/pelicans", "NYK": "1610612752/knicks",
    "OKC": "1610612760/thunder", "ORL": "1610612753/magic",
    "PHI": "1610612755/sixers", "PHX": "1610612756/suns",
    "POR": "1610612757/blazers", "SAC": "1610612758/kings",
    "SAS": "1610612759/spurs", "TOR": "1610612761/raptors",
    "UTA": "1610612762/jazz", "WAS": "1610612764/wizards",
}


def download(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; nbapics/1.0)"})
    with urlopen(request, timeout=20) as response:
        return response.read()


def roster(team):
    page = download(f"https://www.nba.com/team/{team}")
    match = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if match:
        data = json.loads(match[1])["props"]["pageProps"]["team"]
        if str(data["id"]) == team.split("/")[0] and data["roster"]:
            return {str(p["PLAYER_ID"]): p["PLAYER"] for p in data["roster"]}
    raise ValueError(f"No roster data for {team}")


def current_players():
    players = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for group in pool.map(roster, TEAMS.values()):
            players.update(group)
    return players


def normalized(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if c.isalnum())


def player_id(value):
    if re.fullmatch(r"[0-9]+", value):
        return value
    target = normalized(value)
    matches = [i for i, name in current_players().items() if normalized(name) == target]
    if len(matches) != 1:
        raise ValueError(f"Found {len(matches)} roster matches for {value!r}. Use an NBA player ID.")
    return matches[0]


def silhouette(data):
    return hashlib.sha256(data).hexdigest() == SILHOUETTE


def validate(data, player):
    if player:
        if not (data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB\x60\x82")):
            raise ValueError("Expected a complete PNG headshot")
    else:
        root = ET.fromstring(data)
        if root.tag != "{http://www.w3.org/2000/svg}svg" or not len(root):
            raise ValueError("Expected an SVG logo")


def fetch(kind, number, refresh, quiet=False):
    if not re.fullmatch(r"[1-9][0-9]*", number):
        raise ValueError(f"Invalid NBA ID {number!r}")
    player = kind == "player"
    if player:
        path = ROOT / "headshots" / f"{number}.png"
        url = f"{CDN}/headshots/nba/latest/1040x760/{number}.png"
    else:
        path = ROOT / "logos" / f"{number}.svg"
        url = f"{CDN}/logos/nba/{number}/global/L/logo.svg"

    old = path.read_bytes() if path.exists() else b""
    relative = path.relative_to(ROOT).as_posix()
    if old and not refresh and not (player and silhouette(old)):
        if not quiet:
            print(f"Already present: {relative}")
        return True

    data = download(url)
    validate(data, player)
    if player and silhouette(data):
        print(f"NBA only has a silhouette for {number}. No change.", file=sys.stderr)
        return False
    if data == old:
        if not quiet:
            print(f"Unchanged: {relative}")
        return True

    path.parent.mkdir(exist_ok=True)
    temp = NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with temp:
            temp.write(data)
        Path(temp.name).replace(path)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    print(f"Saved: {relative}")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["player", "team", "sync"])
    parser.add_argument("target", nargs="?", help="NBA ID, quoted player name, or team code")
    parser.add_argument("--refresh", action="store_true", help="Recheck existing images too")
    args = parser.parse_args()
    if args.action == "sync":
        if args.target:
            parser.error("sync takes no target")
        jobs = [("player", i) for i in current_players()]
        jobs.extend(("team", team.split("/")[0]) for team in TEAMS.values())
    elif not args.target:
        parser.error("Provide a player or team")
    elif args.action == "player":
        jobs = [("player", player_id(args.target))]
    else:
        team = TEAMS.get(args.target.upper())
        jobs = [("team", team.split("/")[0] if team else args.target)]

    failed = False
    for kind, number in jobs:
        try:
            available = fetch(kind, number, args.refresh, quiet=args.action == "sync")
            if not available and args.action != "sync":
                failed = True
        except (OSError, HTTPException, ValueError, ET.ParseError) as exc:
            print(f"{kind} {number}: {exc}", file=sys.stderr)
            failed = True
    if args.action == "sync":
        print(f"Checked {len(jobs)} images.")
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, HTTPException, KeyError, TypeError, ValueError) as error:
        sys.exit(f"Could not read NBA rosters: {error}. Try a numeric ID instead.")
