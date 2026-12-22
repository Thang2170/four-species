"""Four Species: the army lab.

Put this file in the four-species folder, next to engine.py. Open it in Thonny
and press Run (F5). It uses the REAL engine and does not change any kit file.

  1. Put your friends' warrior files in the folder  army/  (it is made for you).
  2. Choose how many of each warrior fight, then press Start battle.
  3. Step through the battle and read the radio, your print() lines and errors.

THE BORDER (a guess until the real rules come): from tick BORDER_START the safe
zone shrinks toward the middle. Outside it you lose BORDER_DAMAGE hp every tick.
Your code can read it (only in this lab!):
    view.border       (left, top, right, bottom): the safe cells this tick
    view.border_next  the zone after the next shrink
    view.shrink_in    ticks until the next shrink (0 = never again)

Keys:  Right = next tick   Left = back   Space = play / pause
"""
import glob
import json
import os
import random
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True          # always read the newest version of every file
try:
    import arena
    import engine
    import warriors
    from bots import BOTS
    from warriors import SPECIES, Attack, Move, Use, Wait
except ImportError as e:
    sys.exit("Put army_lab.py in the four-species folder, next to engine.py. (" + str(e) + ")")

# ================================================================ SETTINGS
CELL = 21                  # size of one map cell: smaller = smaller window
PLAY_MS = 350              # time for one tick when you press Play
TEST_BATTLES = 20          # for the Test button
MAX_PRINTS = 20            # print() lines kept for one warrior in one tick
TEAM_SIZE = [12, 11, 11, 11]                       # Human, Tidekin, Synth, Xeno
FIRST_TIME = {"my_warrior_Synth.py": 4}            # the army before you change it

# ---- the border (GUESS: change these when the real rules come) ----
BORDER_ON = True           # can also be switched on the first page
BORDER_START = 150         # tick of the first shrink
BORDER_EVERY = 10          # ticks between two shrinks
BORDER_STEP = 1            # cells it moves in on every side, each shrink
BORDER_MIN = (8, 6)        # the smallest safe zone: width, height
BORDER_DAMAGE = 5          # hp lost each tick outside (defense does not help)
# (all of these can also be changed on the first page; the page saves them)
SPEEDS = [1, 2, 4, 8, 16]  # Play speeds, in the 2D window and in 3D
# ================================================================

ARMY = os.path.join(HERE, "army")
SAVE = os.path.join(HERE, "army_setup.json")
KIT = {"arena.py", "bots.py", "engine.py", "warriors.py", "army_lab.py", "battle_viewer.py",
       "stat_simulator.py", "tempCodeRunnerFile.py", "test.py"}
NAMES = [s.species for s in SPECIES]
FILLS = ["kit bots", "smart bots", "nobody"]
W, H = engine.WIDTH, engine.HEIGHT
arena.practice = lambda *a, **k: None   # a friend's file must not start its own battle


# ================================================================ READING THE FILES
class Entry:
    """One warrior file."""

    def __init__(self, path):
        self.path = path
        self.key = os.path.relpath(path, HERE).replace("\\", "/")
        self.friend = self.key.startswith("army/")
        self.label = self.key.split("/")[-1][:-3]
        self.cls, self.error, self.species = None, None, None
        try:
            self.cls = engine.load_warrior(path)
            self.species = next(i for i, s in enumerate(SPECIES) if issubclass(self.cls, s))
        except SyntaxError as e:
            self.error = f"line {e.lineno}: {type(e).__name__}: {e.msg}"
        except BaseException as e:
            self.error = engine.explain(e, path)


def read_files():
    os.makedirs(ARMY, exist_ok=True)
    out = []
    for path in sorted(glob.glob(os.path.join(HERE, "*.py"))) + sorted(glob.glob(os.path.join(ARMY, "**", "*.py"), recursive=True)):
        if os.path.basename(path) in KIT:
            continue
        with open(path, encoding="utf-8", errors="replace") as f:
            if "warriors" in f.read():
                out.append(Entry(path))
    return out


BORDER_FIELDS = [            # (key, label on the page, smallest, largest)
    ("start", "first shrink at tick", 1, 400),
    ("every", "then every", 1, 100),
    ("step", "cells per side", 1, 5),
    ("min_w", "smallest width", 2, W),
    ("min_h", "smallest height", 2, H),
    ("damage", "damage per tick", 0, 100),
]


def default_border():
    return {"start": BORDER_START, "every": BORDER_EVERY, "step": BORDER_STEP,
            "min_w": BORDER_MIN[0], "min_h": BORDER_MIN[1], "damage": BORDER_DAMAGE}


def apply_border(setup):
    """Copy the saved border settings into the numbers the battle uses."""
    global BORDER_ON, BORDER_START, BORDER_EVERY, BORDER_STEP, BORDER_MIN, BORDER_DAMAGE
    c = setup["border_cfg"]
    BORDER_ON = setup["border"]
    BORDER_START, BORDER_EVERY, BORDER_STEP = c["start"], c["every"], c["step"]
    BORDER_MIN, BORDER_DAMAGE = (c["min_w"], c["min_h"]), c["damage"]


