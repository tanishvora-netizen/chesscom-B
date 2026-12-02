"""Phase 1: Elo expected score with a fitted White bonus, calibration, and residual groups."""

from leakfinder.chesscom import ChessComClient
from leakfinder.config import load_settings
from leakfinder.games import MONTHS, load_games
from leakfinder.stats import (
    calibration, expected_score, model_games, fit_white_bonus, log_loss, my_clock_after_move, residual_groups,
)

settings = load_settings()
client = ChessComClient(settings.contact_email, settings.cache_dir)
all_games = load_games(client, settings.username, settings.time_class, MONTHS)
games = model_games(all_games)
print(f"{len(all_games)} games in {MONTHS} archives, {len(games)} used, "
      f"{all_games[0].end_time.date()} to {all_games[-1].end_time.date()}")

bonus = fit_white_bonus(games)
print(f"\nfitted White bonus: {bonus} Elo, log loss {log_loss(games, bonus):.4f} (at 0: {log_loss(games, 0):.4f})")
mean_expected = sum(expected_score(g, bonus) for g in games) / len(games)
mean_score = sum(g.my_score for g in games) / len(games)
print(f"mean expected {mean_expected:.3f}, mean actual {mean_score:.3f}")

print("\ncalibration by decile of expected score")
for row in calibration(games, bonus):
    print(f"  n {row['n']:>3}  expected {row['expected']:.3f}  actual {row['actual']:.3f}")


def show(title, rows):
    print(f"\n{title}")
    for r in rows:
        interval = f"[{r['low']:+.3f}, {r['high']:+.3f}]" if "low" in r else "under 15 games, no interval"
        print(f"  {str(r['group']):<22} n {r['n']:>3}  residual {r['mean']:+.3f}  {interval}")


show("by color", residual_groups(games, bonus, lambda g: g.my_color))

show("by ECO code (15 games or more)",
     [r for r in residual_groups(games, bonus, lambda g: g.eco) if r["n"] >= 15])


def gap_bucket(g):
    gap = g.opponent_rating_before - g.my_rating_before
    if gap < -100:
        return "1. opp 100+ lower"
    if gap < -25:
        return "2. opp 25-100 lower"
    if gap <= 25:
        return "3. within 25"
    if gap <= 100:
        return "4. opp 25-100 higher"
    return "5. opp 100+ higher"


show("by rating gap (opponent minus me, pre-game)", residual_groups(games, bonus, gap_bucket))

three_zero = [g for g in games if g.time_control == "180"]
clocks = {g.url: my_clock_after_move(g, 20) for g in three_zero}
short = [g for g in three_zero if clocks[g.url] is None]


def clock_bucket(g):
    c = clocks.get(g.url)
    if c is None:
        return None
    if c < 60:
        return "1. under 60 s"
    if c < 90:
        return "2. 60-90 s"
    if c < 120:
        return "3. 90-120 s"
    return "4. 120 s or more"


show(f"by my clock after move 20, 3+0 only ({len(three_zero)} games, {len(short)} ended before move 20)",
     residual_groups(three_zero, bonus, clock_bucket))
show("3+0 games that ended before my move 20",
     residual_groups(short, bonus, lambda g: "ended before move 20"))

previous = {}
for prev, cur in zip(games, games[1:]):
    previous[cur.url] = prev


def after_loss(g):
    prev = previous.get(g.url)
    if prev is None:
        return None
    return "after a loss" if prev.my_score == 0 else "after a win or draw"


show("by previous game's result", residual_groups(games, bonus, after_loss))
