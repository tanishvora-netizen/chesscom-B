"""Phase 0 gate: can one game get through Stockfish, a facts packet, one LLM call and a validator?

Throwaway. Each stage prints what it produced so the output can be checked by hand.
"""

import io
import json
import math
import os
import re
import sys

import chess
import chess.engine
import chess.pgn
from pydantic import BaseModel

from leakfinder.chesscom import ChessComClient
from leakfinder.config import ROOT, load_settings

NODES = 200_000
MATE_CP = 10_000
MODEL = "claude-sonnet-5-5"
ENGINE_LINE_PLIES = 6

settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
me = settings.username


def section(title):
    print(f"\n=== {title} ===")


# Stage 1: pick the most recent rated blitz game that was played out.
games = [
    g for g in client.recent_games(me, months=1)
    if g["time_class"] == settings.time_class and g["rules"] == "chess" and g["rated"]
    and g["white"]["result"] != "aborted"
]
game = max(games, key=lambda g: g["end_time"])
pgn = chess.pgn.read_game(io.StringIO(game["pgn"]))
my_color = chess.WHITE if game["white"]["username"].lower() == me else chess.BLACK
nodes = list(pgn.mainline())

section("1. game")
print(game["url"])
print(f"I played {'White' if my_color else 'Black'}, {len(nodes)} plies, "
      f"ECO {pgn.headers.get('ECO')}, result {pgn.headers.get('Result')}")


# Stage 2: Stockfish on every position, cached by FEN.
cache_file = ROOT / ".cache" / "engine_spike.json"
cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}

engine = chess.engine.SimpleEngine.popen_uci(settings.stockfish_path)
engine.configure({"Threads": 1, "Hash": 64})


def analyse(board):
    """Centipawns for the side to move, plus the engine's line in UCI."""
    fen = board.fen()
    if fen not in cache:
        if board.is_game_over():
            outcome = board.outcome()
            cp = 0 if outcome.winner is None else -MATE_CP
            cache[fen] = {"cp": cp, "pv": []}
        else:
            # game=object() makes python-chess send ucinewgame, so each eval starts from an empty hash.
            info = engine.analyse(board, chess.engine.Limit(nodes=NODES), game=object())
            cache[fen] = {
                "cp": info["score"].relative.score(mate_score=MATE_CP),
                "pv": [m.uci() for m in info.get("pv", [])],
            }
    return cache[fen]


boards = [pgn.board()] + [n.board() for n in nodes]
evals = [analyse(b) for b in boards]
engine.quit()
cache_file.parent.mkdir(exist_ok=True)
cache_file.write_text(json.dumps(cache))

section("2. stockfish")
print(f"{len(evals)} positions evaluated at {NODES} nodes")
print("first 8 evals (cp, side to move):", [e["cp"] for e in evals[:8]])


# Stage 3: Lichess win% and swings for my moves.
def win_pct(cp):
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def label(swing):
    if swing >= 30:
        return "game-changing"
    if swing >= 15:
        return "costly"
    if swing >= 7:
        return "slip"
    return None


moments = []
for i, node in enumerate(nodes):
    before_board = boards[i]
    if before_board.turn != my_color:
        continue
    before = win_pct(evals[i]["cp"])
    after = win_pct(-evals[i + 1]["cp"])
    swing = before - after
    # Spike rule for "already decided": I was already lost, or I am still clearly winning after the move.
    if before <= 10 or after >= 90:
        continue
    if label(swing) is None:
        continue
    line_board = before_board.copy()
    engine_line = []
    for uci in evals[i]["pv"][:ENGINE_LINE_PLIES]:
        move = chess.Move.from_uci(uci)
        engine_line.append(line_board.san(move))
        line_board.push(move)
    moments.append({
        "ply": i + 1,
        "move_number": before_board.fullmove_number,
        "fen": before_board.fen(),
        "played": before_board.san(node.move),
        "engine_line": engine_line,
        "win_before": round(before, 1),
        "win_after": round(after, 1),
        "swing": round(swing, 1),
        "label": label(swing),
        "clock_seconds": round(node.clock()) if node.clock() is not None else None,
    })

section("3. swings on my moves")
for m in moments:
    print(f"move {m['move_number']:>3} {m['played']:<7} {m['win_before']:>5} -> {m['win_after']:>5}  "
          f"swing {m['swing']:>5}  {m['label']}")
if not moments:
    sys.exit("STOP: no labelled swings in this game")


