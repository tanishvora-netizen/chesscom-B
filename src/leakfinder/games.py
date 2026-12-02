"""Load my rated games in one time class, oldest first, with my pre-game rating.

Ratings stored in a game are post-game (DECISIONS.md 3), so my pre-game rating
is the rating from my previous game in the same time class.
"""

import io
from dataclasses import dataclass
from datetime import datetime, timezone

import chess.pgn

from leakfinder.chesscom import ChessComClient

DRAW_CODES = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
LOSS_CODES = {"checkmated", "resigned", "timeout", "abandoned", "lose"}
LONG_GAP_DAYS = 14
MONTHS = 12


@dataclass(frozen=True)
class Game:
    url: str
    end_time: datetime
    time_control: str
    my_color: str
    my_score: float
    my_result_code: str
    my_rating_after: int
    opponent: str
    opponent_rating_after: int
    eco: str | None
    opening_url: str | None
    pgn: str
    my_rating_before: int | None
    days_since_previous: float | None

    @property
    def opponent_rating_before(self) -> int | None:
        # Measured exact in 29 of 30 games, off by 3 in the last (spikes/phase1/opponent_estimate.py).
        if self.my_rating_before is None:
            return None
        return self.opponent_rating_after + (self.my_rating_after - self.my_rating_before)

    @property
    def long_gap(self) -> bool:
        return self.days_since_previous is not None and self.days_since_previous > LONG_GAP_DAYS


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
            my_result_code=me["result"],
            my_rating_after=me["rating"],
            opponent=them["username"],
            opponent_rating_after=them["rating"],
            eco=headers.get("ECO"),
            opening_url=g.get("eco"),
            pgn=g["pgn"],
            my_rating_before=previous.my_rating_after if previous else None,
            days_since_previous=(end_time - previous.end_time).total_seconds() / 86400 if previous else None,
        )
        games.append(game)
        previous = game
    return games
