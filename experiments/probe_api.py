"""Dump what real API responses look like before relying on any field."""

from collections import Counter

from leakfinder.chesscom import ChessComClient
from leakfinder.config import load_settings

settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)

archives = client.archive_urls(settings.username)
print(f"{len(archives)} monthly archives, oldest {archives[0].split('/games/')[1]}, newest {archives[-1].split('/games/')[1]}")

games = client.recent_games(settings.username, months=6)
print(f"{len(games)} games in the last 6 archives")
print("by (time_class, rules, rated):")
for key, n in Counter((g.get("time_class"), g.get("rules"), g.get("rated")) for g in games).most_common():
    print(f"  {key}: {n}")

sample = next(g for g in reversed(games) if g.get("time_class") == settings.time_class)
print("\ntop-level keys of one game:", sorted(sample))
print("keys of game['white']:", sorted(sample["white"]))
print("sample:", {k: sample[k] for k in ("url", "time_control", "end_time", "rated", "time_class", "rules", "eco") if k in sample})
print("white:", {k: v for k, v in sample["white"].items() if k != "@id"})
print("black:", {k: v for k, v in sample["black"].items() if k != "@id"})
print("pgn headers:\n" + "\n".join(line for line in sample["pgn"].splitlines() if line.startswith("[")))
print("first pgn move line:", next(line for line in sample["pgn"].splitlines() if line and not line.startswith("["))[:160])
print("\nclient stats:", client.stats)
