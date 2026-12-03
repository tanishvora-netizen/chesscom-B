# Decisions

Each entry says what was chosen and why. Numbers come from the scripts in `spikes/` unless an entry names another source.

## 1. Stockfish 16 from Ubuntu's package

The build machine could not download Stockfish releases from GitHub, and Ubuntu 24.04 ships Stockfish 16. Engine results are committed as fixtures, so replay mode gives the same numbers whatever engine a reader has installed. Live mode on another Stockfish version will give different evaluations.

## 2. One thread, 64 MB hash, hash cleared before every position

Measured with `spikes/phase0/time_stockfish.py`. A 200k-node search takes 0.48 s per position on one thread, so 15 games take about 10.5 minutes. Clearing the hash before each position made reruns identical in 88 of 88 positions and cost nothing in speed. Keeping the hash between positions changed the score or the engine's first move in 84 of 88 positions. A cache keyed by FEN would then depend on the order of the searches. Several threads would also make results vary between runs.

## 3. Game ratings are post-game, so my pre-game rating is my previous game's rating

Measured with `spikes/phase0/sign_test.py` on 422 rated blitz games. In 352 of 353 consecutive decisive pairs, the rating change has the sign of the later game's result (p = 3.9e-104). It matches the earlier game's result in 190 of 353 (p = 0.17). Using the rating stored in a game as a pre-game number would leak that game's result.

Two details came out of the test. Aborted games keep the rating unchanged, so they are dropped. The one pair that broke the rule spans a 20-day break where the rating rose by more than a loss would allow, most likely a refund after an opponent was banned. Ratings can move between games, so the previous game's rating is an estimate, wrong in about 1 of 350 pairs here.

## 4. The accuracies field is not used

It appears in 37 of 423 rated blitz games (9%), and it is a number computed by Chess.com rather than by this project.

## 5. Default sampling, structured output and a validator for the LLM call

claude-sonnet-5-5 returns a 400 for any non-default temperature, so the call cannot be made more repeatable that way. The call uses the model's default sampling. The response must parse into a fixed schema. The validator then checks each claim against the facts packet, with the rules in decision 17.

## 6. Refused requests fall back to another model on the server

The LLM call sends `fallbacks="default"` with the `server-side-fallback-2026-07-01` beta. If the model refuses, the API reruns the same request on a fallback model chosen by refusal category. Each stored explanation records `stop_reason` and `model`, so a fallback shows up in the record.

## 7. The no-mistakes gate runs in the cloud session

Before merging into main or submitting, the no-mistakes CLI runs in the same cloud container that builds the project.

## 8. Stats use the last 12 monthly archives

The account has 110 monthly archives, one per month with games. The last 12 run from December 2025 to November 2026 and hold 674 rated blitz games after aborted games are dropped. My mean post-game rating stayed between 1929 and 2078 in each of those months. Before March 2025 it was near 1800. A 6-archive window was tried first and held 422 games.

## 9. The opponent's pre-game rating is their post-game rating plus my change

Measured with `spikes/phase1/opponent_estimate.py` on 15 wins and 15 losses, against each opponent's real pre-game rating read from their own archives. The estimate was exact in 29 of 30 games and 3 points high in one loss. The opponent's post-game rating alone was 7 points low after my wins and 8 points high after my losses, so using it would leak the result.

## 10. Games against opponents rated more than 400 below me are left out of the model

58 of the 674 games are against 2 opponents rated near 1000, 53 of them against one player. Elo expected 0.990 in those games and I scored 0.853. With them in, the top decile expected 0.949 and scored 0.824. The rule uses only pre-game ratings, so it cannot leak a result. 615 games remain after it and after the first game, which has no pre-game rating.

## 11. Elo expected score with no White bonus

Measured with `spikes/phase1/residuals.py`. The expected score uses only my rating and the opponent's rating before the game. The White bonus is fixed at 0. An earlier version fitted the bonus on the same games the residuals use. That leaked each game's result into its own expected score. It also forced the White and Black residuals to balance, so the Color group could never show an effect. I picked a fixed bonus of 0 over fitting it on other games or dropping the Color group. Mean expected score is 0.512 and mean actual score is 0.521. Every decile is within 0.12 of its expected score.

## 12. Residual groups need 15 games and get a bootstrap 95% interval

A residual is score minus Elo expected score. Intervals come from 2000 bootstrap resamples. Clock groups use 3+0 games only, because 3+2 clocks are not comparable. Two groups had intervals that exclude zero in the 615-game run.

- B40, 16 games, residual -0.270, interval -0.451 to -0.054. Eight ECO codes reach 15 games, so one interval excluding zero by chance is likely. It is a lead to check.
- 120 seconds or more on my clock after move 20, 202 games, residual +0.117, interval +0.053 to +0.179. The clock reading comes from inside the game, so it shows an association, not a cause. Games that ended before my move 20 are left out of the clock groups. Those 64 games had a residual of -0.106, so the clock groups leave out games that went worse than expected.

The previous game is the one just before in the full list, including games left out of the model. Games after a loss had a residual of -0.018, interval -0.075 to +0.040. White games had a residual of +0.012, interval -0.039 to +0.064. Black games had a residual of +0.007, interval -0.046 to +0.061. The rating-gap groups all have intervals that include zero.

## 13. Stockfish runs in 4 processes, one game per process

