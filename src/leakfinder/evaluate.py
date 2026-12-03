"""Explain the newest games and report how many explanations pass the validator.

Also extends the engine line of every top moment in every game, so replay
needs no engine. Usage: python -m leakfinder.evaluate [number of games, default 60]
"""

import sys

from leakfinder.chesscom import SnapshotClient
from leakfinder.config import load_settings
from leakfinder.engine import open_engine
from leakfinder.games import MONTHS, load_games
from leakfinder.moments import facts_packet, load_lines_cache, save_lines_cache
from leakfinder.report import explain_and_store, game_moments, stored_explanation
from leakfinder.snapshot import SNAPSHOT, SNAPSHOT_TIME_CLASS, SNAPSHOT_USER


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    settings = load_settings(need_chesscom=False)
    games = load_games(SnapshotClient(SNAPSHOT), SNAPSHOT_USER, SNAPSHOT_TIME_CLASS, MONTHS)
    lines_cache = load_lines_cache()
    engine = open_engine(settings.stockfish_path)
    try:
        packets = []
        for game in games:
            moments = game_moments(game)
            if moments is not None:
                packets.append((game, facts_packet(game, moments, engine, lines_cache)))
    finally:
        engine.quit()
        save_lines_cache(lines_cache)
    print(f"{len(packets)} games with engine fixtures, lines cached for every top moment")

    newest = [(g, p) for g, p in packets if p["moments"]][-count:]
    records = []
    for game, packet in newest:
        record = stored_explanation(packet)
        if record is None:
            record = explain_and_store(game, packet)
            print(f"called the model for {game.url}")
        records.append(record)

    passed = [r for r in records if not r["errors"]]
    refused = [r for r in records if r["claims"] is None]
    print(f"\n{len(records)} explanations: {len(passed)} passed, {len(records) - len(passed)} rejected, "
          f"{len(refused)} refused")
    for r in records:
        if r["errors"]:
            print(f"  {r['game']}: {r['errors']}")
    tokens_in = sum(r["meta"]["input_tokens"] for r in records)
    tokens_out = sum(r["meta"]["output_tokens"] for r in records)
    print(f"tokens: {tokens_in} in, {tokens_out} out, models: {sorted({r['meta']['model'] for r in records})}")


if __name__ == "__main__":
    main()