# Stage 4: top 3 moments into a facts packet.
top = sorted(moments, key=lambda m: m["swing"], reverse=True)[:3]
top.sort(key=lambda m: m["ply"])
packet = {
    "player_color": "white" if my_color else "black",
    "moments": [
        {"id": f"M{k}", **{key: m[key] for key in (
            "move_number", "fen", "played", "engine_line", "win_before", "win_after", "label", "clock_seconds")}}
        for k, m in enumerate(top, start=1)
    ],
}
packet_json = json.dumps(packet, separators=(",", ":"))

section("4. facts packet")
print(json.dumps(packet, indent=1))
print(f"{len(packet_json)} bytes compact")


# Stage 5: one LLM call with structured output.
class Claim(BaseModel):
    fact_id: str
    text: str
    moves_mentioned: list[str]


class Report(BaseModel):
    headline: str
    claims: list[Claim]


SYSTEM = """You explain the moves that cost a club player the most win% using only the facts packet you are given.
Rules:
- Every claim cites exactly one moment ID from the packet in fact_id.
- Mention only moves that appear in that moment's "played" field or its "engine_line". Write moves in SAN exactly as the packet does, and list every move you mention in moves_mentioned.
- Use the win% numbers as given. Do not compute new numbers.
- Do not invent reasons the packet does not state. If you do not know why a move lost win%, say what the engine preferred and the win% change.
- Write one claim per moment, two sentences at most."""

section("5. llm call")
api_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("LEAKFINDER_ANTHROPIC_KEY")
report = None
if not api_key:
    print("SKIPPED: no Anthropic key visible in this shell")
else:
    import anthropic

    llm = anthropic.Anthropic(api_key=api_key)
    response = llm.beta.messages.parse(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": f"Facts packet:\n{packet_json}"}],
        output_format=Report,
    )
    print(f"stop_reason {response.stop_reason}, model {response.model}, "
          f"tokens in {response.usage.input_tokens} out {response.usage.output_tokens}")
    if response.stop_reason == "refusal":
        print("refused:", response.stop_details)
    else:
        report = response.parsed_output
        print(report.model_dump_json(indent=1))


# Stage 6: first-draft validator.
SAN_PATTERN = re.compile(r"\b(?:O-O-O|O-O|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?)")


def validate(report_dict, packet):
    by_id = {m["id"]: m for m in packet["moments"]}
    errors = []
    for n, claim in enumerate(report_dict["claims"], start=1):
        moment = by_id.get(claim["fact_id"])
        if moment is None:
            errors.append(f"claim {n}: unknown fact id {claim['fact_id']}")
            continue
        allowed = {moment["played"], *moment["engine_line"]}
        board = chess.Board(moment["fen"])
        legal_now = {board.san(m) for m in board.legal_moves}
        mentioned = set(claim["moves_mentioned"]) | set(SAN_PATTERN.findall(claim["text"]))
        for move in sorted(mentioned):
            if move not in allowed:
                where = "legal here but" if move in legal_now else "not legal here and"
                errors.append(f"claim {n} ({claim['fact_id']}): {move} is {where} not in the packet")
        first_moves = {moment["played"], moment["engine_line"][0]} if moment["engine_line"] else {moment["played"]}
        for move in first_moves - legal_now:
            errors.append(f"claim {n} ({claim['fact_id']}): packet move {move} is not legal from the FEN")
    return errors


section("6. validator")
if report is not None:
    errors = validate(report.model_dump(), packet)
    print("real response:", "PASS" if not errors else errors)

# A hand-written bad report, to check the validator catches what it should.
m1 = packet["moments"][0]
board = chess.Board(m1["fen"])
legal_but_absent = next(board.san(m) for m in board.legal_moves
                        if board.san(m) not in {m1["played"], *m1["engine_line"]})
illegal = next(c for c in ("Kd4", "Qa8", "Nh1", "Bb1", "Rh5") if c not in {board.san(m) for m in board.legal_moves})
bad = {"claims": [
    {"fact_id": "M9", "text": "This moment does not exist.", "moves_mentioned": []},
    {"fact_id": "M1", "text": f"Better was {legal_but_absent}.", "moves_mentioned": [legal_but_absent]},
    {"fact_id": "M1", "text": f"Better was {illegal}.", "moves_mentioned": []},
    {"fact_id": "M1", "text": f"You played {m1['played']}.", "moves_mentioned": [m1["played"]]},
]}
print("planted bad report (expect 3 errors, claim 4 clean):")
for e in validate(bad, packet):
    print(" ", e)
