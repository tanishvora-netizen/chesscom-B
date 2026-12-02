import json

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
