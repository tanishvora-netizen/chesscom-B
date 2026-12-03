"""Phase 1: how far is "opponent post-game rating plus my change" from the opponent's real pre-game rating?

The real pre-game rating is the opponent's rating in their previous rated game
of the same time class, read from their own archives. If the error depends on
who won, the estimate leaks the result into a pre-game number.
"""

import random
import statistics

from leakfinder.chesscom import API, ChessComClient
from leakfinder.config import load_settings
from leakfinder.games import MONTHS, load_games

SAMPLE = 30


settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
games = [g for g in load_games(client, settings.username, settings.time_class, MONTHS) if g.my_rating_before]


def real_pre_game_rating(game):
    name = game.opponent.lower()
    archives = client.archive_urls(name)
    month = f"{API}/player/{name}/games/{game.end_time:%Y/%m}"
    i = archives.index(month)
    for url in reversed(archives[max(0, i - 2):i + 1]):
        theirs = sorted(
            (g for g in client.get(url)["games"]
             if g["time_class"] == settings.time_class and g["rules"] == "chess" and g["rated"]
             and "aborted" not in (g["white"]["result"], g["black"]["result"])
             and g["end_time"] < game.end_time.timestamp()),
            key=lambda g: g["end_time"],
        )
        if theirs:
            last = theirs[-1]
            side = last["white"] if last["white"]["username"].lower() == name else last["black"]
            return side["rating"]
    return None


random.seed(0)
by_score = {1.0: [], 0.0: [], 0.5: []}
for score in (1.0, 0.0):
    pool = [g for g in games if g.my_score == score]
    for g in random.sample(pool, SAMPLE // 2):
        real = real_pre_game_rating(g)
        if real is None:
            print("no earlier game found for", g.opponent, g.url)
            continue
        my_change = g.my_rating_after - g.my_rating_before
        estimate = g.opponent_rating_after + my_change
        by_score[score].append({
            "estimate_error": estimate - real,
            "post_game_error": g.opponent_rating_after - real,
            "gap": real - g.my_rating_before,
        })

for score, label in ((1.0, "my wins"), (0.0, "my losses")):
    rows = by_score[score]
    err = [r["estimate_error"] for r in rows]
    post = [r["post_game_error"] for r in rows]
    print(f"\n{label}, n = {len(rows)}")
    print(f"  post-game + my change - real: mean {statistics.mean(err):+.1f}, "
          f"median {statistics.median(err):+.1f}, min {min(err)}, max {max(err)}")
    print(f"  post-game alone - real:       mean {statistics.mean(post):+.1f}, "
          f"median {statistics.median(post):+.1f}")
    print("  estimate errors:", sorted(err))
print(f"\nrequests: {client.stats}")
