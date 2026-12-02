"""Elo expected score and residual groups.

Every input to the expected score is a pre-game number: my previous game's
rating, the opponent estimate from Game.opponent_rating_before, and my color.
"""

import io
import math
import random

import chess.pgn

from leakfinder.games import Game

MIN_GAMES = 15
MAX_GAP = 400
BOOTSTRAP_SAMPLES = 2000


def expected_score(game: Game, white_bonus: float) -> float:
    diff = game.my_rating_before - game.opponent_rating_before
    diff += white_bonus if game.my_color == "white" else -white_bonus
    return 1 / (1 + 10 ** (-diff / 400))


def log_loss(games: list[Game], white_bonus: float) -> float:
    total = 0.0
    for g in games:
        e = expected_score(g, white_bonus)
        total -= g.my_score * math.log(e) + (1 - g.my_score) * math.log(1 - e)
    return total / len(games)


def fit_white_bonus(games: list[Game]) -> float:
    return min(range(-150, 151), key=lambda bonus: log_loss(games, bonus))


def calibration(games: list[Game], white_bonus: float, bins: int = 10) -> list[dict]:
    ranked = sorted(games, key=lambda g: expected_score(g, white_bonus))
    rows = []
    for k in range(bins):
        chunk = ranked[k * len(ranked) // bins:(k + 1) * len(ranked) // bins]
        rows.append({
            "n": len(chunk),
            "expected": sum(expected_score(g, white_bonus) for g in chunk) / len(chunk),
            "actual": sum(g.my_score for g in chunk) / len(chunk),
        })
    return rows


def bootstrap_interval(values: list[float], seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(
        sum(rng.choices(values, k=len(values))) / len(values) for _ in range(BOOTSTRAP_SAMPLES)
    )
    return means[int(0.025 * BOOTSTRAP_SAMPLES)], means[int(0.975 * BOOTSTRAP_SAMPLES) - 1]


def residual_groups(games: list[Game], white_bonus: float, key) -> list[dict]:
    """Mean of score minus expected score per group. key returns None to leave a game out."""
    groups: dict = {}
    for g in games:
        k = key(g)
        if k is not None:
            groups.setdefault(k, []).append(g.my_score - expected_score(g, white_bonus))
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
