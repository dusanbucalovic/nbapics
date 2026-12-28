"""Rebuild the offline NBA Stats catalog with nba_api 1.12.0. No API calls."""

import inspect
import json
import pkgutil
import re
import warnings
from datetime import date
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

from nba_api.stats import endpoints
from nba_api.stats.library import parameters

ROOT = Path(__file__).resolve().parents[1]


def describe(cls):
    # Sentinel values reveal the NBA's wire names for required Python arguments.
    required = {name: "$required" for name, param in inspect.signature(cls).parameters.items()
                if param.default is inspect.Parameter.empty}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        instance = cls(get_request=False, **required)
    year = parameters.SeasonYear.current_season_year
    dynamic = {str(year): "$year", f"2{year}": "$season_id",
               parameters.Season.default: "$season", date.today().isoformat(): "$today"}
    params = {k: dynamic.get(str(v), v) for k, v in instance.parameters.items()}
    info = {"params": params}
    if any(issubclass(w.category, DeprecationWarning) for w in caught):
        info["deprecated"] = True
    tables = getattr(cls, "expected_data", None) or {}
    if tables:
        info["tables"] = sorted(tables)
        info["fields"] = sorted({v for columns in tables.values() for v in columns
                                 if isinstance(v, str)})

    # Link each query parameter to its known choices, including inherited ones.
    source = inspect.getsource(cls.__init__)
    defaults = dict(re.findall(r"(\w+)\s*=\s*(\w+)\.default", source))
    choices = {}
    for key, arg in re.findall(r'"(\w+)":\s*(\w+)', source):
        enum = getattr(parameters, defaults.get(arg, ""), None)
        if enum and key in params and key not in ("Season", "SeasonYear", "RookieYear"):
            values = {v for k, v in inspect.getmembers(enum) if not k.startswith("_")
                      and k != "default" and isinstance(v, str) and v}
            if len(values) > 1:
                choices[key] = sorted(values)
    if "VsDivision" in choices:
        choices["VsDivision"] = ["Atlantic", "Central", "Northwest", "Pacific", "Southeast", "Southwest"]
    if choices:
        info["choices"] = choices
    return info


def supplement(catalog):
    # Additional NBA Stats feeds in the SportsDataverse reference and a legacy box score.
    season = dict(LeagueID="00", Season="$season", SeasonType="Regular Season")
    catalog["handlescore"] = {"params": season}
    for name in ("shotqualityleaders", "leverageleaders"):
        catalog[name] = {"params": dict(season, TeamID=0)}
    catalog["zonedefenseteamleaders"] = {"params": dict(season, type="defense")}
    catalog["franchiseleaderswrank"] = {
        "params": dict(LeagueID="00", PerMode="Totals", SeasonType="Regular Season",
                       TeamID="$required")}
    catalog["playerfantasyprofile"] = {
        "params": dict(season, MeasureType="Base", PaceAdjust="N", PerMode="Totals",
                       PlayerID="$required", PlusMinus="N", Rank="N")}
    catalog["boxscoreplayertrackv2"] = {"params": {"GameID": "$required"}, "deprecated": True}
    for name, spec in catalog.items():
        if "dashpt" in name or "playertrack" in name or "ptshot" in name:
            spec["topic"] = "player tracking"
    for prefix, splits in {
        "team": ("clutch", "gamesplits", "lastngames", "opponent", "teamperformance", "yearoveryear"),
        "player": ("opponent",),
    }.items():
        base = catalog[prefix + "dashboardbygeneralsplits"]
        for split in splits:
            catalog[prefix + "dashboardby" + split] = {
                "params": base["params"], "choices": base["choices"]}


def main():
    if version("nba_api") != "1.12.0":
        raise SystemExit("Install nba_api==1.12.0 to reproduce this catalog.")
    catalog = {}
    for entry in pkgutil.iter_modules(endpoints.__path__):
        module = import_module(f"{endpoints.__name__}.{entry.name}")
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ == module.__name__ and hasattr(cls, "endpoint"):
                catalog[cls.endpoint] = describe(cls)
    supplement(catalog)
    # Keep each endpoint on its own line so changes are easy to compare.
    lines = [f'  "{name}": {json.dumps(info, sort_keys=True)}'
             for name, info in sorted(catalog.items())]
    (ROOT / "stats_catalog.json").write_bytes(("{\n" + ",\n".join(lines) + "\n}\n").encode("utf-8"))
    print(f"Wrote {len(catalog)} endpoints")


if __name__ == "__main__":
    main()
