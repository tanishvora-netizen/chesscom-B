"""Loads my rated games for one time class, oldest first.

Chess.com stores post-game ratings (DECISIONS.md #3), so my rating going into a
game is my rating after the previous one in the same time class.
"""

import io
from dataclasses import dataclass
from datetime import datetime, timezone

import chess.pgn

from leakfinder.chesscom import ChessComClient

DRAW_CODES = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
LOSS_CODES = {"checkmated", "resigned", "timeout", "abandoned", "lose"}
MONTHS = 12


@dataclass(frozen=True)
class Game:
    url: str
    end_time: datetime
    time_control: str
    my_color: str
    my_score: float
    my_rating_after: int
    opponent: str
    opponent_rating_after: int
    eco: str | None
    pgn: str
    my_rating_before: int | None

    @property
    def opponent_rating_before(self) -> int | None:
        # exact in 29/30 games I checked, 3 points off in the other (experiments/opponent_estimate.py)
        if self.my_rating_before is None:
            return None
        return self.opponent_rating_after + (self.my_rating_after - self.my_rating_before)


def score(code: str) -> float:
    if code == "win":
        return 1.0
    if code in DRAW_CODES:
        return 0.5
    if code in LOSS_CODES:
        return 0.0
    raise ValueError(f"unknown result code {code!r}")


def load_games(client: ChessComClient, username: str, time_class: str, months: int) -> list[Game]:
    raw = [
        g for g in client.recent_games(username, months)
        if g["time_class"] == time_class and g["rules"] == "chess" and g["rated"]
        and "aborted" not in (g["white"]["result"], g["black"]["result"])
    ]
    raw.sort(key=lambda g: g["end_time"])

    games = []
    previous = None
    for g in raw:
        is_white = g["white"]["username"].lower() == username
        me, them = (g["white"], g["black"]) if is_white else (g["black"], g["white"])
        end_time = datetime.fromtimestamp(g["end_time"], tz=timezone.utc)
        headers = chess.pgn.read_headers(io.StringIO(g["pgn"]))
        game = Game(
            url=g["url"],
            end_time=end_time,
            time_control=g["time_control"],
            my_color="white" if is_white else "black",
            my_score=score(me["result"]),
            my_rating_after=me["rating"],
            opponent=them["username"],
            opponent_rating_after=them["rating"],
            eco=headers.get("ECO"),
            pgn=g["pgn"],
            my_rating_before=previous.my_rating_after if previous else None,
        )
        games.append(game)
        previous = game
    return games
