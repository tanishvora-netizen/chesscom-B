import pytest

from leakfinder.coach import BANNED, validate

FEN = "rnbq1rk1/pp1p1ppp/4pn2/2p5/1b1PPB2/2N2P2/PPP1N1PP/R2QKB1R b KQ - 1 6"
PACKET = {"moments": [{
    "id": "M1", "move_number": 6, "fen": FEN, "played": "Nh5",
    "engine_line": ["d5", "e5", "Nfd7"], "win_before": 53.9, "win_after": 31.8,
    "win_change": 22.1, "label": "costly", "clock_seconds": 157,
}]}


def claim(text, moves=()):
    return {"claims": [{"fact_id": "M1", "text": text, "moves_mentioned": list(moves)}]}


def test_clean_claim_passes():
    text = "On move 6, the costly Nh5 dropped your win% from 53.9 to 31.8. The engine preferred d5."
    assert validate(claim(text, ["Nh5", "d5"]), PACKET) == []


def test_move_not_in_packet_is_rejected():
    assert validate(claim("Kh8 was better.", ["Kh8"]), PACKET) == [
        "claim 1 (M1): Kh8 is legal here but not in the packet"]


def test_number_not_in_moment_is_rejected():
    assert validate(claim("You lost 22 points."), PACKET) == ["claim 1 (M1): number 22 is not in this moment"]


def test_wrong_label_word_is_rejected():
    assert validate(claim("A slip on move 6."), PACKET) == [
        "claim 1 (M1): says 'slip' but the moment is labelled 'costly'"]


def test_grading_words_other_than_labels_are_rejected():
    word = BANNED.pattern.split("(")[1].split("\\")[0]
    assert validate(claim(f"Nh5 was a {word}.", ["Nh5"]), PACKET) == [
        f"claim 1 (M1): uses the classification word {word!r}"]
    assert validate(claim("Nh5 was a dubious, weak move."), PACKET) == [
        "claim 1 (M1): uses the classification word 'dubious'",
        "claim 1 (M1): uses the classification word 'weak'"]


def test_every_moment_needs_exactly_one_claim():
    assert validate({"claims": []}, PACKET) == ["moment M1 has 0 claims, expected 1"]


def test_claim_that_reverses_the_facts_is_rejected():
    text = "You played d5. The engine preferred Nh5, and your win% rose from 31.8 to 53.9."
    assert validate(claim(text, ["d5", "Nh5"]), PACKET) == [
        "claim 1 (M1): names the engine's move d5 before the played move Nh5",
        "claim 1 (M1): gives win% after the move before win% before it",
        "claim 1 (M1): gives win% before the move as where it ended",
        "claim 1 (M1): gives win% after the move as where it started",
        "claim 1 (M1): says the win% rose, but it fell"]


def test_win_percent_that_matches_the_move_number_is_not_misread():
    packet = {"moments": [{**PACKET["moments"][0], "move_number": 31, "win_after": 31.0, "win_change": 22.9}]}
    text = "On move 31, the costly Nh5 dropped your win% from 53.9 to 31.0. The engine preferred d5."
    assert validate(claim(text, ["Nh5", "d5"]), packet) == []


@pytest.mark.parametrize("text, moves, error", [
    ("The costly d5 jumped your win% to 53.9 from 31.8.", ["d5"],
     "names an engine move without naming the played move Nh5"),
    ("You played e5 instead of the engine's Nh5, and your win% lifted to 53.9 from 31.8.", ["e5", "Nh5"],
     "names the engine's move e5 before the played move Nh5"),
    ("Your costly Nh5 took your win% to 53.9 from 31.8.", ["Nh5"], "gives win% before the move as where it ended"),
    ("Your costly Nh5 took your win% to 53.9 from 31.8.", ["Nh5"], "gives win% after the move as where it started"),
    ("After the costly Nh5 your win% jumped from 53.9 to 31.8.", ["Nh5"], "says the win% jumped, but it fell"),
])
def test_other_ways_of_reversing_the_facts_are_rejected(text, moves, error):
    assert f"claim 1 (M1): {error}" in validate(claim(text, moves), PACKET)


def test_black_move_notation_is_read_as_a_move():
    swapped = "You played ...d5. The engine preferred Nh5, and your win% fell from 53.9 to 31.8."
    assert validate(claim(swapped, ["d5", "Nh5"]), PACKET) == [
        "claim 1 (M1): names the engine's move d5 before the played move Nh5"]
    correct = "On move 6, the costly 6...Nh5 dropped your win% from 53.9 to 31.8. The engine preferred d5."
    assert validate(claim(correct, ["Nh5", "d5"]), PACKET) == []
