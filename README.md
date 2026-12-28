# NBA stats, pictures and video clips

Player headshots live in `headshots/<player_id>.png` (1040 × 760). Team logos live in `logos/<team_id>.svg`. Both use NBA IDs.

Run these commands from a checkout with Python 3.9 or newer. No packages or API key are required.

## Query NBA Stats

`stats.py` queries `https://stats.nba.com/stats/` on demand. It returns the complete NBA JSON response, including every table, column and nested object. Use `-o` to write a file or `--url` to inspect the request without sending it.

```sh
python stats.py get playercareerstats PlayerID=201939
python stats.py get boxscoreadvancedv3 GameID=0022600400 -o boxscore.json
python stats.py get leaguedashplayerstats MeasureType=Advanced PerMode=PerGame --url
```

### Find a stat

Search the [153-entry catalog](stats_catalog.json) offline by endpoint, filter, measure or known field. The list shows required inputs after each name. Use `info` to see defaults, filter choices and known result fields.

```sh
python stats.py list
python stats.py list tracking
python stats.py list DEFLECTIONS
python stats.py info leaguedashptstats
python stats.py info synergyplaytypes
```

In `params`, `$required` means you must provide a value, `null` is omitted and `""` sends an empty value. Defaults for the current NBA season roll over on October 1. Set the season explicitly for historical games. Quote values containing spaces, such as `"SeasonType=Regular Season"`. Keep leading zeros in game IDs.

### Specialized queries

| Data | Example |
| --- | --- |
| Player drives | `python stats.py get leaguedashptstats PlayerOrTeam=Player PtMeasureType=Drives` |
| Passes made and received | `python stats.py get playerdashptpass PlayerID=201939 TeamID=1610612744` |
| Isolation possessions | `python stats.py get synergyplaytypes PlayerOrTeam=P PlayType=Isolation TypeGrouping=offensive` |
| Shot locations and league averages | `python stats.py get shotchartdetail PlayerID=201939 TeamID=0 ContextMeasure=FGA Season=2026-27` |
| Player matchups | `python stats.py get leagueseasonmatchups OffPlayerID=201939` |
| Five-player lineups | `python stats.py get leaguedashlineups GroupQuantity=5` |
| Hustle | `python stats.py get leaguehustlestatsplayer` |
| Shot quality | `python stats.py get shotqualityleaders` |
| Gravity | `python stats.py get gravityleaders` |
| Leverage | `python stats.py get leverageleaders` |
| Handle scores | `python stats.py get handlescore` |
| Zone defense | `python stats.py get zonedefenseteamleaders` |

The catalog includes legacy feeds. Some have stopped returning data. New parameters pass through to the NBA, and `--raw` accepts any endpoint name under `stats.nba.com/stats/` with exactly the parameters you supply. The same interface works from Python.

```sh
python stats.py get --raw playbyplayv3 GameID=0022600400 StartPeriod=0 EndPeriod=0
```

```python
from stats import query

data = query("leaguedashptstats", {"PlayerOrTeam": "Player", "PtMeasureType": "Passing"})
```

Endpoint metadata comes from [nba_api 1.12.0](https://pypi.org/project/nba_api/1.12.0/) ([MIT license](NBA_API_LICENSE.txt)) with additional feeds from the [SportsDataverse reference](https://sportsdataverse-py.sportsdataverse.org/docs/nba/reference/nba_stats/other-2). The catalog is a snapshot. Only maintainers rebuilding it need `nba_api` installed. Run `python tools/build_catalog.py` to rebuild and `python -m unittest` for offline checks.

## Find and download a play

Copy the 10-digit game ID from an [NBA game page](https://www.nba.com/game/0022600400/play-by-play). Keep the leading zeros. List all plays marked for video or search by team code, player surname, or play description.

```sh
python clips.py 0022600400
python clips.py 0022600400 --search "alley oop"
```

The first column is the event number. For example, event 7 in this game is a Davis alley-oop dunk. Download it or print its NBA video URL.

```sh
python clips.py 0022600400 7
python clips.py 0022600400 7 --url
```

Downloads stay in `clips/<game_id>/<event_number>.mp4`, which Git ignores. Add `--refresh` to replace an existing file after a successful download. The `--url` option skips downloading and checking the MP4.

`clips.py` gets play and video metadata from `stats.nba.com` using `playbyplayv3` and `videoeventsasset`. It tries NBA-provided MP4 links and can build a `https://videos.nba.com/nba/pbp/media/` URL from the event date and media ID. If a link fails or returns the known placeholder, the downloader tries the remaining candidates. Some plays, especially older ones, have no public clip.

If your tool requires a domain allowlist, include **stats.nba.com** and **videos.nba.com** for clips, plus **cdn.nba.com** and **www.nba.com** for images, rosters and NBA-hosted links.

## Fetch a missing image

```sh
python fetch.py player 201939
python fetch.py player "Stephen Curry"
python fetch.py team GSW
python fetch.py team 1610612744
```

An NBA ID goes straight to the NBA CDN, even for a player who isn't in this repo or on a current roster. A full name searches the current [NBA team rosters](https://www.nba.com/teams). If a name is ambiguous or a roster page is unavailable, use the number in the player's NBA.com profile URL.

## Find new players

```sh
python fetch.py sync
```

This checks all 30 teams for missing images and retries known NBA silhouettes. It keeps older players' files. Add `--refresh` to any command to recheck existing images, for example `python fetch.py player 201939 --refresh`.

If the NBA returns its default silhouette, the script warns and leaves the path untouched. Retry after the NBA publishes a photo. A single-image request exits with an error for a silhouette. A sync reports silhouettes and continues.

## For AI assistants

For stats, start with `python stats.py list <term>` and `python stats.py info <endpoint>`. Check the returned fields for the requested measure and season. For videos, use the game's event number from `clips.py`. Keep the downloaded MP4 local.

Use the local image if present. If it is missing or shows a silhouette, run the matching command above. Verify the saved file and use its NBA ID path. Downloads are local until committed and pushed. If the user asks you to update the public repo, review the changes and publish the requested images.

For an app that needs a URL before a new image is pushed, substitute the numeric ID in the NBA CDN URL.

| Image | GitHub raw URL | NBA CDN fallback |
| --- | --- | --- |
| Player | `https://raw.githubusercontent.com/dusanbucalovic/nbapics/main/headshots/{id}.png` | `https://cdn.nba.com/headshots/nba/latest/1040x760/{id}.png` |
| Team | `https://raw.githubusercontent.com/dusanbucalovic/nbapics/main/logos/{id}.svg` | `https://cdn.nba.com/logos/nba/{id}/global/L/logo.svg` |
