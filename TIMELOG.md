# Time log

Times are UTC, taken from commit times.

## Main build

| Date | Time | Phase | Work |
| --- | --- | --- | --- |
| 2026-12-02 | 12:30 to 12:47 | 0 | Set up the repo and Stockfish |
| 2026-12-02 | 12:47 to 12:51 | 0 | Chess.com client with ETag cache, probe of real API fields |
| 2026-12-02 | 12:51 to 12:52 | 0 | Sign test showing ratings are post-game |
| 2026-12-02 | 12:52 | 0 | Clock and accuracies check |
| 2026-12-02 | 12:52 to 12:55 | 0 | Stockfish timing and repeatability |
| 2026-12-02 | 12:55 to 13:00 | 0 | DECISIONS.md and TIMELOG.md |
| 2026-12-02 | 13:00 to 13:11 | 0 | One game through engine, packet and validator, LLM call skipped |
| 2026-12-02 | 13:11 to 13:16 | 0 | LLM call run with a real key, validator passed the response |
| 2026-12-02 | 13:16 to 13:24 | 1 | Games loader with my pre-game rating, tests |
| 2026-12-02 | 19:10 | 1 | Opponent pre-game estimate check, 12-archive window |
| 2026-12-02 | 19:10 | 1 | Elo expected score, calibration, residual groups, tests |
| 2026-12-02 | 19:10 to 19:56 | 2 | Engine fixtures per game, moments, facts packet, LLM call, validator |
| 2026-12-02 | 19:56 to 21:22 | 2 | Stockfish run over 674 games, decided-position rule, coaching run on 10 games |
| 2026-12-02 | 21:22 to 23:38 | 3 | Games snapshot, explanation store, Flask app, eval over 60 games, README |
| 2026-12-02 | 23:38 to 23:55 | 3 | Wording pass over the docs, no-mistakes gate |

## After the main build

| Date | Time | Phase | Work |
| --- | --- | --- | --- |
| 2026-12-03 | 22:18 to 22:55 | review | Greptile review of the whole project, fixes and two re-reviews |
| 2026-12-03 | 22:55 to 23:12 | submission | Design note, single-command README |
