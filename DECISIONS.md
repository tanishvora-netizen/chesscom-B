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

## 8. Stats use the last 6 monthly archives

The account has 110 monthly archives, one per month with games. The last 6 run from June to November 2026, with no games in October, and hold 422 rated blitz games after aborted games are dropped. 267 of them are from August.

The 6 archives before that, December 2025 to May 2026, hold 252 more games. My mean post-game rating in those months was between 1929 and 2043. In the chosen window it was between 1946 and 2078. Those older games are close to my current level, so adding them would narrow the intervals without mixing in a different player. The window was chosen before this was measured.

## Open for phase 1

- Time controls. 412 of 423 blitz games are 3+0 and 11 are 3+2. A clock reading at move 20 only compares across games with the same time control.
- Opponent pre-game ratings. Chess.com uses Glicko, so an opponent's rating change is not exactly minus mine. The error of "opponent's post-game rating plus my change" may depend on who won, which would leak the result. It needs to be measured separately for wins and losses.

## Open for phase 2

Found in the run of `spikes/phase0/one_game_end_to_end.py` on game 188287517202.

- M1's engine line is one move long ("d5"). Stockfish returned a one-move principal variation at 200k nodes for that position. The packet needs a minimum line length or a reason it can be short.
- The spike skips a moment when win% before the move is at most 10 or win% after is at least 90. Those thresholds are placeholders.
- The validator checks claims but not the headline. The real response's headline said "Three costly moves" while only M1 and M2 are labelled costly and M3 is labelled a slip. The headline passed because nothing checks it.
