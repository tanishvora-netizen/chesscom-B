import pytest

from leakfinder import app as app_module
from leakfinder import report
from leakfinder.chesscom import SnapshotClient
from leakfinder.snapshot import SNAPSHOT

GAME_ID = "188287517202"


@pytest.fixture
def live(tmp_path, monkeypatch):
    """Live mode on the snapshot, with no network, no engine and the LLM call recorded."""
    monkeypatch.setenv("CHESSCOM_USER", "popularvines")
    monkeypatch.setenv("CONTACT_EMAIL", "test@example.com")
    monkeypatch.setenv("TIME_CLASS", "blitz")
    monkeypatch.setattr(app_module, "ChessComClient", lambda *args: SnapshotClient(SNAPSHOT))
    monkeypatch.setattr(app_module, "analyse_missing", lambda *args: None)
    monkeypatch.setattr(app_module, "open_engine", lambda path: None)
    monkeypatch.setattr(app_module, "save_lines_cache", lambda cache: None)
    monkeypatch.setattr(report, "EXPLANATIONS", tmp_path)
    calls = []

    def fake_explain(game, packet):
        calls.append(game.url)
        return {"game": game.url, "meta": {}, "claims": None, "errors": ["the model refused"]}

    monkeypatch.setattr(report, "explain_and_store", fake_explain)
    return app_module.create_app("live").test_client(), calls


def test_opening_a_game_page_never_calls_the_llm(live):
    client, calls = live
    page = client.get(f"/game/{GAME_ID}")
    assert page.status_code == 200
    assert b"Explain this game" in page.data
    assert calls == []


def test_post_from_another_site_is_refused(live):
    client, calls = live
    response = client.post(f"/game/{GAME_ID}/explain", headers={"Origin": "https://example.com"})
    assert response.status_code == 403
    assert calls == []


def test_post_through_a_rebound_host_is_refused(live):
    client, calls = live
    response = client.post(f"/game/{GAME_ID}/explain",
                           headers={"Host": "evil.example:8000", "Origin": "http://evil.example:8000",
                                    "Sec-Fetch-Site": "same-origin"})
    assert response.status_code == 403
    assert calls == []


def test_a_game_without_analysis_is_not_found(live, monkeypatch):
    client, calls = live
    monkeypatch.setattr(app_module, "coach_game", lambda *args, **kwargs: None)
    assert client.get(f"/game/{GAME_ID}").status_code == 404
    assert client.post(f"/game/{GAME_ID}/explain", headers={"Origin": "http://localhost"}).status_code == 404


def test_post_from_the_app_calls_the_llm_once(live):
    client, calls = live
    response = client.post(f"/game/{GAME_ID}/explain", headers={"Origin": "http://localhost"})
    assert response.status_code == 303
    assert calls == ["https://www.chess.com/game/live/188287517202"]


def test_replay_has_no_explain_route():
    client = app_module.create_app("replay").test_client()
    assert client.post(f"/game/{GAME_ID}/explain").status_code == 404
