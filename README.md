# leakfinder

An AI chess coach for one Chess.com account. It looks at a year of rated blitz games and answers two questions.

1. Where do my results differ from what my rating predicts?
2. In a given game, which of my moves cost me the most, and what did the engine want instead?

Code and Stockfish compute every chess fact. An LLM only puts those facts into sentences. A validator checks each sentence against the facts, and the app shows no sentence that fails.

## Run it

You need Python 3.11 or later and [uv](https://docs.astral.sh/uv/). Then one command installs the dependencies and starts the app:

```
make demo
```

Open http://localhost:8000. `make demo` reads only committed files. It needs no network, no API key, no Stockfish and no `.env`.

| Command | What it does | Needs |
| --- | --- | --- |
| `make demo` | Serves the app from the committed games, engine results and explanations | nothing |
| `make test` | Runs the tests | nothing |
| `make eval` | Explains the newest games and reports how many explanations pass the validator. `make eval N=60` sets the count. | Stockfish, an Anthropic key |
| `make live` | Fetches your games from Chess.com and runs Stockfish on new ones. A game with no stored explanation gets an "Explain this game" button that calls the LLM. | `.env`, Stockfish, an Anthropic key |

For `make live` and `make eval`, copy `.env.example` to `.env` and fill it in. The key can be in `ANTHROPIC_API_KEY` or `LEAKFINDER_ANTHROPIC_KEY`.

## How it works

1. `chesscom.py` downloads the last 12 monthly archives, one request at a time, with an ETag cache.
2. `games.py` keeps rated blitz games and works out my rating before each game. Chess.com stores ratings after the game, so my rating before a game is my rating after the previous one.
3. `stats.py` gives each game an expected score from the Elo formula. Its inputs are my rating before the game and the opponent's rating before the game. It then groups the residuals, which are score minus expected score, by color, rating gap, clock, previous result and opening. Each group with 15 games or more gets a bootstrap 95% interval.
4. `engine.py` runs Stockfish 16 on every position at 200,000 nodes with a cleared hash. The result for a position is the same on every run. Results are stored in `fixtures/engine/`, one file per game.
5. `moments.py` turns each evaluation into a win% and finds the three moves of mine that lost the most. A move that lost 30 points or more is "game-changing", 15 or more is "costly" and 7 or more is a "slip". It builds a facts packet for those moves: the position, the move, the engine's line, win% before and after, and my clock.
6. `coach.py` sends the packet to claude-sonnet-5-5 and asks for one short claim per move as structured output. The validator rejects a claim that cites a move, a number or a label not in that move's facts. It also rejects any word that grades a move, except the three labels. It also checks for common ways of reversing the facts, such as naming an engine move before the played move, swapping the two win% numbers or saying the win% rose. These are pattern checks on free text, so a reversal worded in an unusual way can still pass.
7. `report.py` stores each explanation under a hash of the model, the prompt and the packet. Replay shows only stored explanations that passed.

## Results on my account

These numbers come from 674 games between 2025-12-22 and 2026-11-29.

- The Elo model expects 0.512 and I scored 0.521. Every decile of expected score is within 0.12 of the actual score.
- Games where I still had 120 seconds or more after move 20 in 3+0 have a residual of +0.117, with an interval of +0.053 to +0.179. This is an association. It does not show that saving time causes better results.
- The only other group with an interval that excludes 0 is one opening code with 16 games. DECISIONS.md 12 treats it as likely chance.
- On the newest 60 games, all 60 explanations passed the validator. The model refused none. The 60 calls used 74,386 input and 26,294 output tokens.

## What it does not do

- It reads one account and one time class.
- It explains a move only through the engine's line and the win% change. It does not name tactics or plans, because nothing in the facts packet backs them.

NOTES.md is a short note on the design, the prompting, the limits and what I would do next. DECISIONS.md lists each choice and the measurement behind it. TIMELOG.md lists the time spent.
