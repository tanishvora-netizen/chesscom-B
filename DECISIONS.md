# Decisions

What I chose and why. Unless an entry says otherwise, the numbers come from the scripts in `experiments/`. "The first prototype" is phase 0 in TIMELOG.md.

## 1. Stockfish 16 from Ubuntu's package

The build machine couldn't download Stockfish releases from GitHub, and Ubuntu 24.04 ships Stockfish 16. I went with that. Engine results are committed, so replay gives the same numbers whatever engine you have installed. Live mode on a different Stockfish version will give different evals.

## 2. One thread, 64 MB hash, hash cleared before every position

From `experiments/time_stockfish.py`: a 200k-node search takes 0.48 s per position on one thread, so 15 games take about 10.5 minutes.

Clearing the hash before each position made reruns identical in 88 of 88 positions and didn't cost any speed. Keeping the hash between positions changed the score or the engine's first move in 84 of 88 positions, which means a cache keyed by FEN would depend on the order the searches ran in. More threads would also make results vary between runs.

## 3. Ratings in game data are post-game

Tested with `experiments/sign_test.py` on 422 rated blitz games. In 352 of 353 consecutive decisive pairs, the rating change has the same sign as the later game's result (p = 3.9e-104). It matches the earlier game's result in only 190 of 353 (p = 0.17). Treating the stored rating as a pre-game number would leak that game's result, which is why my pre-game rating comes from the previous game instead.

Two more things came out of the test. Aborted games don't change the rating, which is why I drop them. And the one pair that broke the rule spans a 20-day break where my rating went up by more than a loss would allow, most likely a refund after an opponent got banned. Ratings can move between games like that, so the previous game's rating is an estimate. Here it was wrong in about 1 of 350 pairs.

## 4. Not using the accuracies field

It only shows up in 37 of 423 rated blitz games (9%), and it's a number Chess.com computes, not this project.

## 5. Default sampling, structured output and a validator

claude-sonnet-5-5 returns a 400 for any non-default temperature, so I can't make the call more repeatable that way. The call uses the default sampling, the response has to parse into a fixed schema, and the validator checks each claim against the facts packet (rules in #17).

## 6. Server-side fallback on refusals

The call sends `fallbacks="default"` with the `server-side-fallback-2026-07-01` beta. If the model refuses, the API reruns the same request on a fallback model chosen by refusal category. Each stored explanation records `stop_reason` and `model`, and that's where a fallback would show up.

## 7. The no-mistakes gate runs in the cloud session

The no-mistakes CLI runs before anything is merged into main or submitted, in the same cloud container that builds the project.

## 8. Stats use the last 12 monthly archives

The account has 110 monthly archives, one for each month with games. The last 12 run from December 2025 to November 2026 and hold 674 rated blitz games once aborted games are dropped. My average post-game rating stayed between 1929 and 2078 in each of those months, while before March 2025 it was around 1800. I tried a 6-archive window first, which had 422 games.

## 9. Opponent's pre-game rating is their post-game rating plus my change

Checked with `experiments/opponent_estimate.py` on 15 wins and 15 losses, against each opponent's real pre-game rating from their own archives. The estimate was exact in 29 of 30 games and 3 points high in one loss. The opponent's post-game rating on its own was 7 points low after my wins and 8 points high after my losses, so using it would leak the result.

## 10. Leaving out opponents rated more than 400 below me

58 of the 674 games are against 2 opponents rated around 1000, and 53 of those are against the same player. Elo expected 0.990 in those games and I scored 0.853. With them in, the top decile expected 0.949 and scored 0.824. The rule only looks at pre-game ratings. It can't leak a result. After this rule and dropping the first game (which has no pre-game rating), 615 games are left.

## 11. Elo expected score with no White bonus

From `experiments/residuals.py`. The expected score only uses my rating and the opponent's rating before the game, and the White bonus is fixed at 0.

An earlier version fitted the bonus on the same games the residuals use. That leaked each game's result into its own expected score. It also forced the White and Black residuals to balance out, so the Color group could never show an effect. I went with a fixed bonus of 0 rather than fitting it on other games or dropping the Color group. Mean expected score is 0.512, mean actual score is 0.521, and every decile is within 0.12 of its expected score.

## 12. Residual groups need 15 games and get a bootstrap 95% interval

A residual is score minus Elo expected score, and the intervals come from 2000 bootstrap resamples. Clock groups only use 3+0 games, since 3+2 clocks aren't comparable. In the 615-game run, two groups had intervals that exclude zero:

- B40, 16 games, residual -0.270, interval -0.451 to -0.054. Eight ECO codes reach 15 games, so one of them excluding zero by chance is likely. It's a lead to check.
- 120 seconds or more on my clock after move 20, 202 games, residual +0.117, interval +0.053 to +0.179. Because the clock reading comes from inside the game, this is an association and not a cause. Games that ended before my move 20 aren't in the clock groups. Those 64 games had a residual of -0.106, so the clock groups leave out games that went worse than expected.

"Previous game" means the game just before in the full list, including games left out of the model. Games after a loss had a residual of -0.018 (interval -0.075 to +0.040). White games: +0.012 (-0.039 to +0.064). Black games: +0.007 (-0.046 to +0.061). The rating-gap groups all have intervals that include zero.

## 13. Stockfish runs in 4 processes, one game per process

The run covers all 674 games in the 12-month window. Each process opens its own Stockfish with the settings from #2, and every search starts from an empty hash, so a position's result doesn't depend on which process ran it or what it ran before. The parallel run matched the first prototype's cache in 88 of 88 positions. The full run took about 2 hours, and the evals take up 9.5 MB in `data/engine/`.

