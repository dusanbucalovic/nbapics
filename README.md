# NBA pictures

Player headshots live in `headshots/<player_id>.png` (1040 × 760). Team logos live in `logos/<team_id>.svg`. Both use NBA IDs.

## Fetch a missing image

From a checkout of this repo, run any of these commands with Python 3.9 or newer. No packages or API key are required.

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
