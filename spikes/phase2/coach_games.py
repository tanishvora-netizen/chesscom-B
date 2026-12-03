"""Phase 2: coach the newest games end to end, from engine fixtures to validated claims.

Usage: coach_games.py [number of games, default 3]
"""

import json
import sys

from leakfinder.chesscom import ChessComClient
from leakfinder.coach import explain, validate
from leakfinder.config import load_settings
from leakfinder.engine import load_fixture, open_engine
from leakfinder.games import MONTHS, load_games
from leakfinder.moments import facts_packet, headline, load_lines_cache, save_lines_cache, swings, top_moments

count = int(sys.argv[1]) if len(sys.argv) > 1 else 3
settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
games = [g for g in load_games(client, settings.username, settings.time_class, MONTHS) if load_fixture(g.url)]
lines_cache = load_lines_cache()
engine = open_engine(settings.stockfish_path)

for game in games[-count:][::-1]:
    print(f"\n=== {game.url} ({game.my_color}, score {game.my_score}) ===")
    moments = top_moments(swings(game, load_fixture(game.url)))
    packet = facts_packet(game, moments, engine, lines_cache)
    save_lines_cache(lines_cache)
    print("headline:", headline(packet))
    for m in packet["moments"]:
        print(f"  {m['id']} move {m['move_number']} {m['played']}: {m['win_before']} -> {m['win_after']} "
              f"{m['label']}, engine line {' '.join(m['engine_line'])}")
    if not packet["moments"]:
        continue
    explanation, meta = explain(packet)
    print("call:", json.dumps(meta))
    if explanation is None:
        continue
    for c in explanation.claims:
        print(f"  [{c.fact_id}] {c.text}")
    errors = validate(explanation.model_dump(), packet)
    print("validator:", "PASS" if not errors else errors)

engine.quit()
