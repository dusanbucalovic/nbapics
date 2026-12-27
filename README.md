# NBA pictures and video clips

Player headshots live in `headshots/<player_id>.png` (1040 × 760). Team logos live in `logos/<team_id>.svg`. Both use NBA IDs.

Run these commands from a checkout with Python 3.9 or newer. No packages or API key are required.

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

The script uses the NBA Stats `playbyplayv3` and `videoeventsasset` feeds. Some plays, especially older ones, have a video flag but no public clip. If the NBA returns no usable video or the known placeholder, the download exits with an error. Check the game's play-by-play page for other viewing options.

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

Use the local image if present. If it is missing or shows a silhouette, run the matching command above. Verify the saved file and use its NBA ID path. Downloads are local until committed and pushed. If the user asks you to update the public repo, review the changes and publish the requested images.

For an app that needs a URL before a new image is pushed, substitute the numeric ID in the NBA CDN URL.

| Image | GitHub raw URL | NBA CDN fallback |
| --- | --- | --- |
| Player | `https://raw.githubusercontent.com/dusanbucalovic/nbapics/main/headshots/{id}.png` | `https://cdn.nba.com/headshots/nba/latest/1040x760/{id}.png` |
| Team | `https://raw.githubusercontent.com/dusanbucalovic/nbapics/main/logos/{id}.svg` | `https://cdn.nba.com/logos/nba/{id}/global/L/logo.svg` |
