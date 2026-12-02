"""Phase 2: how often is the engine line short, and how many moments does the "already decided" rule remove?"""

from collections import Counter

from leakfinder.chesscom import ChessComClient
from leakfinder.config import load_settings
from leakfinder.engine import load_fixture
from leakfinder.games import MONTHS, load_games
from leakfinder.moments import LINE_PLIES, already_decided, label, swings

settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
games = [(g, load_fixture(g.url)) for g in load_games(client, settings.username, settings.time_class, MONTHS)]
games = [(g, e) for g, e in games if e is not None]
print(f"{len(games)} games with engine fixtures")

positions = [p for _, e in games for p in e if p["pv"]]
lengths = Counter(min(len(p["pv"]), LINE_PLIES) for p in positions)
print(f"\nengine line length over {len(positions)} positions (capped at {LINE_PLIES}):")
for n in range(1, LINE_PLIES + 1):
    print(f"  {n}{'+' if n == LINE_PLIES else ' '} plies: {lengths[n]:>6}  {lengths[n] / len(positions):.1%}")

rows = [r for g, e in games for r in swings(g, e)]
labelled = [r for r in rows if label(r["swing"])]
print(f"\n{len(rows)} of my moves, {len(labelled)} with a label")
print("label counts:", dict(Counter(label(r["swing"]) for r in labelled)))

for lost, winning in ((5, 95), (10, 90), (15, 85), (20, 80)):
    kept = [r for r in labelled if not (r["win_before"] <= lost or r["win_after"] >= winning)]
    gone = [r for r in labelled if r not in kept]
    print(f"skip if before <= {lost:>2} or after >= {winning}: removes {len(gone):>4} "
          f"({len(gone) / len(labelled):.0%}), by label {dict(Counter(label(r['swing']) for r in gone))}")

decided_big = [r for r in labelled if already_decided(r) and r["swing"] >= 30]
print(f"\ngame-changing swings the current rule (10/90) removes: {len(decided_big)}")
for r in decided_big[:5]:
    print(f"  move {r['move_number']} {r['played']}: {r['win_before']} -> {r['win_after']}")