The run covers all 674 games in the 12-month window. Each process opens its own Stockfish with the settings from decision 2. Each search starts from an empty hash, so the result for a position does not depend on which process ran it or what it ran before. The parallel run matched the phase 0 cache in 88 of 88 positions. The full run took about 2 hours. Fixtures take 9.5 MB and are committed.

## 14. Engine lines are extended to 6 plies

At 200k nodes, 10.3% of positions returned a 1-ply line and 23.6% a 2-ply line (53,218 positions). A one-move line gives the coach nothing to show. When a moment's line is shorter than 6 plies, code searches again from the end of the line with the same settings until it has 6 plies or the game ends. Extended lines are cached in `fixtures/engine_lines.json`, so replay needs no engine.

Options were to show short lines as they are, to search the moment again with more nodes, or to extend the line. Extending keeps the node count fixed and the line deterministic.

## 15. Moves in a decided position are skipped below 10% or above 90%

A move is not a top moment when my win% before it was at most 10 or my win% after it was at least 90. On the full set of 26,381 of my moves, 3,100 have a label.

| Rule | Moves removed | By label |
| --- | --- | --- |
| 5 / 95 | 0 | none |
| 10 / 90 | 76 (2%) | 76 slips |
| 15 / 85 | 158 (5%) | 158 slips |
| 20 / 80 | 231 (7%) | 211 slips, 20 costly |

5/95 can never remove a labelled move, because a 7-point swing cannot start below 5 or end above 95. 10/90 removes only slips in lost or won positions. 20/80 starts removing costly moves, which a player still wants to see. I picked 10/90.

## 16. The headline is written by code

The phase 0 response wrote "Three costly moves" when one of the three was a slip. The headline now comes from the packet's label counts, for example "This game had 1 game-changing move, 1 costly move and 1 slip." The LLM writes only the per-moment claims.

## 17. Validator rules

Each claim must:

- cite a moment ID from the packet, with exactly one claim per moment
- mention only the played move and the moves of that moment's engine line
- use only that moment's numbers: move number, win% before and after, the change, and the clock
- use a label word only if it is that moment's label
- avoid other sites' move-classification names and other words that grade a move

The prompt also tells the model to speak to the player as "you" and not to mention the packet. On the 10 newest games with that prompt, 10 of 10 responses passed the validator. All 10 stopped with end_turn on claude-sonnet-5-5, with 938 to 1286 input and 118 to 607 output tokens.

## Closed from phase 0

- M1's one-move line is now 6 plies (decision 14): "d5 a3 Bxc3+ Nxc3 cxd4 Qxd4".
- The 10/90 thresholds were measured and kept (decision 15).
- The headline no longer comes from the LLM (decision 16).

## 18. The app is server-rendered Flask with boards drawn by python-chess

Options were Flask with server-rendered pages, FastAPI with a JavaScript front end, or Streamlit. Flask keeps the app to one Python file and three templates. python-chess draws each board as SVG with two arrows: red for my move and green for the engine's first move. The page needs no JavaScript. The dev server runs in one thread, because live mode shares one Stockfish process between requests.

## 19. Replay reads a committed snapshot of the games

`fixtures/games.json` holds the 685 blitz games of the 12-month window, 2.3 MB. The loader keeps 674 of them. With the engine results, the cached engine lines and the stored explanations, `make demo` needs no network, no key, no Stockfish and no `.env`. Replay always reads the snapshot as popularvines, whoever CHESSCOM_USER names.

## 20. Explanations are stored under a hash of the model, the prompt and the packet

A change to any of the three gives a new key, so replay never shows text written for other facts or another prompt. A stored explanation keeps the validator's errors. The app shows the claims only when that list is empty. Otherwise it shows the computed facts and the errors.

## 21. The prompt forbids grading words other than the three labels

The first live call outside the eval set followed "game-changing" with another site's grading word. The validator rejected it and the page showed only the facts. The prompt now says to use no grading word other than the label. It does not list the banned words, so the prompt itself names no other site's classification. All stored explanations were regenerated under the new prompt. On the newest 60 games, 60 of 60 passed.

## 22. Fixes from an outside code review

Greptile reviewed the whole project and raised five findings. Each was checked against the code before any change.

- The validator accepted a claim with the facts reversed: "You played d5. The engine preferred Nh5, and your win% rose from 31.8 to 53.9." It now rejects a claim that names an engine-line move before the played move, or names one without the played move. It also rejects "to" before win% before the move, "from" before win% after it, the two numbers in the wrong order, and a list of words that say the win% went up. A number shared with another field of the moment, such as move 24 and 24.0%, is left out of these checks. Greptile showed that a first version could be dodged by other wording. These are pattern checks on free text, so an unusual wording can still pass. Code-written fact sentences would close it fully, but I picked the pattern checks and a README that says what they cover. All 60 stored explanations pass.
- In live mode, opening a game page called the LLM. Any website open in the browser could request those pages from localhost and spend the API key. Game pages now never call the LLM. An "Explain this game" button sends a POST, and the app refuses a POST whose Origin or Sec-Fetch-Site header shows another site. It also refuses a POST whose Host is not localhost, 127.0.0.1 or ::1, which stops a DNS rebinding page. I picked this over running LLM calls only from the command line.
- An LLM request failure showed an error page instead of the game's facts. The page now shows the facts and a message, and stores nothing, so the next try calls the model again.
- The overview crashed for an account with fewer than 10 usable games. It now shows a message in place of the model.
- The Chess.com link on a game page is shown only when it starts with `https://www.chess.com/`.
