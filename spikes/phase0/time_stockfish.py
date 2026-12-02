"""Phase 0: how long does Stockfish take per game at 200k nodes, and is it repeatable?"""

import io
import time

import chess
import chess.engine
import chess.pgn

from leakfinder.chesscom import ChessComClient
from leakfinder.config import load_settings

NODES = 200_000
settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
games = [
    g for g in client.recent_games(settings.username, months=6)
    if g["time_class"] == settings.time_class and g["rules"] == "chess" and g["rated"]
]
latest = max(games, key=lambda g: g["end_time"])
pgn = chess.pgn.read_game(io.StringIO(latest["pgn"]))
boards = [node.board() for node in pgn.mainline()]
boards.insert(0, pgn.board())

engine = chess.engine.SimpleEngine.popen_uci(settings.stockfish_path)
engine.configure({"Threads": 1, "Hash": 64})
print(engine.id["name"], "| Threads=1, Hash=64MB, nodes =", NODES)


def evaluate(board, fresh):
    # A new game object makes python-chess send ucinewgame, which clears the hash.
    info = engine.analyse(board, chess.engine.Limit(nodes=NODES), game=object() if fresh else None)
    return info["score"].white(), info["pv"][0].uci(), info["nodes"]


start = time.perf_counter()
shared_hash = [evaluate(b, fresh=False) for b in boards]
shared_seconds = time.perf_counter() - start

start = time.perf_counter()
fresh_hash = [evaluate(b, fresh=True) for b in boards]
fresh_seconds = time.perf_counter() - start

print(f"game {latest['url']}: {len(boards)} positions")
print(f"shared hash: {shared_seconds:.1f}s total, {shared_seconds / len(boards):.2f}s per position")
print(f"fresh hash:  {fresh_seconds:.1f}s total, {fresh_seconds / len(boards):.2f}s per position")

repeat = [evaluate(b, fresh=True) for b in boards]
print(f"fresh vs fresh again, identical score and first move: {sum(a[:2] == b[:2] for a, b in zip(fresh_hash, repeat))}/{len(boards)}")
print(f"shared vs fresh, identical score and first move:      {sum(a[:2] == b[:2] for a, b in zip(shared_hash, fresh_hash))}/{len(boards)}")
diffs = [(i, a[:2], b[:2]) for i, (a, b) in enumerate(zip(shared_hash, fresh_hash)) if a[:2] != b[:2]]
for i, a, b in diffs[:3]:
    print(f"  ply {i}: shared {a} vs fresh {b}")

per_game = fresh_seconds
print(f"\nestimate for 15 games at this length: {15 * per_game / 60:.1f} min on one core")
engine.quit()
