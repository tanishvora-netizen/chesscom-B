# Design notes

This is option B, the AI chess coach for a single Chess.com account. DECISIONS.md is the long version with the measurement behind each choice. This is the short one.

## Design

Everything is built around one rule: code and Stockfish compute every chess fact, and the LLM only puts facts it's handed into sentences.

The pipeline:

1. Pull 12 months of games from the Chess.com public API, which comes to 674 rated blitz games.
2. Give each game an Elo expected score using only numbers known before the game. This took more care than I expected, because Chess.com stores ratings after each game. My pre-game rating is my rating after the previous game. For the opponent I use their post-game rating plus my rating change, which matched their real pre-game rating in 29 of the 30 games I checked.
3. Group the residuals (my score minus expected) by color, rating gap, clock, previous result and opening. Any group with 15+ games gets a bootstrap 95% interval.
4. Run Stockfish 16 on every position at 200k nodes, clearing the hash before each search so a position gets the same result on every run. A Lichess curve turns each eval into a win%.
5. For each game, pick the three moves of mine that lost the most win%, label each one game-changing, costly or slip by size, and build a facts packet.
6. Have the LLM write one short claim per move. A validator checks every claim, and the app only shows the ones that pass.
7. Commit the engine evals, games and LLM explanations, so `make demo` replays everything without a network, key or engine.

## What the LLM sees and how it's prompted

The model only gets the facts packet. For each move that's the position, the move played, a 6-move engine line, win% before and after, the change, the label and my clock. It doesn't get the PGN, opponent names or ratings.

The prompt limits it to moves and numbers from that move's facts, makes it use the label word exactly, and tells it not to invent reasons. The call uses structured output, so the response always parses into claims with a fact ID and the list of moves mentioned.

I left sampling at the default because claude-sonnet-5-5 rejects any other temperature. The structured output and the validator do the job a low temperature would have done.

Code writes the headline, e.g. "This game had 2 costly moves and 1 slip". An early version had the LLM write it, and it miscounted.

The validator rejects a claim that cites a move, number or label that isn't in its facts, uses another site's grading words, or gets the facts backwards in the common ways. On the newest 60 games, 60 of 60 explanations passed.

Explanations are stored under a hash of the model, prompt and packet, so replay never shows text that was written for different facts.

## Limitations

- The validator matches patterns, it doesn't understand meaning, so a reversal in unusual wording can still pass. "The engine preferred Nh5, but you played d5" passes, while the true version, with the moves the other way round, gets rejected.
- The LLM can only explain a move through the engine line and the win% change. It can't say why a move was bad in chess terms, like a fork or a weak square, because the packet has no facts like that.
- The residual groups show associations, not causes. One clock group and one opening exclude 0, and with this many groups one of those may well be chance.
- It covers one account and one time class, and the stats only use 12 months of games.
- Live mode uses whatever Stockfish is installed locally, and a different version gives different numbers for new games.

## What I'd do next

- Have code write the factual sentence for each move, and only let the LLM add reasons that are backed by computed facts. That would close the gap in the validator.
- Compute tactical facts in code, like hanging pieces, forks and checks missed in the engine line, so the coach can say why a move lost and not just how much.
- Aggregate costly moves across games by phase, piece and clock time to look for patterns that repeat, instead of looking at one game at a time.
- Fit the rating model out of sample and report how well it's calibrated on later games.
- Test the validator against a set of hand-written false claims to measure how often it actually catches them.
