"""Four Species: run a practice battle and watch it in 3D.

At the end of your warrior file:

    if __name__ == "__main__":
        import arena
        arena.practice(Coralis)

Then press Run. Or from a terminal:  python arena.py my_warrior.py
"""
import http.server
import json
import os
import random
import socketserver
import sys
import threading
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from bots import BOTS                         # noqa: E402
from engine import Game, load_warrior         # noqa: E402
from warriors import SPECIES, SetupError        # noqa: E402

TEAM = [12, 11, 11, 11]
VIEWER = os.path.join(HERE, "viewer")


def practice(warrior, team="copies", seed=None, watch=True, ticks=400):
    """A practice battle: your species against three species of practice bots.

    team="copies": your whole team is copies of your warrior (see how your idea works as a team).
    team="alone":  only you, plus practice bots of your species.
    """
    if isinstance(warrior, str):
        warrior = load_warrior(warrior)
    species = next(i for i, r in enumerate(SPECIES) if issubclass(warrior, r))
    if seed is None:
        seed = random.randint(1, 9999)
    fighters = []
    for r in range(len(SPECIES)):
        if r == species:
            mates = [warrior] * TEAM[r] if team == "copies" else [warrior] + [BOTS[r]] * (TEAM[r] - 1)
            fighters += [(c, "you" if c is warrior else "bot") for c in mates]
        else:
            fighters += [(BOTS[r], "bot")] * TEAM[r]
    print("Practice battle on map", seed, "-", warrior.__name__, "(" + SPECIES[species].species + ") against practice bots ...")
    game = Game(fighters, seed=seed, max_ticks=ticks)
    game.run()
    names = ["Human", "Tidekin", "Synth", "Xeno"]
    print()
    print("Winner:", "nobody (draw)" if game.winner < 0 else names[game.winner], "after", game.tick, "ticks")
    print()
    mine = [u for u in game.units if u.cls is warrior]
    print(game.report(mine[0]))
    if len(mine) > 1:
        alive = sum(1 for u in mine if u.alive)
        kills = sum(u.kills for u in mine)
        print("  your whole team:", alive, "of", len(mine), "standing,", kills, "defeats")
    print()
    path = os.path.join(VIEWER, "replay.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(game.replay, f, separators=(",", ":"))
    if watch:
        serve()
    return game


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=VIEWER, **kwargs)

    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve():
    """Show viewer/ (with replay.json) in the browser. Works without internet."""
    socketserver.TCPServer.allow_reuse_address = True
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Quiet)
    url = "http://127.0.0.1:" + str(server.server_address[1]) + "/"
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    print("The battle is open in your browser:", url)
    print("Press Stop (or Ctrl+C) when you are done watching.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python arena.py my_warrior.py")
        sys.exit(1)
    try:
        practice(sys.argv[1], team=sys.argv[2] if len(sys.argv) > 2 else "copies")
    except SetupError as e:
        print("Problem:", e)
