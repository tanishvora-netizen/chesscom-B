# leakfinder

A chess coach for one Chess.com account. It goes through a year of rated blitz games and tries to answer two questions:

1. Where do my results differ from what my rating predicts?
2. In a given game, which of my moves cost me the most, and what did the engine want instead?

The main design rule is that every chess fact comes from code or Stockfish. The LLM only turns those facts into sentences, and a validator checks each sentence against the facts before the app shows it. If a sentence fails, you just get the numbers.

## Running it

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/). After that, this one command installs the dependencies and starts the app:

```
make demo
```

Then open http://localhost:8000. The demo runs entirely off committed data, so it doesn't need a network connection, an API key, Stockfish or a `.env`.

| Command | What it does | Needs |
| --- | --- | --- |
| `make demo` | Serves the app from the committed games, engine evals and explanations | nothing |
| `make test` | Runs the tests | nothing |
| `make eval` | Explains the newest games and reports how many pass the validator. `make eval N=60` sets the count. | Stockfish, an Anthropic key |
| `make live` | Pulls your games from Chess.com and runs Stockfish on new ones. Games without a saved explanation get an "Explain this game" button that calls the LLM. | `.env`, Stockfish, an Anthropic key |

For `make live` and `make eval`, copy `.env.example` to `.env` and fill it in. The key can go in either `ANTHROPIC_API_KEY` or `LEAKFINDER_ANTHROPIC_KEY`.

## How it works

1. `chesscom.py` downloads the last 12 monthly archives, one request at a time, with an ETag cache.
2. `games.py` keeps the rated blitz games and works out my rating before each one. Chess.com only stores the rating after a game, so my pre-game rating is my rating after the previous game.
3. `stats.py` gives each game an Elo expected score from my rating and the opponent's rating before the game. Then it groups the residuals (actual score minus expected) by color, rating gap, clock, previous result and opening. Groups with at least 15 games get a bootstrap 95% interval.
4. `engine.py` runs Stockfish 16 on every position at 200k nodes, clearing the hash first so a position always gets the same result. Evals are saved in `data/engine/`, one file per game.
5. `moments.py` converts evals to win% and picks the three moves of mine that lost the most. A drop of 30+ points is "game-changing", 15+ is "costly" and 7+ is a "slip". For those moves it builds a facts packet with the position, the move, the engine's line, win% before and after, and my clock.
6. `coach.py` sends the packet to claude-sonnet-5-5 and gets back one short claim per move as structured output. The validator rejects a claim if it mentions a move, number or label that isn't in that move's facts, or if it uses any grading word besides the three labels. It also looks for the usual ways of getting the facts backwards, like mentioning the engine's move before the one I played, swapping the two win% numbers, or saying win% went up. These are pattern checks on free text, so a reversal worded in an unusual way can still get through.
7. `report.py` saves each explanation under a hash of the model, the prompt and the packet. Replay only shows saved explanations that passed.

## Results on my account

From 674 games between 2025-12-22 and 2026-11-29:

- The Elo model expects 0.512 and I scored 0.521. Every decile of expected score is within 0.12 of the actual score.
- In 3+0, games where I still had 120+ seconds after move 20 have a residual of +0.117 (interval +0.053 to +0.179). That's an association. It doesn't show that saving time is what makes me score better.
- The only other group whose interval excludes 0 is one opening code with 16 games, which DECISIONS.md #12 treats as likely chance.
- On the newest 60 games, all 60 explanations passed the validator and the model didn't refuse any. Those 60 calls used 74,386 input and 26,294 output tokens.

## Limitations

- It only reads one account and one time class.
- It can only explain a move through the engine's line and the win% change. It doesn't name tactics or plans, because nothing in the facts packet backs them up.

NOTES.md is a short write-up of the design, the prompting, the limits and what I'd do next. DECISIONS.md has every choice and the measurement behind it, and TIMELOG.md has the time spent.
