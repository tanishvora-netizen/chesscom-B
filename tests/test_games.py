import pytest

from leakfinder.games import load_games

ME = "popularvines"


def raw_game(n, white, black, white_result, black_result, white_rating, black_rating):
    return {
        "url": f"https://www.chess.com/game/live/{n}",
        "pgn": '[ECO "B01"]\n\n1. e4 d5 *',
        "time_control": "180",
        "end_time": 1_790_000_000 + n * 3600,
        "rated": True,
        "time_class": "blitz",
        "rules": "chess",
        "white": {"username": white, "result": white_result, "rating": white_rating},
        "black": {"username": black, "result": black_result, "rating": black_rating},
        "eco": "https://www.chess.com/openings/Scandinavian-Defense",
    }


class FakeClient:
    def __init__(self, games):
        self.games = games

    def recent_games(self, username, months):
        return self.games


def test_black_game_reads_my_side():
    raw = [raw_game(1, "someone", "PopularVines", "win", "resigned", 1910, 1985)]
    [game] = load_games(FakeClient(raw), ME, "blitz", 6)
    assert game.my_color == "black"
    assert game.my_score == 0.0
    assert game.my_rating_after == 1985
    assert game.opponent == "someone"
    assert game.opponent_rating_after == 1910


def test_pre_game_rating_is_previous_post_game_rating():
    raw = [
        raw_game(2, ME, "b", "win", "resigned", 2000, 1950),
        raw_game(1, "a", ME, "win", "checkmated", 1990, 1992),
    ]
    first, second = load_games(FakeClient(raw), ME, "blitz", 6)
    assert first.my_rating_before is None
    assert second.my_rating_before == 1992


def test_unknown_result_code_raises():
    raw = [raw_game(1, ME, "b", "bughousepartnerlose", "win", 2000, 1950)]
    with pytest.raises(ValueError, match="bughousepartnerlose"):
        load_games(FakeClient(raw), ME, "blitz", 6)
