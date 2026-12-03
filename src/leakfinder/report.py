"""What the app shows: the rating model over all games, and the coaching for one game.

Explanations are stored keyed by a hash of the model, the prompt and the facts
packet, so a change to any of them means a new call and replay never shows a
stale text.
"""

import hashlib
import json

import anthropic
import chess
import chess.svg

from leakfinder.coach import MODEL, SYSTEM, explain, validate
from leakfinder.config import ROOT
from leakfinder.engine import load_fixture
from leakfinder.games import Game
from leakfinder.moments import facts_packet, headline, label, swings, top_moments
from leakfinder.stats import (
    calibration, expected_score, model_games, my_clock_after_move, residual_groups,
)

EXPLANATIONS = ROOT / "fixtures" / "explanations"


def game_id(game: Game) -> str:
    return game.url.rstrip("/").split("/")[-1]


def packet_key(packet: dict) -> str:
    text = json.dumps({"model": MODEL, "system": SYSTEM, "packet": packet}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def stored_explanation(packet: dict) -> dict | None:
    path = EXPLANATIONS / f"{packet_key(packet)}.json"
    return json.loads(path.read_text()) if path.exists() else None


def explain_and_store(game: Game, packet: dict) -> dict:
    explanation, meta = explain(packet)
    record = {
        "game": game.url,
        "meta": meta,
        "claims": explanation.model_dump()["claims"] if explanation else None,
        "errors": validate(explanation.model_dump(), packet) if explanation else ["the model refused"],
    }
    EXPLANATIONS.mkdir(parents=True, exist_ok=True)
    (EXPLANATIONS / f"{packet_key(packet)}.json").write_text(json.dumps(record, indent=1))
    return record


def game_moments(game: Game) -> list[dict] | None:
    evals = load_fixture(game.url)
    return top_moments(swings(game, evals)) if evals else None


def coach_game(game: Game, engine, lines_cache: dict, call_llm: bool) -> dict | None:
    moments = game_moments(game)
    if moments is None:
        return None
    packet = facts_packet(game, moments, engine, lines_cache)
    record = stored_explanation(packet)
    llm_error = None
    if record is None and call_llm and packet["moments"]:
        try:
            record = explain_and_store(game, packet)
        except anthropic.APIError as e:
            # Nothing is stored, so the next try calls the model again.
            llm_error = f"The LLM call failed ({type(e).__name__}). The computed facts are below."
    claims = {}
    if record and not record["errors"]:
        claims = {c["fact_id"]: c["text"] for c in record["claims"]}
    for m in packet["moments"]:
        m["claim"] = claims.get(m["id"])
        m["board"] = board_svg(m, game.my_color)
    return {"packet": packet, "headline": headline(packet), "record": record, "llm_error": llm_error}


def board_svg(moment: dict, my_color: str) -> str:
    board = chess.Board(moment["fen"])
    played = board.parse_san(moment["played"])
    arrows = []
    if moment["engine_line"]:
        preferred = board.parse_san(moment["engine_line"][0])
        if preferred != played:
            arrows.append(chess.svg.Arrow(preferred.from_square, preferred.to_square, color="#2e7d32"))
    # Drawn last so it stays on top when both moves start from the same square.
    arrows.append(chess.svg.Arrow(played.from_square, played.to_square, color="#c0392b"))
    orientation = chess.WHITE if my_color == "white" else chess.BLACK
    return chess.svg.board(board, arrows=arrows, orientation=orientation, size=300)


def game_rows(games: list[Game]) -> list[dict]:
    """One row per game, newest first. Expected score uses pre-game numbers only."""
    rows = []
    for g in reversed(games):
        moments = game_moments(g)
        counts = {}
        for m in moments or []:
            counts[label(m["swing"])] = counts.get(label(m["swing"]), 0) + 1
        rows.append({
            "id": game_id(g),
            "date": g.end_time.date().isoformat(),
            "color": g.my_color,
            "opponent": g.opponent,
            "result": {1.0: "won", 0.5: "drew", 0.0: "lost"}[g.my_score],
            "expected": expected_score(g) if g.my_rating_before is not None else None,
            "analysed": moments is not None,
            "counts": counts,
        })
    return rows


GAP_ORDER = ["opponent 100+ lower", "opponent 25 to 100 lower", "within 25",
             "opponent 25 to 100 higher", "opponent 100+ higher"]
CLOCK_ORDER = ["ended before move 20", "under 60 s", "60 to 90 s", "90 to 120 s", "120 s or more"]


def in_order(rows: list[dict], order: list[str]) -> list[dict]:
    return sorted(rows, key=lambda r: order.index(r["group"]))


def gap_bucket(g: Game) -> str:
    gap = g.opponent_rating_before - g.my_rating_before
    if gap < -100:
        return "opponent 100+ lower"
    if gap < -25:
        return "opponent 25 to 100 lower"
    if gap <= 25:
        return "within 25"
    if gap <= 100:
        return "opponent 25 to 100 higher"
    return "opponent 100+ higher"


def clock_bucket(g: Game) -> str | None:
    if g.time_control != "180":
        return None
    clock = my_clock_after_move(g, 20)
    if clock is None:
        return "ended before move 20"
    if clock < 60:
        return "under 60 s"
    if clock < 90:
        return "60 to 90 s"
    if clock < 120:
        return "90 to 120 s"
    return "120 s or more"


# Calibration splits the games into 10 groups, so the model needs at least that many.
MIN_MODEL_GAMES = 10


def model_summary(games: list[Game]) -> dict:
    used = model_games(games)
    if len(used) < MIN_MODEL_GAMES:
        return {
            "games": len(games),
            "used": len(used),
            "first": games[0].end_time.date().isoformat() if games else None,
            "last": games[-1].end_time.date().isoformat() if games else None,
            "too_few": True,
        }
    previous = {cur.url: prev for prev, cur in zip(games, games[1:])}

    def after_loss(g):
        prev = previous.get(g.url)
        if prev is None:
            return None
        return "after a loss" if prev.my_score == 0 else "after a win or draw"

    return {
        "games": len(games),
        "used": len(used),
        "first": games[0].end_time.date().isoformat(),
        "last": games[-1].end_time.date().isoformat(),
        "too_few": False,
        "expected": sum(expected_score(g) for g in used) / len(used),
        "actual": sum(g.my_score for g in used) / len(used),
        "calibration": calibration(used),
        "groups": [
            ("Color", residual_groups(used, lambda g: g.my_color)),
            ("Rating gap before the game", in_order(residual_groups(used, gap_bucket), GAP_ORDER)),
            ("Your clock after move 20, 3+0 games",
             in_order(residual_groups(used, clock_bucket), CLOCK_ORDER)),
            ("Previous game", residual_groups(used, after_loss)),
            ("Opening (ECO codes with 15 games or more)",
             [r for r in residual_groups(used, lambda g: g.eco) if r["n"] >= 15]),
        ],
    }
