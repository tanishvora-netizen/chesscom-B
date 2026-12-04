"""The LLM call that turns a facts packet into sentences, and the validator that checks them."""

import json
import os
import re

import anthropic
import chess
from pydantic import BaseModel

MODEL = "claude-sonnet-5-5"

SYSTEM = """You explain the moves that cost a club player the most win% in one game, using only the facts packet you are given.
Rules:
- Write exactly one claim per moment in the packet, and cite its ID in fact_id.
- Mention only moves that appear in that moment's "played" field or its "engine_line". Write moves in SAN exactly as the packet does, and list every move you mention in moves_mentioned.
- Use numbers only as they appear in that moment: move_number, win_before, win_after, win_change, clock_seconds. Do not compute new numbers.
- If you name how bad a move was, use that moment's label word exactly: "game-changing", "costly" or "slip". Use no other word or noun that grades a move; write "a costly move", not "a costly" followed by another grading word.
- Do not invent reasons the packet does not state. If you do not know why a move was bad, say what the engine preferred and how the win% changed.
- Speak to the player as "you". Do not mention the packet, IDs or field names.
- Two sentences at most per claim."""


class Claim(BaseModel):
    fact_id: str
    text: str
    moves_mentioned: list[str]


class Explanation(BaseModel):
    claims: list[Claim]


def explain(packet: dict) -> tuple[Explanation | None, dict]:
    """Returns (explanation, meta). explanation is None if the model refused."""
    client = anthropic.Anthropic(api_key=os.environ.get("LEAKFINDER_ANTHROPIC_KEY") or None)
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": "Facts packet:\n" + json.dumps(packet, separators=(",", ":"))}],
        output_format=Explanation,
    )
    meta = {
        "stop_reason": response.stop_reason,
        "model": response.model,
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
    }
    if response.stop_reason == "refusal":
        meta["stop_details"] = str(response.stop_details)
        return None, meta
    return response.parsed_output, meta


SAN = re.compile(r"\b(?:O-O-O|O-O|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?)")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
LABELS = ("game-changing", "costly", "slip")
# Words that grade a move, including other sites' move classifications.
# The only grading words allowed are our three LABELS.
BANNED = re.compile(
    r"\b(blunder\w*|mistake\w*|inaccura\w*|brilliant\w*|miss(?:ed|es)?|great move|best|excellent|book move"
    r"|bad|badly|good|weak\w*|poor\w*|dubious\w*|errors?|oversights?|terribl[ey]"
    r"|strong\w*|accura\w*)\b",
    re.IGNORECASE)


# Win% always drops at a labelled moment, so "rose", "gained" etc. means the claim has it backwards.
WRONG_DIRECTION = re.compile(
    r"\b(rose|ris(?:e|es|en|ing)|gain(?:ed|s|ing)?|improv\w*|increas\w*|climb\w*|jump\w*|lift\w*|boost\w*"
    r"|rais\w*|grew|grow\w*|(?:went|goes|go|going) up)\b",
    re.IGNORECASE)


def first_position(text: str, forms: set[str], not_preceded_by: str = r"\w.") -> int | None:
    found = [m.start() for f in forms
             for m in re.finditer(rf"(?<![{not_preceded_by}]){re.escape(f)}(?![\w])", text)]
    return min(found) if found else None


def number_text(x) -> set[str]:
    if x is None:
        return set()
    if isinstance(x, float) and x.is_integer():
        return {str(int(x)), str(x)}
    return {str(x)}


def validate(explanation: dict, packet: dict) -> list[str]:
    by_id = {m["id"]: m for m in packet["moments"]}
    errors = []
    seen = []
    for n, claim in enumerate(explanation["claims"], start=1):
        moment = by_id.get(claim["fact_id"])
        if moment is None:
            errors.append(f"claim {n}: unknown fact id {claim['fact_id']}")
            continue
        seen.append(claim["fact_id"])
        text = claim["text"]
        where = f"claim {n} ({claim['fact_id']})"

        allowed_moves = {moment["played"], *moment["engine_line"]}
        board = chess.Board(moment["fen"])
        legal_now = {board.san(m) for m in board.legal_moves}
        for move in sorted(set(claim["moves_mentioned"]) | set(SAN.findall(text))):
            if move not in allowed_moves:
                how = "legal here but" if move in legal_now else "not legal here and"
                errors.append(f"{where}: {move} is {how} not in the packet")

        allowed_numbers = set()
        for key in ("move_number", "win_before", "win_after", "win_change", "clock_seconds"):
            allowed_numbers |= number_text(moment[key])
        for number in NUMBER.findall(SAN.sub(" ", re.sub(r"\bM\d+\b", " ", text))):
            if number not in allowed_numbers:
                errors.append(f"{where}: number {number} is not in this moment")

        played_at = first_position(text, {moment["played"]}, r"\w")
        engine_moves = [m for m in dict.fromkeys(moment["engine_line"]) if m != moment["played"]]
        if played_at is None and any(first_position(text, {m}, r"\w") is not None for m in engine_moves):
            errors.append(f"{where}: names an engine move without naming the played move {moment['played']}")
        for move in dict.fromkeys(moment["engine_line"]):
            move_at = first_position(text, {move}, r"\w") if move != moment["played"] else None
            if played_at is not None and move_at is not None and move_at < played_at:
                errors.append(f"{where}: names the engine's move {move} before the played move {moment['played']}")

        # Skip numbers that also match another field (move 24 vs 24.0%), since we can't tell which one the text means.
        fields = ("move_number", "win_before", "win_after", "win_change", "clock_seconds")
        other = {k: number_text(moment[k]) for k in fields}
        before_forms = other["win_before"] - set().union(*(v for k, v in other.items() if k != "win_before"))
        after_forms = other["win_after"] - set().union(*(v for k, v in other.items() if k != "win_after"))
        before_at = first_position(text, before_forms)
        after_at = first_position(text, after_forms)
        if before_at is not None and after_at is not None and after_at < before_at:
            errors.append(f"{where}: gives win% after the move before win% before it")
        # catches "to 53.9 from 31.8": numbers in the right order, but start and end swapped
        for form in before_forms:
            if re.search(rf"\bto\s+{re.escape(form)}(?!\w|\.\d)", text, re.IGNORECASE):
                errors.append(f"{where}: gives win% before the move as where it ended")
                break
        for form in after_forms:
            if re.search(rf"\bfrom\s+{re.escape(form)}(?!\w|\.\d)", text, re.IGNORECASE):
                errors.append(f"{where}: gives win% after the move as where it started")
                break
        for word in WRONG_DIRECTION.findall(text):
            errors.append(f"{where}: says the win% {word.lower()}, but it fell")

        for word in LABELS:
            if re.search(rf"\b{word}\b", text, re.IGNORECASE) and word != moment["label"]:
                errors.append(f"{where}: says {word!r} but the moment is labelled {moment['label']!r}")

        for word in BANNED.findall(text):
            errors.append(f"{where}: uses the classification word {word!r}")

    for moment_id in by_id:
        if seen.count(moment_id) != 1:
            errors.append(f"moment {moment_id} has {seen.count(moment_id)} claims, expected 1")
    return errors