def border_at(tick):
    """The safe zone (left, top, right, bottom) that counts at the end of this tick."""
    if not BORDER_ON or tick < BORDER_START:
        return (0, 0, W - 1, H - 1)
    n = 1 + (tick - BORDER_START) // BORDER_EVERY
    dx = min(n * BORDER_STEP, (W - BORDER_MIN[0]) // 2)
    dy = min(n * BORDER_STEP, (H - BORDER_MIN[1]) // 2)
    return (dx, dy, W - 1 - dx, H - 1 - dy)


def border_info(tick):
    """(zone now, zone after the next shrink, ticks until it shrinks: 0 = never)."""
    now = border_at(tick)
    for later in range(tick + 1, tick + BORDER_EVERY + BORDER_START + 2):
        if border_at(later) != now:
            return now, border_at(later), later - tick
    return now, now, 0


def inside(zone, x, y):
    return zone[0] <= x <= zone[2] and zone[1] <= y <= zone[3]


class BorderView(engine.View):
    """The kit's View, plus the border (only in this lab)."""

    def __init__(self, g, u):
        super().__init__(g, u)
        self.border, self.border_next, self.shrink_in = border_info(g.tick)


engine.View = BorderView


def smart_class(s):
    """A bot that the lab itself controls (see Lab.smart)."""
    ability = ("shield", "whirlpool", "repair", "blast")[s]
    points = ({"hp": 4, "attack": 5, "defense": 1}, {"hp": 4, "attack": 6}, {"attack": 10}, {"hp": 5, "attack": 5})[s]

    def __init__(self):
        SPECIES[s].__init__(self)
        self.name = "Smart" + NAMES[s][:3]
        self.spend(**points)
        self.ability = ability
    return type("Smart" + NAMES[s], (SPECIES[s],), {"__init__": __init__, "smart": True})


SMART = [smart_class(s) for s in range(4)]


# ================================================================ THE BATTLE
class Tap:
    """Catches print() from a warrior."""

    def __init__(self):
        self.text = ""

    def write(self, s):
        if len(self.text) < 5000:
            self.text += str(s)
        return len(str(s))

    def flush(self):
        pass


def short(value, limit=90):
    try:
        if isinstance(value, (list, set, dict, tuple)) and len(value) > 12:
            return f"{type(value).__name__} with {len(value)} items"
        s = repr(value)
    except Exception:
        s = "(cannot show)"
    return s if len(s) <= limit else s[:limit] + "..."


class Lab(engine.Game):
    """The real game. This class only takes notes while it runs."""

    def __init__(self, army, seed, notes=True, time_limit=engine.TIME_LIMIT):
        self.notes_on, self.entries = notes, [e for _, e in army]
        self.frames, self.log, self.mail = [], [], []
        self.memory, self.cut, self.border_ev = {}, {}, []
        tap, old = Tap(), sys.stdout
        sys.stdout = tap
        try:
            super().__init__([(c, e.label if e else "bot") for c, e in army], seed=seed, time_limit=time_limit)
        finally:
            sys.stdout = old
        for u, e in zip(self.units, self.entries):
            u.entry = e
            if e:
                for n in u.notes:
                    self.log.append((0, u.id, "error", "SETUP: " + n))
                self.watch_say(u)
        if tap.text.strip():
            for line in tap.text.strip().splitlines()[:MAX_PRINTS]:
                self.log.append((0, None, "print", "(__init__) " + line))

    def watch_say(self, u):
        """Tell the student when a radio message is too long."""
        real = u.obj.say

        def say(text):
            real(text)
            if len(str(text)) > warriors.MAX_SAY:
                self.cut[u.id] = str(text)
        u.obj.say = say

    def ask(self, u):
        if getattr(u.cls, "smart", False):
            return self.smart(u)
        if u.entry is None or not self.notes_on:
            tap, old = Tap(), sys.stdout
            sys.stdout = tap
            try:
                return super().ask(u)
            finally:
                sys.stdout = old
        view_text = describe(engine.View(self, u))
        errors = len(u.errors)
        tap, old = Tap(), sys.stdout
        sys.stdout = tap
        try:
            action = super().ask(u)
        finally:
            sys.stdout = old
        T = self.tick
        lines = tap.text.rstrip("\n").split("\n") if tap.text.strip() else []
        for line in lines[:MAX_PRINTS]:
            self.log.append((T, u.id, "print", line))
        if len(lines) > MAX_PRINTS:
            self.log.append((T, u.id, "print", f"... and {len(lines) - MAX_PRINTS} more lines"))
        for _, e in u.errors[errors:]:
            self.log.append((T, u.id, "error", "ERROR " + e))
        if u.id in self.cut:
            full = self.cut.pop(u.id)
            self.log.append((T, u.id, "error", f"RADIO CUT at 30 letters: lost {full[30:]!r} from {full!r}"))
        hidden = ("name", "ability", "say")
        mem = {k: short(v) for k, v in vars(u.obj).items() if not k.startswith("_") and k not in hidden}
        self.info[u.id] = (view_text, repr(action), mem)
        return action

    def step(self):
        if self.winner is not None:
            return []
        self.info = {}
        state = {u.id: (u.x, u.y, u.hp, self.flags(u)) for u in self.units if u.alive}
        # the flags must be the ones that count in the coming tick
        frame = {"units": state, "power": [dict(p) for p in self.powerups], "tiles": list(self.tiles)}
        refused = {u.id: len(u.refused) for u in self.units if u.entry}
        ev = super().step()
        T = self.tick
        for u in self.units:
            if u.entry:
                for _, why in u.refused[refused[u.id]:]:
                    self.log.append((T, u.id, "refused", "REFUSED " + why))
        for u, msg in self.outbox:
            self.mail.append((T, u.id, msg))
        if self.notes_on:
            frame.update(tick=T, ev=ev, info=self.info, said={u.id: u.said for u in self.units}, border=border_info(T))
            self.frames.append(frame)
            if self.winner is not None:
                self.frames.append({"tick": T, "ev": [], "info": {}, "said": {}, "end": True, "border": border_info(T),
                                    "units": {u.id: (u.x, u.y, u.hp, self.flags(u)) for u in self.units if u.alive},
                                    "power": [dict(p) for p in self.powerups], "tiles": list(self.tiles)})
        return ev

    def update_vision(self):
        """The engine calls this near the end of every tick: the border hurts first."""
        if self.tick > 0:
            zone = border_at(self.tick)
            for u in self.units:
                if u.alive and not inside(zone, u.x, u.y):
                    self.hurt(u, BORDER_DAMAGE, None, self.border_ev, "border")
                    if u.entry and self.notes_on:
                        self.log.append((self.tick, u.id, "error", f"BORDER: outside the safe zone {zone}, lost {BORDER_DAMAGE} hp"))
        super().update_vision()

    def record(self, ev):
        end = len(ev) - (1 if ev and ev[-1].get("e") == "win" else 0)
        ev[end:end] = self.border_ev       # border damage happens in this tick too
        self.border_ev.clear()
        if self.notes_on:
            super().record(ev)
            now, nxt, left = border_info(self.tick)
            self.replay["ticks"][-1]["border"] = [list(now), list(nxt), left]

    # ------------------------------------------------ smart bots (practice opponents)
    def smart(self, u):
        """Focus fire, radio, ability, and no getting stuck."""
        u.said = ""
        if u.stun_from <= self.tick <= u.stun_until:
            return Wait()

        def far(o):
            return abs(o.x - u.x) + abs(o.y - u.y)

        def go(x, y):
            best = None
            for d, (dx, dy) in engine.STEP.items():
                c = (u.x + dx, u.y + dy)
                if self.at(*c) in engine.WALKABLE and not self.unit_at(*c):
                    score = abs(c[0] - x) + abs(c[1] - y) + random.random() * 0.4
                    score += 1.5 * (c == getattr(u, "before", None))
                    score += 0.8 * (u.species != 1 and self.at(*c) == "water")
                    if best is None or score < best[0]:
                        best = (score, d)
            u.before = (u.x, u.y)
            return Move(best[1]) if best else Wait()
        sees = sorted(u.sees, key=far)
        close = [e for e in sees if far(e) <= u.range]
        now, nxt, left = border_info(self.tick)
        mid = ((now[0] + now[2]) // 2, (now[1] + now[3]) // 2)
        if not inside(now, u.x, u.y) or (left and left <= 4 and not inside(nxt, u.x, u.y)):
            if close and inside(now, u.x, u.y):
                return Attack(engine.Seen(min(close, key=lambda e: e.hp)))
            return go(*mid)
        if sees:
            self.outbox.append((u, f"enemy {sees[0].x} {sees[0].y}"))
            if u.ready_at <= self.tick:
                if u.ability == "shield" and far(sees[0]) <= 1:
                    return Use("shield")
                if u.ability in ("whirlpool", "blast") and far(sees[0]) <= 3:
                    return Use(u.ability, engine.Seen(sees[0]))
        if u.ability == "repair" and not u.repaired and u.hp <= u.max_hp - 30:
            return Use("repair")
        if close:
            return Attack(engine.Seen(min(close, key=lambda e: e.hp)))
        if u.hp < 0.7 * u.max_hp:
            heals = [p for p in self.powerups if p["kind"] == "heal" and abs(p["x"] - u.x) + abs(p["y"] - u.y) <= 5]
            if heals:
                return go(heals[0]["x"], heals[0]["y"])
        if sees:
            return go(sees[0].x, sees[0].y)
        spots = []
        for _, m in self.radio[u.species]:
            w = m.split()
            if len(w) == 3 and w[0] == "enemy" and w[1].isdigit() and w[2].isdigit():
                spots.append((int(w[1]), int(w[2])))
        if spots:
            return go(*min(spots, key=lambda c: abs(c[0] - u.x) + abs(c[1] - u.y)))
        goal = getattr(u, "goal", (W // 2, H // 2))
        if abs(goal[0] - u.x) + abs(goal[1] - u.y) <= 2 or random.random() < 0.02 or not inside(nxt, *goal):
            goal = (random.randint(max(5, nxt[0]), min(W - 6, nxt[2])), random.randint(max(4, nxt[1]), min(H - 5, nxt[3])))
        u.goal = goal
        return go(*goal)


def describe(v):
    """The view as text: what decide(view) can read."""
    m = v.me
    out = [f"view.tick = {v.tick}",
           f"view.me  x={m.x} y={m.y}  hp={m.hp}/{m.max_hp}  attack={m.attack} defense={m.defense} range={m.range} vision={m.vision}",
           f"         ability={m.ability!r} ability_ready={m.ability_ready} cooldown={m.cooldown}"]
    for title, group in (("view.enemies", v.enemies), ("view.allies", v.allies)):
        out.append(f"{title}  ({len(group)})")
        for i, o in enumerate(group):
            mark = "  IN RANGE" if title == "view.enemies" and v.distance(o) <= m.range else ""
            out.append(f"  [{i}] {o.name} ({o.species}) x={o.x} y={o.y} hp={o.hp}/{o.max_hp} dist={v.distance(o)}{mark}")
    out.append(f"view.border = {v.border}  border_next = {v.border_next}  shrink_in = {v.shrink_in}"
               + ("" if inside(v.border, m.x, m.y) else "   YOU ARE OUTSIDE!"))
    out.append(f"view.powerups  ({len(v.powerups)})")
    for i, p in enumerate(v.powerups):
        out.append(f'  [{i}] "{p.kind}" x={p.x} y={p.y} dist={v.distance(p)}')
    out.append(f"view.messages  ({len(v.messages)})")
    for msg in v.messages:
        out.append(f"  {msg!r}")
    out.append("next to you (tile, can_walk)")
    for d, (dx, dy) in engine.STEP.items():
        x, y = m.x + dx, m.y + dy
        out.append(f"  {d} ({x}, {y}) {v.tile(x, y)} {v.can_walk(x, y)}")
    return "\n".join(out)


# ================================================================ COLORS
GROUND = {"grass": "#8fc46a", "sand": "#ecd9a3", "water": "#5cb7dc", "rock": "#8fc46a", "tree": "#8fc46a", "sea": "#17698f"}
COLOR = ["#ffc233", "#39d0ee", "#ff7043", "#c6f04a"]
DARK = ["#8a5a00", "#006b82", "#b23a12", "#4f6b00"]
RING = ["#e6007a", "#6a3df0", "#0057ff", "#ffffff", "#000000", "#b00020", "#00a37a", "#ff8a00"]
POWER_COLOR = {"heal": "#34c759", "attack": "#ff453a", "defense": "#3478f6"}
POWER_SIGN = {"heal": "+", "attack": "A", "defense": "D"}
FLAGS = [(1, "shield"), (2, "attack +3"), (4, "defense +3"), (8, "cloaked"), (16, "inked"),
         (32, "OVERCLOCK"), (64, "STUNNED"), (128, "drained")]
BG, INK = "#f4f5f7", "#1d2b33"


# ================================================================ THE WINDOW
class App:
    def __init__(self, root):
        self.root = root
        root.title("Four Species: army lab")
        root.configure(bg=BG)
        self.setup = self.load_setup()
        self.game, self.page, self.playing, self.web = None, None, False, False
        for key, f in (("<Right>", lambda: self.move(1)), ("<Left>", lambda: self.move(-1)), ("<space>", self.toggle_play)):
            root.bind(key, lambda e, f=f: self.key(e, f))
        self.setup_page()

    def key(self, event, f):
        if self.page_name == "battle" and not isinstance(event.widget, (tk.Entry, ttk.Entry)):
            f()

    def new_page(self, name):
        self.page_name, self.playing = name, False
        if self.page:
            self.page.destroy()
        self.page = tk.Frame(self.root, bg=BG)
        self.page.pack(fill="both", expand=True)
        return self.page

    def load_setup(self):
        try:
            with open(SAVE, encoding="utf-8") as f:
                data = json.load(f)
            out = {"count": dict(data["count"]), "fill": list(data["fill"]), "seed": int(data["seed"]),
                   "border": bool(data.get("border", BORDER_ON))}
        except Exception:
            out = {"count": dict(FIRST_TIME), "fill": ["kit bots"] * 4, "seed": 1, "border": BORDER_ON}
        cfg = default_border()
        try:
            cfg.update({k: int(v) for k, v in data["border_cfg"].items() if k in cfg})
        except Exception:
            pass
        out["border_cfg"] = cfg
        apply_border(out)
        return out

    # ============================================================ page 1: the armies
    def setup_page(self):
        self.game = None
        self.entries = read_files()
        page = self.new_page("setup")
        tk.Label(page, text="Build the armies", font=("Segoe UI", 18, "bold"), bg=BG, fg=INK).pack(anchor="w", padx=16, pady=(12, 0))
        tk.Label(page, text="Choose how many copies of each warrior fight. Friends' files go in the folder  army", font=("Segoe UI", 10),
                 bg=BG, fg="#5b6b75").pack(anchor="w", padx=16, pady=(0, 8))
        grid = tk.Frame(page, bg=BG)
        grid.pack(fill="x", padx=10)
        self.spins, self.fills, self.totals = {}, [], []
        for s in range(4):
            grid.columnconfigure(s, weight=1, uniform="a")
            box = tk.Frame(grid, bg="white", highlightbackground="#d5dbe0", highlightthickness=1)
            box.grid(row=0, column=s, sticky="nsew", padx=6, pady=4)
            tk.Label(box, text=NAMES[s], bg=COLOR[s], fg=INK, font=("Segoe UI", 13, "bold")).pack(fill="x")
            rows = [e for e in self.entries if e.species == s]
            if not rows:
                tk.Label(box, text="no files yet", bg="white", fg="#5b6b75", font=("Segoe UI", 9, "italic")).pack(anchor="w", padx=10, pady=6)
            for e in rows:
                line = tk.Frame(box, bg="white")
                line.pack(fill="x", padx=10, pady=3)
                var = tk.StringVar(value=str(self.setup["count"].get(e.key, 0)))
                self.spins[e.key] = var
                tk.Spinbox(line, from_=0, to=TEAM_SIZE[s], width=4, textvariable=var, font=("Segoe UI", 11)).pack(side="right")
                who = "friend" if e.friend else "this folder"
                tk.Label(line, text=e.label, bg="white", fg=INK, font=("Segoe UI", 10, "bold"), anchor="w").pack(anchor="w")
                tk.Label(line, text=who, bg="white", fg="#5b6b75", font=("Segoe UI", 8), anchor="w").pack(anchor="w")
                var.trace_add("write", lambda *a: self.count())
            foot = tk.Frame(box, bg="white")
            foot.pack(fill="x", side="bottom", padx=10, pady=8)
            tk.Label(foot, text="Fill the other places with:", bg="white", fg=INK, font=("Segoe UI", 9)).pack(anchor="w")
            var = tk.StringVar(value=self.setup["fill"][s])
            ttk.Combobox(foot, textvariable=var, values=FILLS, state="readonly", width=12).pack(anchor="w", pady=2)
            var.trace_add("write", lambda *a: self.count())
            self.fills.append(var)
            total = tk.Label(foot, text="", bg="white", font=("Segoe UI", 10, "bold"))
            total.pack(anchor="w")
            self.totals.append(total)
        row = tk.Frame(page, bg=BG)
        row.pack(fill="x", padx=16, pady=12)
        self.start_b = ttk.Button(row, text="Start battle ▶", command=self.start, width=18)
        self.start_b.pack(side="left")
        self.test_b = ttk.Button(row, text=f"Test {TEST_BATTLES} battles", command=self.test, width=18)
        self.test_b.pack(side="left", padx=8)
        ttk.Button(row, text="Reload files", command=self.reload).pack(side="left")
        ttk.Button(row, text="Open army folder", command=self.open_folder).pack(side="left", padx=8)
        tk.Label(row, text="Island number:", bg=BG, font=("Segoe UI", 10)).pack(side="left", padx=(16, 4))
        self.seed = tk.StringVar(value=str(self.setup["seed"]))
        tk.Entry(row, textvariable=self.seed, width=7, font=("Segoe UI", 11)).pack(side="left")
        ttk.Button(row, text="Random", command=lambda: self.seed.set(str(random.randint(1, 9999)))).pack(side="left", padx=4)
        brow = tk.Frame(page, bg=BG)
        brow.pack(fill="x", padx=16, pady=(0, 8))
        self.border_v = tk.BooleanVar(value=self.setup["border"])
        tk.Checkbutton(brow, text="Border", variable=self.border_v, bg=BG, font=("Segoe UI", 10, "bold"),
                       activebackground=BG, command=self.count).pack(side="left")
        self.border_spins = {}
        for key, label, low, high in BORDER_FIELDS:
            tk.Label(brow, text=label, bg=BG, font=("Segoe UI", 10)).pack(side="left", padx=(12, 3))
            var = tk.StringVar(value=str(self.setup["border_cfg"][key]))
            tk.Spinbox(brow, from_=low, to=high, width=4, textvariable=var, font=("Segoe UI", 10)).pack(side="left")
            var.trace_add("write", lambda *a: self.count())
            self.border_spins[key] = (var, low, high)
        ttk.Button(brow, text="Default", command=self.border_default).pack(side="left", padx=12)
        self.status = tk.Label(page, text="", bg=BG, fg="#b00020", font=("Segoe UI", 10), justify="left", anchor="w")
        self.status.pack(fill="x", padx=16)
        for e in self.entries:
            if e.error:
                tk.Label(page, text=f"Cannot use {e.key}:  {e.error}", bg=BG, fg="#b00020", font=("Consolas", 10),
                         anchor="w", justify="left", wraplength=1200).pack(fill="x", padx=16)
        self.count()

    def border_default(self):
        self.setup["border_cfg"] = {"start": 150, "every": 10, "step": 1, "min_w": 8, "min_h": 6, "damage": 5}
        for key, (var, _, _) in self.border_spins.items():
            var.set(str(self.setup["border_cfg"][key]))

    def open_folder(self):
        if hasattr(os, "startfile"):
            os.startfile(ARMY)
        else:
            messagebox.showinfo("Army folder", ARMY)

    def reload(self):
        self.read_setup()
        self.setup_page()

    def read_setup(self):
        """Read the numbers from the page and save them. Returns a list of problems."""
        problems = []
        for key, var in self.spins.items():
            text = var.get().strip() or "0"
            if text.isdigit():
                self.setup["count"][key] = int(text)
            else:
                problems.append(f"{key}: {text!r} is not a number.")
        self.setup["fill"] = [v.get() for v in self.fills]
        if hasattr(self, "border_v"):
            self.setup["border"] = bool(self.border_v.get())
            for key, (var, low, high) in self.border_spins.items():
                text = var.get().strip()
                if text.isdigit() and low <= int(text) <= high:
                    self.setup["border_cfg"][key] = int(text)
                else:
                    problems.append(f"Border {dict((k, l) for k, l, *_ in BORDER_FIELDS)[key]}: a whole number from {low} to {high}.")
            apply_border(self.setup)
        seed = self.seed.get().strip()
        if seed.isdigit():
            self.setup["seed"] = int(seed)
        else:
            problems.append("The island number must be a whole number.")
        return problems

    def save_setup(self):
        try:
            with open(SAVE, "w", encoding="utf-8") as f:
                json.dump(self.setup, f, indent=1)
        except OSError:
            pass

    def sizes(self):
        """For each species: (warriors from files, everybody)."""
        out = []
        for s in range(4):
            files = sum(self.setup["count"].get(e.key, 0) for e in self.entries if e.species == s)
            out.append((files, files if self.setup["fill"][s] == "nobody" else max(files, TEAM_SIZE[s])))
        return out

    def count(self):
        if len(self.totals) < 4 or not hasattr(self, "status") or not self.status.winfo_exists():
            return
        problems = self.read_setup()
        sizes = self.sizes()
        for s, (files, everybody) in enumerate(sizes):
            fill = everybody - files
            text = f"{everybody} fight: {files} from files" + (f" + {fill} {self.setup['fill'][s]}" if fill else "")
            self.totals[s].config(text=text if everybody else "does not play", fg=INK)
            if files > TEAM_SIZE[s]:
                problems.append(f"{NAMES[s]}: {files} warriors, but the limit is {TEAM_SIZE[s]}.")
                self.totals[s].config(fg="#b00020")
        if sum(1 for _, n in sizes if n) < 2:
            problems.append("At least two species must play.")
        self.status.config(text="\n".join(problems))
        for b in (self.start_b, self.test_b):
            b.state(["disabled" if problems else "!disabled"])

    def army(self):
        """The list of (class, file) for the engine."""
        out = []
        for s, (files, everybody) in enumerate(self.sizes()):
            team = []
            for e in self.entries:
                if e.species == s:
                    team += [(e.cls, e)] * self.setup["count"].get(e.key, 0)
            bot = SMART[s] if self.setup["fill"][s] == "smart bots" else BOTS[s]
            out += team + [(bot, None)] * (everybody - files)
        return out

    def test(self):
        """Many battles without pictures."""
        self.read_setup()
        self.save_setup()
        army = self.army()
        wins, total = [0] * 4, {}
        self.start_b.state(["disabled"])
        self.test_b.state(["disabled"])
        for k in range(1, TEST_BATTLES + 1):
            self.status.config(text=f"Battle {k} of {TEST_BATTLES}...", fg=INK)
            self.root.update()
            if self.page_name != "setup":
                return
            g = Lab(army, seed=1000 + k, notes=False)
            while g.winner is None:
                g.step()
            if g.winner >= 0:
                wins[g.winner] += 1
            add_results(total, g)
        self.start_b.state(["!disabled"])
        self.test_b.state(["!disabled"])
        self.status.config(text="", fg="#b00020")
        sizes = self.sizes()
        top = "Wins:   " + "   ".join(f"{NAMES[s]} {wins[s]}" for s in range(4) if sizes[s][1])
        self.results(f"{TEST_BATTLES} battles on {TEST_BATTLES} islands (always the same islands)", top, total, TEST_BATTLES)

    def results(self, title, top, total, n):
        win = tk.Toplevel(self.root, bg="white")
        win.title("Results")
        tk.Label(win, text=title, bg="white", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(win, text=top, bg="white", font=("Segoe UI", 11)).pack(anchor="w", padx=14)
        lines = [f"{'average for one warrior':34}{'damage':>8}{'defeats':>9}{'survived':>10}{'errors':>8}{'refused':>9}"]
        for (s, name), r in sorted(total.items(), key=lambda kv: (kv[0][0], -kv[1]["dealt"] / kv[1]["n"])):
            k = r["n"]
            lines.append(f"{NAMES[s] + '  ' + name[:24]:34}{r['dealt'] / k:8.0f}{r['kills'] / k:9.2f}{100 * r['alive'] / k:9.0f}%"
                         f"{r['errors'] / k:8.1f}{r['refused'] / k:9.1f}")
        tk.Label(win, text="\n".join(lines), bg="white", font=("Consolas", 10), justify="left").pack(anchor="w", padx=14, pady=10)
        ttk.Button(win, text="Close", command=win.destroy).pack(pady=(0, 12))

    # ============================================================ page 2: the battle
    def start(self):
        self.read_setup()
        self.save_setup()
        self.game = Lab(self.army(), seed=self.setup["seed"])
        self.at, self.shown_results = 0, False
        self.mark = {}                                   # file -> ring color
        for u in self.game.units:
            if u.entry and u.entry.key not in self.mark:
                self.mark[u.entry.key] = RING[len(self.mark) % len(RING)]
        mine = [u for u in self.game.units if u.entry]
        self.chosen = (mine or self.game.units)[0].id
        self.battle_page()
        self.compute()

    def restart(self):
        """Read every file again and fight the same battle."""
        self.entries = read_files()
        broken = [f"{e.key}: {e.error}" for e in self.entries if e.error and self.setup["count"].get(e.key, 0)]
        if broken:
            messagebox.showwarning("Fix this first", "\n".join(broken))
            return
        self.setup_page()
        if not self.start_b.instate(["disabled"]):
            self.start()

    def battle_page(self):
        page = self.new_page("battle")
        self.score = tk.Canvas(page, height=36, bg="#12303f", highlightthickness=0)
        self.score.pack(fill="x")
        bar = tk.Frame(page, bg=BG)
        bar.pack(fill="x", padx=8, pady=4)

        def button(text, command, width):
            b = ttk.Button(bar, text=text, command=command, width=width, takefocus=0)
            b.pack(side="left", padx=2)
            return b
        button("◀ Back", lambda: self.move(-1), 8)
        button("Next tick ▶", lambda: self.move(1), 12)
        self.play_b = button("Play", self.toggle_play, 7)
        self.speed = tk.StringVar(value=getattr(self, "speed_text", "1×"))
        box = ttk.Combobox(bar, textvariable=self.speed, values=[f"{s}×" for s in SPEEDS], width=4, state="readonly", takefocus=0)
        box.pack(side="left", padx=2)
        box.bind("<<ComboboxSelected>>", lambda e: (setattr(self, "speed_text", self.speed.get()), self.root.focus_set()))
        self.slider = tk.Scale(bar, from_=1, to=1, orient="horizontal", showvalue=False, length=210, bg=BG, highlightthickness=0,
                               takefocus=0, command=self.slide)
        self.slider.pack(side="left", padx=6)
        button("Restart (reload code)", self.restart, 21)
        button("Change armies", self.setup_page, 14)
        self.results_b = button("Results", self.show_results, 9)
        self.web_b = button("Watch in 3D", self.watch, 12)
        self.busy = tk.Label(bar, text="", bg=BG, fg="#5b6b75", font=("Segoe UI", 9))
        self.busy.pack(side="left", padx=6)

        body = tk.Frame(page, bg=BG)
        body.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", anchor="n")
        self.map = tk.Canvas(left, width=18 + W * CELL, height=16 + H * CELL, bg="#12303f", highlightthickness=0)
        self.map.pack()
        self.hover_l = tk.Label(left, text="Click a warrior to inspect it.", bg=BG, fg="#5b6b75", font=("Segoe UI", 9), anchor="w")
        self.hover_l.pack(fill="x")
        legend = tk.Frame(left, bg=BG)
        legend.pack(fill="x")
        for i, (key, color) in enumerate(self.mark.items()):
            c = tk.Canvas(legend, width=18, height=18, bg="#8fc46a", highlightthickness=0)
            c.grid(row=i // 4, column=2 * (i % 4), padx=(0, 3), pady=1)
            c.create_oval(3, 3, 15, 15, outline=color, width=3)
            tk.Label(legend, text=key.split("/")[-1][:-3][:20], bg=BG, fg=INK, font=("Segoe UI", 9)).grid(row=i // 4, column=2 * (i % 4) + 1, padx=(0, 10), sticky="w")

        panes = tk.PanedWindow(body, orient="vertical", bg=BG, sashwidth=6, bd=0)
        panes.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.info_t = self.panel(panes, "Warrior", 225)
        self.radio_t = self.panel(panes, "Radio", 130)
        self.log_t = self.panel(panes, "Log: print(), errors, refused actions", 150)
        self.only = tk.BooleanVar(value=False)
        tk.Checkbutton(self.log_t.head, text="only the chosen warrior", variable=self.only, bg="#e3e9ed", font=("Segoe UI", 9),
                       command=self.draw, takefocus=0, activebackground="#e3e9ed").pack(side="right")
        self.map.bind("<Button-1>", self.click)
        self.map.bind("<Motion>", self.hover)
        self.root.focus_set()

    def panel(self, panes, title, height):
        box = tk.Frame(panes, bg="white", highlightbackground="#d5dbe0", highlightthickness=1)
        head = tk.Frame(box, bg="#e3e9ed")
        head.pack(fill="x")
        label = tk.Label(head, text=title, bg="#e3e9ed", fg=INK, font=("Segoe UI", 10, "bold"))
        label.pack(side="left", padx=6)
        scroll = ttk.Scrollbar(box)
        scroll.pack(side="right", fill="y")
        t = tk.Text(box, font=("Consolas", 9), wrap="word", bd=0, padx=8, pady=4, width=40, height=3, bg="white", fg=INK,
                    yscrollcommand=scroll.set, takefocus=0)
        t.pack(side="left", fill="both", expand=True)
        scroll.config(command=t.yview)
        t.head, t.title = head, label
        t.tag_configure("head", font=("Segoe UI", 10, "bold"), foreground="#0b6b8f", spacing1=4)
        t.tag_configure("big", font=("Segoe UI", 12, "bold"))
        t.tag_configure("answer", font=("Consolas", 11, "bold"), background="#fff3c4")
        t.tag_configure("error", foreground="#c62828", font=("Consolas", 9, "bold"))
        t.tag_configure("refused", foreground="#b25a00")
        t.tag_configure("old", foreground="#84929b")
        t.tag_configure("now", background="#e2f4e5")
        t.tag_configure("link", underline=False)
        panes.add(box, height=height, minsize=60, stretch="always")
        return t

    def compute(self):
        """Run the engine little by little, so the window keeps working."""
        g = self.game
        if g is None or self.page_name != "battle":
            return
        clock = __import__("time").perf_counter
        end = clock() + 0.05
        first = not g.frames
        while g.winner is None and clock() < end:
            g.step()
        if g.winner is None:
            self.busy.config(text=f"computing tick {g.tick}...")
            self.root.after(5, self.compute)
        else:
            self.busy.config(text="")
        for b in (self.results_b, self.web_b):
            b.state(["disabled" if g.winner is None else "!disabled"])
        self.slider.config(to=len(g.frames))
        if first:
            self.draw()

    def slide(self, value):
        i = int(float(value)) - 1
        if i != self.at and self.game and i < len(self.game.frames):
            self.at = i
            self.draw()

    def move(self, step):
        if step < 0:
            self.playing = False
        i = self.at + step
        if self.game and 0 <= i < len(self.game.frames):
            self.at = i
            self.draw()
        elif self.game and self.game.winner is not None:
            self.playing = False
        self.play_b.config(text="Pause" if self.playing else "Play")

    def toggle_play(self):
        self.playing = not self.playing
        self.play_b.config(text="Pause" if self.playing else "Play")
        if self.playing and not getattr(self, "timer", False):
            self.timer = True
            self.run_play()

    def run_play(self):
        if self.playing and self.page_name == "battle":
            self.move(1)
            self.root.after(max(1, int(PLAY_MS / int(self.speed.get().rstrip("×")))), self.run_play)
        else:
            self.timer = False

    def show_results(self):
        g, total = self.game, {}
        add_results(total, g)
        win = "Nobody wins" if g.winner < 0 else NAMES[g.winner] + " wins"
        self.results(f"Battle on island {g.seed}", f"{win} after {g.tick} ticks", total, 1)

    def watch(self):
        """Show the battle in the kit's 3D viewer, with the border added (in a copy: viewer_lab)."""
        folder = make_3d_viewer()
        with open(os.path.join(folder, "replay.json"), "w", encoding="utf-8") as f:
            json.dump(self.game.replay, f, separators=(",", ":"))
        threading.Thread(target=serve, args=(folder,), daemon=True).start()

    # ------------------------------------------------------------ mouse
    def who_at(self, event):
        c = ((event.x - 18) // CELL, (event.y - 16) // CELL)
        if not self.game or not self.game.frames:
            return c, None
        for uid, s in self.game.frames[self.at]["units"].items():
            if (s[0], s[1]) == c:
                return c, self.game.units[uid]
        return c, None

    def click(self, event):
        _, u = self.who_at(event)
        if u:
            self.chosen = u.id
            self.draw()

    def hover(self, event):
        (x, y), u = self.who_at(event)
        if self.game and self.game.frames and 0 <= x < W and 0 <= y < H:
            text = f"({x}, {y}) {self.game.frames[self.at]['tiles'][y * W + x]}"
            if u:
                f = u.entry.label if u.entry else "bot"
                text += f"     {u.name} ({u.species_name}, {f})  hp {self.game.frames[self.at]['units'][u.id][2]}/{u.max_hp}"
            self.hover_l.config(text=text)

    # ------------------------------------------------------------ drawing
    def draw(self):
        g = self.game
        if not g or not g.frames or self.page_name != "battle":
            return
        f = g.frames[self.at]
        self.slider.set(self.at + 1)
        u = g.units[self.chosen]
        self.draw_score(f)
        self.draw_map(f, u)
        self.draw_info(f, u)
        self.draw_radio(f, u)
        self.draw_log(f, u)

    def draw_score(self, f):
        c = self.score
        c.delete("all")
        c.create_text(12, 18, text=f"TICK {f['tick']}", anchor="w", fill="white", font=("Segoe UI", 13, "bold"))
        x = 115
        for s in range(4):
            team = [u for u in self.game.units if u.species == s]
            if team:
                alive = sum(1 for u in team if u.id in f["units"])
                c.create_text(x, 12, text=f"{NAMES[s]}  {alive} of {len(team)}", anchor="w", fill=COLOR[s], font=("Segoe UI", 10, "bold"))
                c.create_rectangle(x, 24, x + 130, 29, fill="#2c4b5a", width=0)
                c.create_rectangle(x, 24, x + 130 * alive / len(team), 29, fill=COLOR[s], width=0)
                x += 155
        zone, nxt, left = f.get("border") or border_info(f["tick"])
        if BORDER_ON:
            text = (f"BORDER shrinks in {left}" if left else "BORDER: final size") if zone != (0, 0, W - 1, H - 1) or left else ""
            if zone == (0, 0, W - 1, H - 1) and left:
                text = f"border starts in {left}"
            c.create_text(x + 4, 18, text=text, anchor="w", fill="#ff8a80", font=("Segoe UI", 10, "bold"))
            x += 150
        if f.get("end"):
            w = self.game.winner
            c.create_text(x + 10, 18, text="Nobody wins" if w < 0 else NAMES[w] + " wins!", anchor="w", fill="white", font=("Segoe UI", 14, "bold"))

    def draw_map(self, f, who):
        c, g = self.map, self.game
        c.delete("all")
        zone, nxt, left = f.get("border") or border_info(f["tick"])

        def mid(x, y):
            return 18 + x * CELL + CELL / 2, 16 + y * CELL + CELL / 2
        h = CELL / 2
        for x in range(W):
            c.create_text(mid(x, 0)[0], 8, text=x, fill="#9fc3d1", font=("Segoe UI", 7))
        for y in range(H):
            c.create_text(9, mid(0, y)[1], text=y, fill="#9fc3d1", font=("Segoe UI", 7))
            for x in range(W):
                kind = f["tiles"][y * W + x]
                mx, my = mid(x, y)
                color = GROUND[kind]
                if (x + y) % 2 and kind != "sea":
                    color = "#" + "".join(f"{int(int(color[i:i + 2], 16) * 0.96):02x}" for i in (1, 3, 5))
                if kind != "sea" and not inside(zone, x, y):          # outside the border: red
                    color = "#%02x%02x%02x" % tuple(int(int(color[i:i + 2], 16) * 0.55 + k) for i, k in ((1, 110), (3, 10), (5, 20)))
                c.create_rectangle(mx - h, my - h, mx + h, my + h, fill=color, width=0)
                if kind == "rock":
                    c.create_polygon(mx - h + 2, my + h - 3, mx - h + 4, my - 3, mx, my - h + 2, mx + h - 4, my - 2, mx + h - 2, my + h - 3,
                                     fill="#8b939b", outline="#5a626a")
                elif kind == "tree":
                    c.create_oval(mx - h + 3, my - h + 2, mx + h - 3, my + h - 4, fill="#2f7d3b", outline="#1f5a29")
        if zone != (0, 0, W - 1, H - 1):
            c.create_rectangle(18 + zone[0] * CELL, 16 + zone[1] * CELL, 18 + (zone[2] + 1) * CELL, 16 + (zone[3] + 1) * CELL,
                               outline="#ff1744", width=3)
        if left and nxt != zone:
            c.create_rectangle(18 + nxt[0] * CELL, 16 + nxt[1] * CELL, 18 + (nxt[2] + 1) * CELL, 16 + (nxt[3] + 1) * CELL,
                               outline="#ff9100", width=2, dash=(6, 4))
        for p in f["power"]:
            mx, my = mid(p["x"], p["y"])
            c.create_polygon(mx, my - 9, mx + 9, my, mx, my + 9, mx - 9, my, fill=POWER_COLOR[p["kind"]], outline="white")
            c.create_text(mx, my, text=POWER_SIGN[p["kind"]], fill="white", font=("Segoe UI", 8, "bold"))
        units = f["units"]
        if who.id in units:                              # how far the chosen warrior sees
            x, y = mid(*units[who.id][:2])
            r = ((1 if units[who.id][3] & 16 else who.vision) + 0.5) * CELL
            c.create_oval(x - r, y - r, x + r, y + r, outline="white", dash=(4, 4))
        for uid, s in units.items():
            self.draw_unit(g.units[uid], s, *mid(s[0], s[1]), uid == who.id)
        # what happens in this tick
        damage = {}
        for e in f["ev"]:
            if e["e"] == "attack":
                a, b = units.get(e["u"]), units.get(e["t"])
                c.create_line(*mid(*a[:2]), *mid(*b[:2]), fill="#c62828" if e["u"] == who.id else COLOR[g.units[e["u"]].species],
                              width=3 if e["u"] == who.id else 1)
                damage[e["t"]] = damage.get(e["t"], 0) + e["dmg"]
            elif e["e"] == "hurt" and e["u"] in units:
                damage[e["u"]] = damage.get(e["u"], 0) + e["dmg"]
            elif e["e"] == "move" and (g.units[e["u"]].entry or e["u"] == who.id):
                c.create_line(*mid(*units[e["u"]][:2]), *mid(e["x"], e["y"]), arrow="last", fill="white" if e["u"] != who.id else INK,
                              width=3 if e["u"] == who.id else 2)
        fallen = {e["u"] for e in f["ev"] if e["e"] == "death"}
        for uid, d in damage.items():
            mx, my = mid(*units[uid][:2])
            text = f"-{d}" + ("✖" if uid in fallen else "")
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                c.create_text(mx + 8 + ox, my - 9 + oy, text=text, fill="white", font=("Segoe UI", 8, "bold"))
            c.create_text(mx + 8, my - 9, text=text, fill="#c62828", font=("Segoe UI", 8, "bold"))
        # radio: who talks now, and which cells they name
        for T, uid, msg in g.mail:
            if T == f["tick"] and g.units[uid].species == who.species and uid in units and not f.get("end"):
                mx, my = mid(*units[uid][:2])
                for r in (4, 7):
                    c.create_arc(mx + 1 - r, my - h - r + 2, mx + 1 + r, my - h + r + 2, start=45, extent=90, style="arc", outline="#6a1bff", width=2)
                cell = cell_in(msg)
                if cell:
                    cx, cy = mid(*cell)
                    c.create_rectangle(cx - h + 1, cy - h + 1, cx + h - 1, cy + h - 1, outline="#6a1bff", width=2, dash=(3, 2))

    def draw_unit(self, u, s, mx, my, chosen):
        c, col = self.map, COLOR[u.species]
        _, _, hp, flags = s
        if chosen:
            c.create_oval(mx - 13, my - 13, mx + 13, my + 13, outline="white", width=3)
        if u.entry:
            c.create_oval(mx - 10, my - 10, mx + 10, my + 10, outline=self.mark[u.entry.key], width=3)
        if u.species == 0:
            c.create_oval(mx - 6, my - 7, mx + 6, my + 6, fill=col, outline=INK)
            c.create_arc(mx - 6, my - 7, mx + 6, my + 6, start=0, extent=180, fill="#a87b12", outline=INK)
        elif u.species == 1:
            c.create_polygon(mx, my - 9, mx + 7, my + 2, mx + 4, my + 7, mx - 4, my + 7, mx - 7, my + 2, fill=col, outline=INK)
        elif u.species == 2:
            c.create_rectangle(mx - 6, my - 6, mx + 6, my + 7, fill=col, outline=INK)
            c.create_rectangle(mx - 4, my - 3, mx + 4, my + 1, fill=INK, width=0)
        else:
            c.create_oval(mx - 7, my - 8, mx + 7, my + 7, fill=col, outline=INK)
            c.create_oval(mx - 5, my - 4, mx - 1, my + 1, fill=INK)
            c.create_oval(mx + 1, my - 4, mx + 5, my + 1, fill=INK)
        if flags & 32:
            c.create_text(mx - 8, my - 8, text="⚡", fill="#c62828", font=("Segoe UI", 9, "bold"))
        if flags & 64:
            c.create_text(mx - 8, my - 8, text="zz", fill="#c62828", font=("Segoe UI", 8, "bold"))
        part = hp / u.max_hp
        c.create_rectangle(mx - 9, my + 8, mx + 9, my + 10, fill=INK, width=0)
        c.create_rectangle(mx - 9, my + 8, mx - 9 + 18 * part, my + 10, width=0,
                           fill="#34c759" if part > 0.6 else "#ffb300" if part > 0.3 else "#ff453a")

    def fill(self, t, lines, end=False):
        """Write (text, tag) lines in a panel."""
        t.config(state="normal")
        t.delete("1.0", "end")
        for text, *tags in lines:
            t.insert("end", text + "\n", tuple(tags))
        t.config(state="disabled")
        if end:
            t.see("end")

    def draw_info(self, f, u):
        g, s = self.game, f["units"].get(u.id)
        source = u.entry.key if u.entry else "bot"
        out = [(f"{u.name}   ({u.species_name}, {source})", "big"),
               *([("OUTSIDE THE BORDER: losing " + str(BORDER_DAMAGE) + " hp every tick", "error")]
                 if s and not inside((f.get("border") or border_info(f["tick"]))[0], s[0], s[1]) else []),
               (f"max hp {u.max_hp}  attack {u.attack}  defense {u.defense}  range {u.range}  vision {u.vision}  ability {u.ability}", "old")]
        if not s:
            out.append((f"Defeated in tick {u.died_at}." if u.died_at else "Defeated.", "error"))
        else:
            now = [name for bit, name in FLAGS if s[3] & bit]
            out.append((f"hp {s[2]}/{u.max_hp} at ({s[0]}, {s[1]})" + ("   NOW: " + ", ".join(now) if now else ""),))
            if f["info"].get(u.id):
                view, action, mem = f["info"][u.id]
                out += [("decide(view) returned", "head"), (action, "answer"), ("the game: " + f["said"].get(u.id, ""), "old")]
                out.append(("your memory in self (after decide)", "head"))
                out += [(f"self.{k} = {v}",) for k, v in mem.items()] or [("(nothing)", "old")]
                out.append(("the game sent: view", "head"))
                out.append((view,))
            elif not f.get("end"):
                out += [("This is a bot, so its view is not saved.", "old"), ("the game: " + f["said"].get(u.id, ""),)]
        self.fill(self.info_t, out)

    def draw_radio(self, f, u):
        g, T = self.game, f["tick"]
        mail = [m for m in g.mail if m[0] <= T and g.units[m[1]].species == u.species]
        self.radio_t.title.config(text=f"Radio: {u.species_name}   (green = said in this tick, teammates read it next tick)")
        out = []
        for t, uid, msg in mail[-150:]:
            v = g.units[uid]
            who = v.entry.label if v.entry else "bot"
            out.append((f"{t:>3}  {v.name[:12]:12} [{who[:16]}]  {msg}", "now" if t == T else "old" if t < T - 1 else ""))
        self.fill(self.radio_t, out or [("(no messages yet: use self.say(\"enemy 12 5\"))", "old")], end=True)

    def draw_log(self, f, u):
        g, T, out = self.game, f["tick"], []
        rows = [r for r in g.log if r[0] <= T and (not self.only.get() or r[1] == u.id)]
        for t, uid, kind, text in rows[-200:]:
            who = g.units[uid].name if uid is not None else ""
            tags = [kind if kind != "print" else ""] + (["now"] if t == T else [])
            out.append((f"{t:>3}  {who[:12]:12} {text}", *tags))
        self.fill(self.log_t, out or [("(nothing yet: print() inside decide() shows up here)", "old")], end=True)


# ================================================================ THE 3D VIEWER WITH A BORDER
BORDER_JS = r"""
/* ---------- the border (added by army_lab.py) */
const borderGroup = new THREE.Group(); scene.add(borderGroup);
const wallMat = new THREE.MeshBasicMaterial({ color: '#ff2a4a', transparent: true, opacity: 0.35, depthWrite: false, side: THREE.DoubleSide });
const nextMat = new THREE.MeshBasicMaterial({ color: '#ffa000', transparent: true, opacity: 0.9, depthWrite: false });
const redMat = new THREE.MeshBasicMaterial({ color: '#ff1030', transparent: true, opacity: 0.32, depthWrite: false });
const walls = [0, 1, 2, 3].map(() => new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), wallMat));
const lines = [0, 1, 2, 3].map(() => new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), nextMat));
const reds = [0, 1, 2, 3].map(() => new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), redMat));
borderGroup.add(...walls, ...lines, ...reds);
const borderNow = [0, 0, W - 1, H - 1];
const borderNote = document.createElement('div');
borderNote.style.cssText = 'position:fixed;top:74px;left:50%;transform:translateX(-50%);padding:5px 14px;border-radius:8px;' +
  'background:rgba(120,0,20,.78);color:#fff;font:600 14px system-ui,sans-serif;z-index:5;pointer-events:none;display:none';
document.body.appendChild(borderNote);
function box(m, x0, z0, x1, z1, y0, y1) {
  m.visible = x1 > x0 + 0.01 && z1 > z0 + 0.01;
  m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); m.scale.set(Math.max(x1 - x0, 0.01), y1 - y0, Math.max(z1 - z0, 0.01));
}
function updateBorder(now) {
  const b = sim && sim.borderInfo;
  if (!b) { borderGroup.visible = false; borderNote.style.display = 'none'; return; }
  const [zone, next, left] = b;
  for (let i = 0; i < 4; i++) borderNow[i] += (zone[i] - borderNow[i]) * 0.08;      // slide smoothly
  const full = zone[0] === 0 && zone[1] === 0 && zone[2] === W - 1 && zone[3] === H - 1;
  borderGroup.visible = !full || !!left;
  const L = wx(borderNow[0]) - 0.5, T = wz(borderNow[1]) - 0.5, Rr = wx(borderNow[2]) + 0.5, B = wz(borderNow[3]) + 0.5;
  const X0 = wx(0) - 0.5, Z0 = wz(0) - 0.5, X1 = wx(W - 1) + 0.5, Z1 = wz(H - 1) + 0.5, t = 0.06;
  wallMat.opacity = full ? 0 : 0.28 + 0.12 * Math.sin(now / 300);
  box(walls[0], L, T - t, Rr, T + t, -0.3, 2.6); box(walls[1], L, B - t, Rr, B + t, -0.3, 2.6);
  box(walls[2], L - t, T, L + t, B, -0.3, 2.6); box(walls[3], Rr - t, T, Rr + t, B, -0.3, 2.6);
  box(reds[0], X0, Z0, X1, T, 0.44, 0.47); box(reds[1], X0, B, X1, Z1, 0.44, 0.47);
  box(reds[2], X0, T, L, B, 0.44, 0.47); box(reds[3], Rr, T, X1, B, 0.44, 0.47);
  if (full) reds.forEach(m => { m.visible = false; });
  const show = left && (next[0] !== zone[0] || next[1] !== zone[1]);
  const nL = wx(next[0]) - 0.5, nT = wz(next[1]) - 0.5, nR = wx(next[2]) + 0.5, nB = wz(next[3]) + 0.5, s = 0.04;
  box(lines[0], nL, nT - s, nR, nT + s, 0.5, 0.56); box(lines[1], nL, nB - s, nR, nB + s, 0.5, 0.56);
  box(lines[2], nL - s, nT, nL + s, nB, 0.5, 0.56); box(lines[3], nR - s, nT, nR + s, nB, 0.5, 0.56);
  lines.forEach(m => { m.visible = m.visible && !!show; });
  borderNote.style.display = 'block';
  borderNote.textContent = full ? `Border starts in ${left} ticks` : left ? `Border shrinks in ${left} ticks` : 'Border: final size';
}
function drawBorderMini() {
  const b = sim && sim.borderInfo; if (!b) return;
  const [z, n, left] = b;
  if (!(z[0] === 0 && z[1] === 0 && z[2] === W - 1 && z[3] === H - 1)) {
    mg.fillStyle = 'rgba(255,20,50,.3)';
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++)
      if (x < z[0] || x > z[2] || y < z[1] || y > z[3]) mg.fillRect(x * CS, y * CS, CS, CS);
    mg.strokeStyle = '#ff1744'; mg.lineWidth = 2; mg.strokeRect(z[0] * CS, z[1] * CS, (z[2] - z[0] + 1) * CS, (z[3] - z[1] + 1) * CS);
  }
  if (left) { mg.strokeStyle = '#ffa000'; mg.lineWidth = 1; mg.setLineDash([3, 2]);
    mg.strokeRect(n[0] * CS, n[1] * CS, (n[2] - n[0] + 1) * CS, (n[3] - n[1] + 1) * CS); mg.setLineDash([]); }
}
"""
PATCHES = [                    # (text in the kit's viewer.js, what to put instead)
    ("    this.tick = fr.t;\n", "    this.tick = fr.t; this.borderInfo = fr.border || null;\n"),
    ("  renderer.render(scene, camera);\n", "  if (sim) updateBorder(now);\n  renderer.render(scene, camera);\n"),
    ("  mg.strokeStyle = 'rgba(255,255,255,.8)';", "  drawBorderMini();\n  mg.strokeStyle = 'rgba(255,255,255,.8)';"),
]
HTML_PATCH = ('<button data-s="4">4&times;</button></div>',
              '<button data-s="4">4&times;</button><button data-s="8">8&times;</button><button data-s="16">16&times;</button></div>')


def make_3d_viewer():
    """Copy the kit's viewer to viewer_lab and add the border. Returns the folder to show."""
    import shutil
    src, dst = arena.VIEWER, os.path.join(HERE, "viewer_lab")
    try:
        with open(os.path.join(src, "viewer.js"), encoding="utf-8") as f:
            js = f.read()
        for old, new in PATCHES:
            if js.count(old) != 1:
                raise ValueError("the kit's viewer.js changed")
            js = js.replace(old, new)
        os.makedirs(dst, exist_ok=True)
        for name in os.listdir(src):
            path = os.path.join(src, name)
            if os.path.isdir(path):
                shutil.copytree(path, os.path.join(dst, name), dirs_exist_ok=True)
            elif name == "index.html":
                with open(path, encoding="utf-8") as f:
                    html = f.read()
                with open(os.path.join(dst, name), "w", encoding="utf-8") as f:
                    f.write(html.replace(*HTML_PATCH))
            elif name not in ("viewer.js", "replay.json"):
                shutil.copy2(path, os.path.join(dst, name))
        with open(os.path.join(dst, "viewer.js"), "w", encoding="utf-8") as f:
            f.write(js + BORDER_JS)
        return dst
    except Exception as e:
        print("3D: could not add the border (" + str(e) + "), showing the battle without it.")
        return src


def serve(folder):
    """Like arena.serve(), but for any folder."""
    import http.server
    import webbrowser

    class Quiet(arena._Quiet):
        def __init__(self, *args, **kwargs):
            http.server.SimpleHTTPRequestHandler.__init__(self, *args, directory=folder, **kwargs)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    url = "http://127.0.0.1:" + str(server.server_address[1]) + "/"
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    print("The 3D battle is open in your browser:", url)
    server.serve_forever()


def cell_in(msg):
    """The last two whole numbers in a message, if they are a cell on the map."""
    nums = [int(w) for w in msg.replace(",", " ").split() if w.isdigit()]
    if len(nums) >= 2 and nums[-2] < W and nums[-1] < H:
        return nums[-2], nums[-1]
    return None


def add_results(total, g):
    for u in g.units:
        name = u.entry.label if u.entry else ("smart bots" if getattr(u.cls, "smart", False) else "kit bots")
        r = total.setdefault((u.species, name), dict(n=0, dealt=0, kills=0, alive=0, errors=0, refused=0))
        r["n"] += 1
        r["dealt"] += u.dealt
        r["kills"] += u.kills
        r["alive"] += u.alive
        r["errors"] += len(u.errors)
        r["refused"] += len(u.refused)


if __name__ == "__main__":
    root = tk.Tk()
    w, h = min(1360, root.winfo_screenwidth()), min(690, root.winfo_screenheight() - 70)
    root.geometry(f"{w}x{h}+0+0")
    App(root)
    root.mainloop()