## 14. Engine lines are extended to 6 plies

At 200k nodes, 10.3% of positions came back with a 1-ply line and 23.6% with a 2-ply line (out of 53,218 positions). A one-move line gives the coach nothing to show. So when a moment's line is shorter than 6 plies, code searches again from the end of the line with the same settings until it has 6 plies or the game ends. Extended lines are cached in `data/engine_lines.json`. Replay doesn't need an engine.

The other options were showing short lines as they are, or searching the moment again with more nodes. Extending keeps the node count fixed and the line deterministic.

## 15. Skipping moves in decided positions (below 10% or above 90%)

A move can't be a top moment if my win% before it was 10 or less, or my win% after it was 90 or more. Out of all 26,381 of my moves, 3,100 have a label.

| Rule | Moves removed | By label |
| --- | --- | --- |
| 5 / 95 | 0 | none |
| 10 / 90 | 76 (2%) | 76 slips |
| 15 / 85 | 158 (5%) | 158 slips |
| 20 / 80 | 231 (7%) | 211 slips, 20 costly |

5/95 can never remove a labelled move, since a 7-point swing can't start below 5 or end above 95. 10/90 only removes slips in positions that were already lost or won. 20/80 starts removing costly moves, which a player would still want to see. I went with 10/90.

## 16. Code writes the headline

In the first prototype, the LLM wrote "Three costly moves" when one of the three was a slip. The headline now comes from the label counts in the packet, e.g. "This game had 1 game-changing move, 1 costly move and 1 slip." The LLM only writes the claims for each moment.

## 17. Validator rules

Each claim has to:

- cite a moment ID from the packet, with exactly one claim per moment
- only mention the played move and the moves in that moment's engine line
- only use that moment's numbers: move number, win% before and after, the change, and the clock
- only use a label word if it's that moment's label
- avoid other sites' move-classification names and other words that grade a move

The prompt also tells the model to talk to the player as "you" and not to mention the packet. On the 10 newest games with that prompt, all 10 responses passed the validator. All 10 stopped with end_turn on claude-sonnet-5-5, with 938 to 1286 input and 118 to 607 output tokens.

## Follow-ups from the first prototype

- M1's one-move line is now 6 plies (#14): "d5 a3 Bxc3+ Nxc3 cxd4 Qxd4".
- I measured the 10/90 thresholds and kept them (#15).
- The headline no longer comes from the LLM (#16).

## 18. Server-rendered Flask, with boards drawn by python-chess

I looked at Flask with server-rendered pages, FastAPI with a JavaScript front end, and Streamlit. Flask keeps the app to one Python file and three templates. python-chess draws each board as an SVG with two arrows, red for my move and green for the engine's first move, so the page needs no JavaScript. The dev server runs single-threaded because live mode shares one Stockfish process between requests.

## 19. Replay reads a committed snapshot of the games

`data/games.json` holds the 685 blitz games from the 12-month window (2.3 MB), and the loader keeps 674 of them. Together with the engine evals, the cached engine lines and the stored explanations, that means `make demo` needs no network, key, Stockfish or `.env`. Replay always reads the snapshot as popularvines, whatever CHESSCOM_USER is set to.

## 20. Explanations are stored under a hash of the model, the prompt and the packet

Changing any of the three gives a new key, so replay never shows text written for other facts or another prompt. A stored explanation keeps the validator's errors, and the app only shows the claims when that list is empty. Otherwise it shows the computed facts and the errors.

## 21. The prompt bans grading words other than the three labels

The first live call outside the eval set followed "game-changing" with another site's grading word. The validator rejected it, and the page fell back to showing only the facts. The prompt now says not to use any grading word other than the label. It doesn't list the banned words, so the prompt itself never names another site's classification. I regenerated all stored explanations with the new prompt, and on the newest 60 games, 60 of 60 passed.

## 22. Fixes from an outside code review

Greptile reviewed the whole project and raised five findings. I checked each one against the code before changing anything.

- The validator accepted a claim with the facts reversed: "You played d5. The engine preferred Nh5, and your win% rose from 31.8 to 53.9." It now rejects a claim that names an engine-line move before the played move, or names one without the played move at all. It also rejects "to" in front of the before-move win%, "from" in front of the after-move win%, the two numbers in the wrong order, and a list of words that say win% went up. A number shared with another field of the moment, like move 24 and 24.0%, is left out of these checks. Greptile showed that my first version could be dodged with different wording, and since these are pattern checks on free text, unusual wording can still get through. Code-written fact sentences would close the gap completely, but I went with the pattern checks plus a README that's clear about what they cover. All 60 stored explanations pass.
- In live mode, opening a game page called the LLM, so any website open in the browser could request those pages from localhost and spend the API key. Game pages never call the LLM now. There's an "Explain this game" button that sends a POST, and the app refuses a POST whose Origin or Sec-Fetch-Site header shows another site. It also refuses a POST whose Host isn't localhost, 127.0.0.1 or ::1, which stops a DNS rebinding page. I picked this over only allowing LLM calls from the command line.
- A failed LLM request showed an error page instead of the game's facts. The page now shows the facts and a message, and nothing is stored, so the next try calls the model again.
- The overview crashed for an account with fewer than 10 usable games. It now shows a message where the model would be.
- The Chess.com link on a game page only shows up when the URL starts with `https://www.chess.com/`.
