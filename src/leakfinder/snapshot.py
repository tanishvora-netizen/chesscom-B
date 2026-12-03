"""Save my games from the 12-month window to fixtures/games.json for replay."""

import json

from leakfinder.chesscom import ChessComClient
from leakfinder.config import ROOT, load_settings
from leakfinder.games import MONTHS

SNAPSHOT = ROOT / "fixtures" / "games.json"
# Replay reads the committed snapshot, whoever CHESSCOM_USER names.
SNAPSHOT_USER = "popularvines"
SNAPSHOT_TIME_CLASS = "blitz"
KEEP = ("url", "pgn", "time_control", "end_time", "rated", "time_class", "rules", "white", "black", "eco")


def save_snapshot(client: ChessComClient, username: str, time_class: str) -> int:
    games = [
        {k: g[k] for k in KEEP if k in g}
        for g in client.recent_games(username, MONTHS)
        if g["time_class"] == time_class
    ]
    SNAPSHOT.write_text(json.dumps(games, separators=(",", ":")))
    return len(games)


if __name__ == "__main__":
    settings = load_settings()
    client = ChessComClient(settings.contact_email, settings.cache_dir)
    print(save_snapshot(client, settings.username, settings.time_class), "games saved")
