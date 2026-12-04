"""Small client for the Chess.com public API.

Chess.com wants serial requests and a User-Agent with contact info, so this makes
one request at a time, caches responses on disk by ETag and backs off on 429s.
"""

import hashlib
import json
import time
from pathlib import Path

import httpx

API = "https://api.chess.com/pub"
MAX_RETRIES = 5


class ChessComClient:
    def __init__(self, contact_email: str, cache_dir: Path):
        self.cache_dir = cache_dir / "chesscom"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.http = httpx.Client(
            headers={"User-Agent": f"leakfinder/0.1 (contact: {contact_email})"},
            timeout=30,
        )
        self.stats = {"fetched": 0, "not_modified": 0, "retries": 0}

    def get(self, url: str) -> dict:
        cache_file = self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".json")
        cached = json.loads(cache_file.read_text()) if cache_file.exists() else None

        headers = {}
        if cached and cached.get("etag"):
            headers["If-None-Match"] = cached["etag"]

        for attempt in range(MAX_RETRIES):
            response = self.http.get(url, headers=headers)
            if response.status_code != 429:
                break
            self.stats["retries"] += 1
            wait = float(response.headers.get("Retry-After", 2**attempt))
            time.sleep(wait)
        else:
            raise RuntimeError(f"still getting 429s after {MAX_RETRIES} tries: {url}")

        if response.status_code == 304 and cached:
            self.stats["not_modified"] += 1
            return cached["body"]

        response.raise_for_status()
        self.stats["fetched"] += 1
        body = response.json()
        cache_file.write_text(json.dumps({
            "url": url,
            "etag": response.headers.get("ETag"),
            "body": body,
        }))
        return body

    def archive_urls(self, username: str) -> list[str]:
        return self.get(f"{API}/player/{username}/games/archives")["archives"]

    def recent_games(self, username: str, months: int) -> list[dict]:
        games = []
        for url in self.archive_urls(username)[-months:]:
            games.extend(self.get(url)["games"])
        return games


class SnapshotClient:
    """Stands in for ChessComClient in load_games, reading data/games.json instead of the API."""

    def __init__(self, path: Path):
        self.games = json.loads(path.read_text())

    def recent_games(self, username: str, months: int) -> list[dict]:
        return self.games
