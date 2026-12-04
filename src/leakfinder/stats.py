"""Elo expected score, calibration and residual groups.

Only pre-game numbers go into the expected score (my previous game's rating and
Game.opponent_rating_before), otherwise the result would leak in.
"""

import io
import random

import chess.pgn

from leakfinder.games import Game

MIN_GAMES = 15
MAX_GAP = 400
BOOTSTRAP_SAMPLES = 2000


def expected_score(game: Game) -> float:
    diff = game.my_rating_before - game.opponent_rating_before
    return 1 / (1 + 10 ** (-diff / 400))


def calibration(games: list[Game], bins: int = 10) -> list[dict]:
    ranked = sorted(games, key=lambda g: expected_score(g))
    rows = []
    for k in range(bins):
        chunk = ranked[k * len(ranked) // bins:(k + 1) * len(ranked) // bins]
        rows.append({
            "n": len(chunk),
            "expected": sum(expected_score(g) for g in chunk) / len(chunk),
            "actual": sum(g.my_score for g in chunk) / len(chunk),
        })
    return rows


def bootstrap_interval(values: list[float], seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(
        sum(rng.choices(values, k=len(values))) / len(values) for _ in range(BOOTSTRAP_SAMPLES)
    )
    return means[int(0.025 * BOOTSTRAP_SAMPLES)], means[int(0.975 * BOOTSTRAP_SAMPLES) - 1]


def residual_groups(games: list[Game], key) -> list[dict]:
    """Mean residual (score minus expected) for each group. Have key return None to skip a game."""
    groups: dict = {}
    for g in games:
        k = key(g)
        if k is not None:
            groups.setdefault(k, []).append(g.my_score - expected_score(g))
    rows = []
    for k, residuals in sorted(groups.items(), key=lambda item: str(item[0])):
        row = {"group": k, "n": len(residuals), "mean": sum(residuals) / len(residuals)}
        if len(residuals) >= MIN_GAMES:
            row["low"], row["high"] = bootstrap_interval(residuals)
        rows.append(row)
    return rows


def my_clock_after_move(game: Game, move_number: int) -> float | None:
    """Seconds left on my clock right after my move number move_number, or None if the game ended sooner."""
    ply = 2 * (move_number - 1) + (0 if game.my_color == "white" else 1)
    node = chess.pgn.read_game(io.StringIO(game.pgn))
    for _ in range(ply + 1):
        if not node.variations:
            return None
        node = node.variations[0]
    return node.clock()


def model_games(games: list[Game]) -> list[Game]:
    """Games with a pre-game rating, minus opponents rated more than MAX_GAP below me before the game."""
    return [
        g for g in games
        if g.my_rating_before is not None
        and g.my_rating_before - g.opponent_rating_before <= MAX_GAP
    ]
