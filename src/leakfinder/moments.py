"""Finds the moves where my win% dropped the most and builds the facts packet the LLM sees."""

import io
import json
import math

import chess
import chess.engine
import chess.pgn

from leakfinder.config import ROOT
from leakfinder.engine import evaluate
from leakfinder.games import Game

LINE_PLIES = 6
TOP_MOMENTS = 3
LOST_BEFORE = 10
STILL_WINNING_AFTER = 90
LINES_CACHE = ROOT / "data" / "engine_lines.json"


def win_pct(cp: int) -> float:
    """Centipawns to win%, using the same curve as Lichess."""
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def label(swing: float) -> str | None:
    if swing >= 30:
        return "game-changing"
    if swing >= 15:
        return "costly"
    if swing >= 7:
        return "slip"
    return None


def swings(game: Game, evals: list[dict]) -> list[dict]:
    """One row per move I played, with win% before and after from my side. evals has one entry per position."""
    pgn = chess.pgn.read_game(io.StringIO(game.pgn))
    nodes = list(pgn.mainline())
    my_turn = chess.WHITE if game.my_color == "white" else chess.BLACK
    rows = []
    board = pgn.board()
    for i, node in enumerate(nodes):
        if board.turn == my_turn:
            before = win_pct(evals[i]["cp"])
            after = win_pct(-evals[i + 1]["cp"])
            rows.append({
                "ply": i + 1,
                "move_number": board.fullmove_number,
                "fen": board.fen(),
                "played": board.san(node.move),
                "pv": evals[i]["pv"],
                "win_before": round(before, 1),
                "win_after": round(after, 1),
                "swing": before - after,
                "clock_seconds": round(node.clock()) if node.clock() is not None else None,
            })
        board.push(node.move)
    return rows


def already_decided(row: dict) -> bool:
    return row["win_before"] <= LOST_BEFORE or row["win_after"] >= STILL_WINNING_AFTER


def top_moments(rows: list[dict]) -> list[dict]:
    labelled = [r for r in rows if label(r["swing"]) and not already_decided(r)]
    top = sorted(labelled, key=lambda r: r["swing"], reverse=True)[:TOP_MOMENTS]
    return sorted(top, key=lambda r: r["ply"])


def full_line(engine: chess.engine.SimpleEngine | None, fen: str, pv: list[str], cache: dict) -> list[str]:
    """Engine line from fen, padded out to LINE_PLIES plies unless the game ends first.

    At 200k nodes Stockfish sometimes returns just one move, so keep searching from
    the end of the line (same settings) until it's long enough.
    """
    if len(pv) >= LINE_PLIES:
        return pv[:LINE_PLIES]
    if fen in cache:
        return cache[fen]
    if engine is None:
        raise LookupError(f"no cached line for {fen} and no engine to search with")
    line = list(pv)
    board = chess.Board(fen)
    for uci in line:
        board.push_uci(uci)
    while len(line) < LINE_PLIES and not board.is_game_over():
        more = evaluate(engine, board)["pv"]
        if not more:
            break
        for uci in more[:LINE_PLIES - len(line)]:
            board.push_uci(uci)
            line.append(uci)
    cache[fen] = line
    return line


def load_lines_cache() -> dict:
    return json.loads(LINES_CACHE.read_text()) if LINES_CACHE.exists() else {}


def save_lines_cache(cache: dict) -> None:
    LINES_CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True))


def san_line(fen: str, uci_moves: list[str]) -> list[str]:
    board = chess.Board(fen)
    out = []
    for uci in uci_moves:
        move = chess.Move.from_uci(uci)
        out.append(board.san(move))
        board.push(move)
    return out


def facts_packet(game: Game, moments: list[dict], engine, lines_cache: dict) -> dict:
    packet_moments = []
    for k, m in enumerate(moments, start=1):
        line = full_line(engine, m["fen"], m["pv"], lines_cache)
        packet_moments.append({
            "id": f"M{k}",
            "move_number": m["move_number"],
            "fen": m["fen"],
            "played": m["played"],
            "engine_line": san_line(m["fen"], line),
            "win_before": m["win_before"],
            "win_after": m["win_after"],
            "win_change": round(m["win_before"] - m["win_after"], 1),
            "label": label(m["swing"]),
            "clock_seconds": m["clock_seconds"],
        })
    return {"player_color": game.my_color, "moments": packet_moments}


def headline(packet: dict) -> str:
    """Built from the label counts here rather than by the LLM, which got the count wrong in the first prototype (DECISIONS.md #16)."""
    counts = {}
    for m in packet["moments"]:
        counts[m["label"]] = counts.get(m["label"], 0) + 1
    if not counts:
        return "None of your moves dropped your win% by 7+ points while the game was still open."
    parts = []
    for name in ("game-changing", "costly", "slip"):
        n = counts.get(name)
        if n:
            noun = {"game-changing": "game-changing move", "costly": "costly move", "slip": "slip"}[name]
            parts.append(f"{n} {noun}{'s' if n > 1 else ''}")
    listed = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return "This game had " + listed + "."
