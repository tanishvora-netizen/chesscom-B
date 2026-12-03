"""Phase 0: are the ratings in game objects pre-game or post-game?

If they are post-game, my rating change from one game to the next has the
same sign as the result of the later game. If they are pre-game, it has the
sign of the earlier game's result.
"""

from collections import Counter
from math import comb

from leakfinder.chesscom import ChessComClient
from leakfinder.config import load_settings

settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
me = settings.username

games = [
    g for g in client.recent_games(me, months=6)
    if g["time_class"] == settings.time_class and g["rules"] == "chess" and g["rated"]
]
games.sort(key=lambda g: g["end_time"])


def my_side(game):
    return game["white"] if game["white"]["username"].lower() == me else game["black"]


print("result codes seen for me:", dict(Counter(my_side(g)["result"] for g in games)))
print("result codes seen for opponents:", dict(Counter(
    (g["black"] if my_side(g) is g["white"] else g["white"])["result"] for g in games)))

aborted = [g for g in games if my_side(g)["result"] == "aborted"]
games = [g for g in games if my_side(g)["result"] != "aborted"]
print(f"dropped {len(aborted)} aborted game(s): the rating does not move")

DRAWS = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}


def outcome(game):
    result = my_side(game)["result"]
    if result == "win":
        return 1
    if result in DRAWS:
        return 0
    return -1


def sign(x):
    return (x > 0) - (x < 0)


def two_sided_binomial_p(k, n):
    tail = sum(comb(n, i) for i in range(max(k, n - k), n + 1)) / 2**n
    return min(1.0, 2 * tail)


post_hits = pre_hits = n = 0
zero_change = 0
post_breaks = []
for prev, cur in zip(games, games[1:]):
    change = my_side(cur)["rating"] - my_side(prev)["rating"]
    if outcome(cur) == 0 or outcome(prev) == 0:
        continue
    if change == 0:
        zero_change += 1
        continue
    n += 1
    if sign(change) == outcome(cur):
        post_hits += 1
    else:
        post_breaks.append((prev["url"], cur["url"], change, my_side(cur)["result"]))
    if sign(change) == outcome(prev):
        pre_hits += 1

print(f"\n{len(games)} rated {settings.time_class} games, {n} consecutive pairs with decisive results and a nonzero change")
print(f"{zero_change} decisive pairs had zero rating change (dropped)")
print(f"post-game hypothesis: sign matches the later game's result in {post_hits}/{n}, p = {two_sided_binomial_p(post_hits, n):.2g}")
print(f"pre-game hypothesis:  sign matches the earlier game's result in {pre_hits}/{n}, p = {two_sided_binomial_p(pre_hits, n):.2g}")
print(f"pairs that break the post-game rule (possible missing games): {len(post_breaks)}")
for pair in post_breaks[:5]:
    print("  ", pair)
