import pytest

from leakfinder.moments import full_line, headline, label, win_pct

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def test_win_pct_is_50_at_zero_and_symmetric():
    assert win_pct(0) == pytest.approx(50)
    assert win_pct(300) + win_pct(-300) == pytest.approx(100)


@pytest.mark.parametrize("swing, expected", [(6.9, None), (7, "slip"), (15, "costly"), (30, "game-changing")])
def test_label_thresholds(swing, expected):
    assert label(swing) == expected


def test_headline_counts_labels_from_the_packet():
    packet = {"moments": [{"label": "costly"}, {"label": "costly"}, {"label": "slip"}]}
    assert headline(packet) == "This game had 2 costly moves and 1 slip."


def test_headline_lists_three_labels_with_commas():
    packet = {"moments": [{"label": "slip"}, {"label": "game-changing"}, {"label": "costly"}]}
    assert headline(packet) == "This game had 1 game-changing move, 1 costly move and 1 slip."


def test_short_line_comes_from_cache_or_needs_an_engine():
    cache = {START: ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6"]}
    assert full_line(None, START, ["e2e4"], cache) == cache[START]
    with pytest.raises(LookupError):
        full_line(None, START, ["e2e4"], {})
