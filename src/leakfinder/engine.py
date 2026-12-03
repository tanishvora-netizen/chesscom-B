"""Stockfish evaluations for every position of a game, stored as one fixture file per game.

Settings come from DECISIONS.md 2: one thread, 64 MB hash, hash cleared before
every position, 200k nodes. Fixtures are committed so replay gives the same
numbers on any machine.
"""

import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess
import chess.engine
import chess.pgn

from leakfinder.config import ROOT

NODES = 200_000
MATE_CP = 10_000
FIXTURES = ROOT / "fixtures" / "engine"


def fixture_path(url: str) -> Path:
    return FIXTURES / f"{url.rstrip('/').split('/')[-1]}.json"


def evaluate(engine: chess.engine.SimpleEngine, board: chess.Board) -> dict:
    """Centipawns for the side to move and the engine's line in UCI."""
    if board.is_game_over():
        outcome = board.outcome()
        return {"cp": 0 if outcome.winner is None else -MATE_CP, "pv": []}
    # game=object() makes python-chess send ucinewgame, so each search starts from an empty hash.
    info = engine.analyse(board, chess.engine.Limit(nodes=NODES), game=object())
    return {
        "cp": info["score"].relative.score(mate_score=MATE_CP),
        "pv": [m.uci() for m in info.get("pv", [])],
    }


def open_engine(path: str) -> chess.engine.SimpleEngine:
    engine = chess.engine.SimpleEngine.popen_uci(path)
    engine.configure({"Threads": 1, "Hash": 64})
    return engine


def analyse_game(stockfish_path: str, url: str, pgn_text: str) -> str:
    out = fixture_path(url)
    if out.exists():
        return f"cached {out.name}"
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    boards = [game.board()] + [node.board() for node in game.mainline()]
    engine = open_engine(stockfish_path)
    try:
        positions = [{"fen": b.fen(), **evaluate(engine, b)} for b in boards]
        name = engine.id["name"]
    finally:
        engine.quit()
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps({"url": url, "engine": name, "nodes": NODES, "positions": positions},
                              separators=(",", ":")))
    tmp.replace(out)
    return f"wrote {out.name}, {len(positions)} positions"


def load_fixture(url: str) -> list[dict] | None:
    path = fixture_path(url)
    return json.loads(path.read_text())["positions"] if path.exists() else None


def main():
    from leakfinder.chesscom import ChessComClient
    from leakfinder.config import load_settings
    from leakfinder.games import MONTHS, load_games

    settings = load_settings()
    client = ChessComClient(settings.contact_email, settings.cache_dir)
    games = load_games(client, settings.username, settings.time_class, MONTHS)[::-1]
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    FIXTURES.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(workers) as pool:
        jobs = [pool.submit(analyse_game, settings.stockfish_path, g.url, g.pgn) for g in games]
        for n, job in enumerate(jobs, start=1):
            print(f"{n}/{len(jobs)} {job.result()}", flush=True)


if __name__ == "__main__":
    main()
