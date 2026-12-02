from datetime import datetime, timezone

import pytest

from leakfinder.games import Game
from leakfinder.stats import expected_score, model_games, my_clock_after_move

PGN = """[Event "Live Chess"]

1. e4 {[%clk 0:02:59.9]} 1... e5 {[%clk 0:02:58.1]} 2. Nf3 {[%clk 0:02:57]} 2... Nc6 {[%clk 0:02:55.5]} 1-0
"""


def game(my_before=2000, my_after=2008, opp_after=1992, color="white", pgn=PGN):
    return Game(
        url="u", end_time=datetime(2026, 1, 1, tzinfo=timezone.utc), time_control="180",
        my_color=color, my_score=1.0, my_result_code="win", my_rating_after=my_after,
        opponent="o", opponent_rating_after=opp_after, eco="C44", opening_url=None, pgn=pgn,
        my_rating_before=my_before, days_since_previous=0.1,
    )


def test_opponent_estimate_adds_my_change_back():
    assert game().opponent_rating_before == 2000


def test_expected_score_equal_ratings_and_400_points():
    assert expected_score(game(), white_bonus=0) == pytest.approx(0.5)
    stronger = game(my_before=2400, my_after=2401, opp_after=1999)
    assert expected_score(stronger, white_bonus=0) == pytest.approx(10 / 11)


def test_white_bonus_moves_white_up_and_black_down():
    assert expected_score(game(color="white"), white_bonus=30) > 0.5
    assert expected_score(game(color="black"), white_bonus=30) < 0.5


def test_model_games_drops_missing_rating_and_huge_gap():
    no_rating = game(my_before=None)
    huge_gap = game(my_before=2000, my_after=2000, opp_after=1500)
    edge = game(my_before=2000, my_after=2000, opp_after=1600)
    assert model_games([no_rating, huge_gap, edge]) == [edge]


def test_clock_after_my_move():
    assert my_clock_after_move(game(color="white"), 2) == pytest.approx(177)
    assert my_clock_after_move(game(color="black"), 2) == pytest.approx(175.5)
    assert my_clock_after_move(game(color="black"), 3) is None
