"""Phase 0: do %clk clocks parse, and how often is the accuracies field present?"""

import io
from collections import Counter

import chess.pgn

from leakfinder.chesscom import ChessComClient
from leakfinder.config import load_settings

settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
games = [
    g for g in client.recent_games(settings.username, months=6)
    if g["time_class"] == settings.time_class and g["rules"] == "chess" and g["rated"]
]

full_clocks = partial_clocks = no_clocks = parse_errors = 0
eco_mismatch = 0
time_controls = Counter()
example = None
for game in games:
    parsed = chess.pgn.read_game(io.StringIO(game["pgn"]))
    if parsed is None or parsed.errors:
        parse_errors += 1
        continue
    time_controls[parsed.headers.get("TimeControl")] += 1
    if game.get("eco", "") != parsed.headers.get("ECOUrl", ""):
        eco_mismatch += 1
    nodes = list(parsed.mainline())
    clocks = [node.clock() for node in nodes]
    if nodes and all(c is not None for c in clocks):
        full_clocks += 1
        if example is None and len(nodes) >= 40:
            example = (game["url"], [(n.san(), n.clock()) for n in nodes[36:40]])
    elif any(c is not None for c in clocks):
        partial_clocks += 1
    else:
        no_clocks += 1

with_accuracies = sum("accuracies" in g for g in games)

print(f"{len(games)} rated {settings.time_class} games")
print(f"PGN parse errors: {parse_errors}")
print(f"clock on every move: {full_clocks}, on some moves: {partial_clocks}, none: {no_clocks}")
print("example clocks (move, seconds left) at plies 37-40:", example)
print("TimeControl values:", dict(time_controls.most_common()))
print(f"game['eco'] differs from the PGN ECOUrl header: {eco_mismatch}")
print(f"accuracies present: {with_accuracies}/{len(games)} ({with_accuracies / len(games):.0%})")
