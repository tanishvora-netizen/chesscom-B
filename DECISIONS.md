# Decisions

Each entry says what was chosen and why. Numbers come from the scripts in `spikes/phase0/`.

## 1. Stockfish 16 from Ubuntu's package

The build machine could not download Stockfish releases from GitHub, and Ubuntu 24.04 ships Stockfish 16. Engine results are committed as fixtures, so replay mode gives the same numbers whatever engine a reader has installed. Live mode on another Stockfish version will give slightly different evaluations.

## 2. One thread, 64 MB hash, hash cleared before every position

Measured with `spikes/phase0/time_stockfish.py`. A 200k-node search takes 0.48 s per position on one thread, so 15 games take about 10.5 minutes. Clearing the hash before each position made reruns identical in 88 of 88 positions and cost nothing in speed. Keeping the hash between positions changed the score or best move in 84 of 88 positions, which would make a cache keyed by FEN depend on the order positions were searched in. Several threads would also make results vary between runs.

## 3. Game ratings are post-game, so my pre-game rating is my previous game's rating

Measured with `spikes/phase0/sign_test.py` on 422 rated blitz games. In 352 of 353 consecutive decisive pairs, the rating change has the sign of the later game's result (p = 3.9e-104). It matches the earlier game's result in 190 of 353 (p = 0.17). Using the rating stored in a game as a pre-game number would leak that game's result.

Two details came out of the test. Aborted games keep the rating unchanged, so they are dropped. The one pair that broke the rule spans a 20-day break where the rating rose by more than a loss would allow, most likely a refund after an opponent was banned. Ratings can move between games, so the previous game's rating is an estimate, wrong in about 1 of 350 pairs here.

## 4. The accuracies field is not used

It appears in 37 of 423 rated blitz games (9%), and it is a number computed by Chess.com rather than by this project.

## 5. Default sampling, structured output and a validator for the LLM call

claude-sonnet-5-5 returns a 400 for any non-default temperature, so the call cannot be made more repeatable that way. The call uses the model's default sampling. The response must parse into a fixed schema, and the validator rejects any claim that cites a moment not in the facts packet or names a move outside it.

## 6. Refused requests fall back to another model on the server

The LLM call sends `fallbacks="default"` with the `server-side-fallback-2026-07-01` beta. If the model refuses, the API reruns the same request on a fallback model chosen by refusal category. The spike prints `stop_reason` and `model` so a fallback shows up in the output.

## 7. The no-mistakes gate runs in the cloud session

Before merging into main or submitting, the no-mistakes CLI runs in the same cloud container that builds the project.

## 8. Stats use the last 12 monthly archives

The account has 110 monthly archives, one per month with games. The last 12 run from December 2025 to November 2026 and hold 674 rated blitz games after aborted games are dropped. My mean post-game rating stayed between 1929 and 2078 in each of those months. Before March 2025 it was near 1800. A 6-archive window was tried first and held 422 games.

## 9. The opponent's pre-game rating is their post-game rating plus my change

Measured with `spikes/phase1/opponent_estimate.py` on 15 wins and 15 losses, against each opponent's real pre-game rating read from their own archives. The estimate was exact in 29 of 30 games and 3 points high in one loss. The opponent's post-game rating alone was 7 points low after my wins and 8 points high after my losses, so using it would leak the result.

## 10. Games against opponents rated more than 400 below me are left out of the model

58 of the 674 games are against 2 opponents rated near 1000, 53 of them against one player. Elo expected 0.990 in those games and I scored 0.853. With them in, the top decile expected 0.949 and scored 0.824. The rule uses only pre-game ratings, so it cannot leak a result. 615 games remain after it and after the first game, which has no pre-game rating.

## 11. Elo expected score with a fitted White bonus

Measured with `spikes/phase1/residuals.py`. The fitted White bonus is 2 Elo, and log loss is the same to four decimals at 0. Mean expected score is 0.512 and mean actual score is 0.521. Every decile is within 0.11 of its expected score. The bonus is fitted on the same games the residuals use. It is one parameter, so the effect on residuals is small.

## 12. Residual groups need 15 games and get a bootstrap 95% interval

A residual is score minus Elo expected score. Intervals come from 2000 bootstrap resamples. Clock groups use 3+0 games only, because 3+2 clocks are not comparable. Two groups had intervals that exclude zero in the 615-game run.

- B40, 16 games, residual -0.270, interval -0.451 to -0.054. Eight ECO codes reach 15 games, so one interval excluding zero by chance is likely. It is a lead to check, not a finding.
- 120 seconds or more on my clock after move 20, 202 games, residual +0.117, interval +0.052 to +0.178. The clock reading comes from inside the game, so it shows an association, not a cause. Games that ended before my move 20 are left out of the clock groups. Those 64 games had a residual of -0.106, so the clock groups leave out games that went worse than expected.

Games after a loss had a residual of -0.020, interval -0.078 to +0.037. The color and rating-gap groups all have intervals that include zero.

## Open for phase 2

Found in the run of `spikes/phase0/one_game_end_to_end.py` on game 188287517202.

- M1's engine line is one move long ("d5"). Stockfish returned a one-move principal variation at 200k nodes for that position. The packet needs a minimum line length or a reason it can be short.
- The spike skips a moment when win% before the move is at most 10 or win% after is at least 90. Those thresholds are placeholders.
- The validator checks claims but not the headline. The real response's headline said "Three costly moves" while only M1 and M2 are labelled costly and M3 is labelled a slip. The headline passed because nothing checks it.
