"""Discover NBA Stats endpoints and fetch their complete JSON responses."""

import argparse
import gzip
import json
import re
import sys
from datetime import date
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


STATS_URL = "https://stats.nba.com/stats/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; nbapics/1.0)",
    "Referer": "https://www.nba.com/",
    "Accept-Language": "en-US,en;q=0.5",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Fetch-Dest": "empty",
}


@lru_cache(maxsize=1)
def catalog():
    path = Path(__file__).with_name("stats_catalog.json")
    return json.loads(path.read_text(encoding="utf-8"))


def defaults(spec, today):
    year = today.year if today.month >= 10 else today.year - 1
    dynamic = {"$year": year, "$season_id": f"2{year}", "$today": today.isoformat(),
               "$season": f"{year}-{(year + 1) % 100:02d}"}
    return {key: dynamic.get(value, value) for key, value in spec["params"].items()}


def build_url(endpoint, params, *, raw=False):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", endpoint):
        raise ValueError("Use an endpoint name, e.g. playercareerstats")
    if raw:
        query = dict(params)
    else:
        endpoint = endpoint.lower()
        if endpoint not in catalog():
            raise ValueError(f"Unknown endpoint {endpoint!r}. Use list to search or --raw for a new feed.")
        query = defaults(catalog()[endpoint], date.today())
        names = {k.lower(): k for k in query}
        for key, value in params.items():
            query[names.get(key.lower(), key)] = value
        missing = [k for k, v in query.items() if v == "$required"]
        if missing:
            raise ValueError("Missing required parameters: " + ", ".join(missing))
    pairs = sorted((k, v) for k, v in query.items() if v is not None)
    return STATS_URL + endpoint + ("?" + urlencode(pairs, doseq=True) if pairs else "")


def read_json(url):
    headers = {**HEADERS, "Accept": "application/json, text/plain, */*", "Accept-Encoding": "gzip"}
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        data = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    try:
        return json.loads(data)
    except json.JSONDecodeError as exc:
        raise ValueError("NBA Stats returned no usable JSON. Check the endpoint and filters.") from exc


def query(endpoint, params=None, *, raw=False):
    """Fetch every table and field without imposing a response schema."""
    return read_json(build_url(endpoint, params or {}, raw=raw))


def list_endpoints(search):
    term = re.sub(r"[\s_-]", "", search.lower())
    for name, spec in catalog().items():
        text = name + " " + json.dumps(spec)
        if term in re.sub(r"[\s_-]", "", text.lower()):
            required = [k for k, v in spec["params"].items() if v == "$required"]
            note = " [deprecated]" if spec.get("deprecated") else ""
            print(name + note, *required)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="search endpoints, parameters, measures and fields")
    listing.add_argument("search", nargs="?", default="")
    info = commands.add_parser("info", help="show parameters, defaults and known fields")
    info.add_argument("endpoint", type=str.lower)
    get = commands.add_parser("get", help="request all results as JSON")
    get.add_argument("endpoint")
    get.add_argument("params", nargs="*", metavar="NAME=VALUE")
    get.add_argument("--raw", action="store_true", help="send only supplied parameters to any endpoint")
    output = get.add_mutually_exclusive_group()
    output.add_argument("--url", action="store_true", help="print the request URL without fetching")
    output.add_argument("-o", "--output", type=Path, help="save JSON to a file instead of stdout")
    args = parser.parse_args()
    if args.command == "list":
        return list_endpoints(args.search)
    if args.command == "info":
        if args.endpoint not in catalog():
            parser.error("Unknown endpoint. Run stats.py list or use get with --raw.")
        spec = catalog()[args.endpoint]
        print(json.dumps({**spec, "params": defaults(spec, date.today())}, indent=2))
        return
    params = {}
    for pair in args.params:
        key, sep, value = pair.partition("=")
        if not sep or not key:
            parser.error(f"Expected NAME=VALUE, got {pair!r}")
        params[key] = value
    url = build_url(args.endpoint, params, raw=args.raw)
    if args.url:
        print(url)
        return
    result = json.dumps(read_json(url), indent=2)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")
    else:
        print(result)


if __name__ == "__main__":
    try:
        main()
    except (OSError, HTTPException, EOFError, ValueError) as exc:
        sys.exit(f"NBA Stats request failed: {exc}")
