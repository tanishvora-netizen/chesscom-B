import json

import anthropic
import httpx
import pytest

from leakfinder import report
from leakfinder.chesscom import SnapshotClient
from leakfinder.games import load_games
from leakfinder.moments import load_lines_cache
from leakfinder.snapshot import SNAPSHOT, SNAPSHOT_TIME_CLASS, SNAPSHOT_USER

GAME_ID = "188287517202"


@pytest.fixture
def game():
    games = load_games(SnapshotClient(SNAPSHOT), SNAPSHOT_USER, SNAPSHOT_TIME_CLASS, 12)
    return next(g for g in games if report.game_id(g) == GAME_ID)


def store(tmp_path, monkeypatch, game, errors):
    monkeypatch.setattr(report, "EXPLANATIONS", tmp_path)
    packet = report.coach_game(game, None, load_lines_cache(), call_llm=False)["packet"]
    for m in packet["moments"]:
        del m["claim"], m["board"]
    claims = [{"fact_id": m["id"], "text": f"text for {m['id']}", "moves_mentioned": []} for m in packet["moments"]]
    record = {"game": game.url, "meta": {}, "claims": claims, "errors": errors}
    (tmp_path / f"{report.packet_key(packet)}.json").write_text(json.dumps(record))


def test_passed_explanation_is_shown(tmp_path, monkeypatch, game):
    store(tmp_path, monkeypatch, game, errors=[])
    coaching = report.coach_game(game, None, load_lines_cache(), call_llm=False)
    assert [m["claim"] for m in coaching["packet"]["moments"]] == ["text for M1", "text for M2", "text for M3"]


def test_rejected_explanation_is_not_shown(tmp_path, monkeypatch, game):
    store(tmp_path, monkeypatch, game, errors=["claim 1 (M1): number 22 is not in this moment"])
    coaching = report.coach_game(game, None, load_lines_cache(), call_llm=False)
    assert [m["claim"] for m in coaching["packet"]["moments"]] == [None, None, None]


def test_replay_needs_no_engine_or_key(tmp_path, monkeypatch, game):
    monkeypatch.setattr(report, "EXPLANATIONS", tmp_path)
    coaching = report.coach_game(game, None, load_lines_cache(), call_llm=False)
    assert coaching["record"] is None
    assert len(coaching["packet"]["moments"]) == 3


def test_previous_game_counts_games_left_out_of_the_model():
    from datetime import datetime, timezone

    from leakfinder.games import Game

    def g(n, score, my_before, opp_after):
        return Game(
            url=f"u{n}", end_time=datetime(2026, 1, n, tzinfo=timezone.utc), time_control="600",
            my_color="white", my_score=score, my_rating_after=2000, opponent="o",
            opponent_rating_after=opp_after, eco=None, pgn="", my_rating_before=my_before,
        )

    draws = [g(n, 0.5, 2000, 2000) for n in range(1, 11)]
    loss = g(11, 0.0, 2000, 2000)
    win_left_out = g(12, 1.0, 2000, 1000)
    after_win = g(13, 0.5, 2000, 2000)
    groups = dict(report.model_summary([*draws, loss, win_left_out, after_win])["groups"])
    assert [r["group"] for r in groups["Previous game"]] == ["after a win or draw"]


def test_failed_llm_call_still_shows_the_facts_and_stores_nothing(tmp_path, monkeypatch, game):
    monkeypatch.setattr(report, "EXPLANATIONS", tmp_path)

    def fail(packet):
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))

    monkeypatch.setattr(report, "explain", fail)
    coaching = report.coach_game(game, None, load_lines_cache(), call_llm=True)
    assert coaching["llm_error"].startswith("The LLM call failed")
    assert len(coaching["packet"]["moments"]) == 3
    assert list(tmp_path.iterdir()) == []


def test_summary_with_too_few_games_does_not_crash(game):
    assert report.model_summary([])["too_few"] is True
    assert report.model_summary([game] * 5)["too_few"] is True
