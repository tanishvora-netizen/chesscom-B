# Design notes

Option B: an AI chess coach for one Chess.com account. DECISIONS.md has the full log with the measurement behind each choice. This note is the short version.

## System design

The rule that shapes everything: code and Stockfish compute every chess fact, and the LLM only puts facts it is given into sentences.

1. Games come from the Chess.com public API, 674 rated blitz games over 12 months.
2. A rating model gives each game an expected score from the Elo formula, using only numbers known before the game. Chess.com stores ratings after each game, so my rating before a game is my rating after the previous one. The opponent's is their rating after the game plus my rating change, which matched their real pre-game rating in 29 of 30 games checked.
3. Residuals, my score minus expected score, are grouped by color, rating gap, clock, previous result and opening. Each group with 15 games or more gets a bootstrap 95% interval.
4. Stockfish 16 evaluates every position at 200,000 nodes with a cleared hash, so a position gets the same result on every run. A Lichess curve turns each evaluation into a win%.
5. Per game, code picks the three moves of mine that lost the most win%. It labels each as game-changing, costly or slip by size, and builds a facts packet.
6. The LLM writes one short claim per move. A validator checks every claim, and the app shows only claims that pass.
7. Engine results, games and LLM explanations are committed, so `make demo` replays everything with no network, key or engine.

## Context and prompting

- The LLM sees only the facts packet. For each move, the packet holds the position, the move played, a 6-move engine line, win% before and after, the change, the label and my clock. It gets no PGN, no opponent names and no ratings.
- The prompt limits the model to moves and numbers in that move's facts. It has to use the label word exactly and invent no reasons.
- The call uses structured output, so the response always parses into claims with a fact ID and a list of the moves mentioned.
- The model's default sampling is used, because claude-sonnet-5-5 rejects other temperatures. The structured output and the validator do the job that a low temperature would.
- The headline, such as "This game had 2 costly moves and 1 slip", is written by code. An early LLM version miscounted.
- The validator rejects a claim that cites a move, number or label not in its facts, uses another site's grading words, or reverses the facts in common ways. On the newest 60 games, 60 of 60 explanations passed.
- Explanations are stored under a hash of the model, prompt and packet, so replay never shows text written for different facts.

## Limitations

- The validator checks claims by pattern, not meaning. Reversed facts in unusual wording can still pass. "The engine preferred Nh5, but you played d5" passes, while the true version with the moves the other way round is rejected.
- The LLM explains a move only through the engine line and the win% change. It cannot say why a move was bad in chess terms, such as a fork or a weak square, because the packet has no such facts.
- The residual groups show associations, not causes. One clock group and one opening exclude 0, and with this many groups one result may be chance.
- The app covers one account and one time class, and the stats use 12 months of games.
- Live mode depends on the local Stockfish version. Another version gives different numbers for new games.

## With more time

- Have code write the factual sentence for each move, and let the LLM add only reasons backed by computed facts. That closes the validator's gap.
- Compute tactical facts in code, such as hanging pieces, forks and checks missed in the engine line, so the coach can say why a move lost and not just how much.
- Aggregate the costly moves across games by phase, piece and clock time to find repeated patterns, not just single games.
- Fit the rating model out of sample and report its calibration on later games.
- Measure the validator with hand-written false claims, to report how often it catches them.
