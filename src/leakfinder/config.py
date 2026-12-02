import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    username: str
    contact_email: str
    time_class: str
    stockfish_path: str
    cache_dir: Path


def load_settings(need_chesscom: bool = True) -> Settings:
    username = os.environ.get("CHESSCOM_USER", "").strip().lower()
    email = os.environ.get("CONTACT_EMAIL", "").strip()
    if need_chesscom and (not username or not email):
        raise SystemExit("Set CHESSCOM_USER and CONTACT_EMAIL in .env (see .env.example).")
    return Settings(
        username=username,
        contact_email=email,
        time_class=os.environ.get("TIME_CLASS", "blitz"),
        stockfish_path=os.environ.get("STOCKFISH_PATH", "stockfish"),
        cache_dir=ROOT / ".cache",
    )
