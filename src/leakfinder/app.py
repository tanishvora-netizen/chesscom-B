"""Flask app.

replay (the default) serves everything from data/ and never touches the network.
live pulls new games, runs Stockfish on anything that hasn't been analysed yet,
and adds a button on game pages that asks the LLM for an explanation.

    python -m leakfinder.app [replay|live]
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urlsplit

from flask import Flask, abort, redirect, render_template, request, url_for

from leakfinder.chesscom import ChessComClient, SnapshotClient
from leakfinder.config import load_settings
from leakfinder.engine import EVALS_DIR, analyse_game, evals_path, open_engine
from leakfinder.games import MONTHS, load_games
from leakfinder.moments import load_lines_cache, save_lines_cache
from leakfinder.report import coach_game, game_id, game_rows, model_summary
from leakfinder.snapshot import SNAPSHOT, SNAPSHOT_TIME_CLASS, SNAPSHOT_USER

WORKERS = 4


def analyse_missing(stockfish_path: str, games) -> None:
    missing = [g for g in games if not evals_path(g.url).exists()]
    if not missing:
        return
    print(f"analysing {len(missing)} new games with Stockfish")
    EVALS_DIR.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        for result in pool.map(analyse_game, [stockfish_path] * len(missing),
                               [g.url for g in missing], [g.pgn for g in missing]):
            print(result)


def create_app(mode: str) -> Flask:
    live = mode == "live"
    settings = load_settings(need_chesscom=live)
    if live:
        client = ChessComClient(settings.contact_email, settings.cache_dir)
        games = load_games(client, settings.username, settings.time_class, MONTHS)
        analyse_missing(settings.stockfish_path, games)
    else:
        games = load_games(SnapshotClient(SNAPSHOT), SNAPSHOT_USER, SNAPSHOT_TIME_CLASS, MONTHS)
    engine = open_engine(settings.stockfish_path) if live else None
    lines_cache = load_lines_cache()

    summary = model_summary(games)
    rows = game_rows(games)
    by_id = {game_id(g): g for g in games}

    app = Flask(__name__)

    @app.get("/")
    def overview():
        return render_template("overview.html", s=summary, rows=rows, mode=mode)

    def show_game(gid, call_llm):
        game = by_id.get(gid)
        if game is None:
            abort(404)
        coaching = coach_game(game, engine, lines_cache, call_llm=call_llm)
        if coaching is None:
            abort(404)
        if live:
            save_lines_cache(lines_cache)
        row = next(r for r in rows if r["id"] == gid)
        return coaching, render_template("game.html", g=game, row=row, c=coaching, mode=mode)

    @app.get("/game/<gid>")
    def game_page(gid):
        return show_game(gid, call_llm=False)[1]

    # This route spends API credits, so only accept POSTs from our own pages.
    # Browsers send Origin with a POST, which keeps other sites out, and the
    # loopback Host check stops DNS rebinding (where Origin would match).
    @app.post("/game/<gid>/explain")
    def explain_game(gid):
        if not live:
            abort(404)
        if urlsplit("//" + request.host).hostname not in ("localhost", "127.0.0.1", "::1"):
            abort(403)
        origin = request.headers.get("Origin")
        if origin is not None and origin != request.host_url.rstrip("/"):
            abort(403)
        if request.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            abort(403)
        coaching, page = show_game(gid, call_llm=True)
        if coaching["llm_error"]:
            return page
        return redirect(url_for("game_page", gid=gid), code=303)

    return app


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "replay"
    if mode not in ("replay", "live"):
        raise SystemExit("usage: python -m leakfinder.app [replay|live]")
    # single-threaded on purpose: live mode shares one Stockfish process across requests
    create_app(mode).run(port=8000, threaded=False)
