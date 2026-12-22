"""Four Species: the battle engine. Students do not need to read this file.

The engine owns the real game state. Student objects only ever get a View
(copies of what their warrior can see) and return one action per tick.
"""
import importlib.util
import os
import _thread
import random
import sys
import threading
import time
import traceback

from warriors import (DIRECTIONS, MAX_NAME, POINT_VALUE, SPECIES, Attack, Move,
                      SetupError, Use, Wait, Warrior)

WIDTH, HEIGHT = 32, 22
MAX_TICKS = 400
TIME_LIMIT = 0.05            # seconds for one decide()
INIT_LIMIT = 0.5             # seconds for __init__
STARTS = [(3, 3), (3, HEIGHT - 4), (WIDTH - 4, 3), (WIDTH - 4, HEIGHT - 4)]
WALKABLE = ("grass", "sand", "water")
TILE_CODE = {"sea": "~", "sand": "s", "grass": "g", "water": "w", "rock": "r", "tree": "t"}
STEP = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}

POWERUPS = 7                 # on the map at the same time
POWERUP_KINDS = ("attack", "defense", "heal")
BUFF_TICKS = 20              # Human: twice as long
HEAL_POWERUP = 25
RESPAWN_TICKS = 25

# ability: cooldown, what the target must be, how far
ABILITY = {
    "shield":    {"cd": 18, "target": None},
    "medkit":    {"cd": 20, "target": "self_or_ally", "reach": 1},
    "grenade":   {"cd": 15, "target": "cell", "reach": 3},
    "tide":      {"cd": 12, "target": "cell", "reach": 2},
    "whirlpool": {"cd": 10, "target": "enemy", "reach": 3},
    "ink":       {"cd": 15, "target": "enemy", "reach": 3},
    "scan":      {"cd": 20, "target": None},
    "overclock": {"cd": 20, "target": None},
    "repair":    {"cd": 0, "target": None},          # once per battle
    "cloak":    {"cd": 18, "target": None},
    "teleport":      {"cd": 12, "target": "cell", "reach": 3},
    "blast":      {"cd": 10, "target": "enemy", "reach": 3},
}
SHIELD_TICKS, SHIELD_DEF = 5, 4
MEDKIT_HEAL = 25
GRENADE_DMG = 6
TIDE_TICKS = 30
WHIRL_DMG = 3
INK_TICKS = 5
SCAN_TICKS, SCAN_BONUS = 3, 5
OVERCLOCK_TICKS, STUN_TICKS = 3, 2
REPAIR_HEAL = 30
CLOAK_TICKS = 3
BLAST_DMG = 5
DRAIN_TICKS = 3


# ---------------------------------------------------------------- the map

def _noise(rng):
    g = [rng.random() for _ in range(64 * 64)]

    def v(a, b):
        return g[(a & 63) * 64 + (b & 63)]

    def ease(t):
        return t * t * (3 - 2 * t)

    def f(x, y):
        xi, yi = int(x // 1), int(y // 1)
        u, w = ease(x - xi), ease(y - yi)
        top = v(xi, yi) + (v(xi + 1, yi) - v(xi, yi)) * u
        bot = v(xi, yi + 1) + (v(xi + 1, yi + 1) - v(xi, yi + 1)) * u
        return top + (bot - top) * w
    return f


def make_map(seed):
    """A list of WIDTH*HEIGHT tile names. Every start can reach every other start."""
    import math
    s = seed
    while True:
        rng = random.Random(s * 9973 + 1)
        n1, n2, n3 = _noise(rng), _noise(rng), _noise(rng)
        ph = rng.random() * 6.28
        tiles = []
        for y in range(HEIGHT):
            for x in range(WIDTH):
                nx = (x - (WIDTH - 1) / 2) / (WIDTH / 2)
                ny = (y - (HEIGHT - 1) / 2) / (HEIGHT / 2)
                d = (nx ** 4 + ny ** 4) ** 0.25 + (n1(x * 0.22, y * 0.22) - 0.5) * 0.38
                k = "sea"
                if d < 0.99:
                    k = "sand" if d > 0.86 else "grass"
                    if abs(ny - 0.32 * math.sin(nx * 2.7 + ph)) < 0.085:
                        k = "water"
                    elif n2(x * 0.3, y * 0.3) > 0.74:
                        k = "water"
                    elif k == "grass" and n3(x * 0.33, y * 0.33) > 0.76:
                        k = "rock"
                    elif k == "grass" and rng.random() < 0.075:
                        k = "tree"
                tiles.append(k)
        for sx, sy in STARTS:
            for y in range(sy - 3, sy + 4):
                for x in range(sx - 3, sx + 4):
                    if 0 <= x < WIDTH and 0 <= y < HEIGHT and (x - sx) ** 2 + (y - sy) ** 2 <= 8:
                        tiles[y * WIDTH + x] = "grass"
        seen = {STARTS[0]}
        todo = [STARTS[0]]
        while todo:
            x, y = todo.pop()
            for dx, dy in STEP.values():
                c = (x + dx, y + dy)
                if 0 <= c[0] < WIDTH and 0 <= c[1] < HEIGHT and c not in seen and tiles[c[1] * WIDTH + c[0]] in WALKABLE:
                    seen.add(c)
                    todo.append(c)
        if all(st in seen for st in STARTS):
            return tiles
        s += 1


# ---------------------------------------------------------------- what students see

class Seen:
    """A copy of another warrior, as you see it this tick."""
    __slots__ = ("name", "species", "x", "y", "hp", "max_hp", "_id")

    def __init__(self, u):
        self.name, self.species, self.x, self.y = u.name, u.species_name, u.x, u.y
        self.hp, self.max_hp, self._id = u.hp, u.max_hp, u.id

    def __repr__(self):
        return self.name + "(" + self.species + ") at (" + str(self.x) + ", " + str(self.y) + ") hp " + str(self.hp)


class PowerUp:
    """A power-up you can see: kind is "attack", "defense" or "heal"."""
    __slots__ = ("kind", "x", "y")

    def __init__(self, p):
        self.kind, self.x, self.y = p["kind"], p["x"], p["y"]

    def __repr__(self):
        return self.kind + " power-up at (" + str(self.x) + ", " + str(self.y) + ")"


class Me:
    """A copy of your own warrior this tick."""

    def __init__(self, g, u):
        t = g.tick
        self.name, self.species, self.x, self.y = u.name, u.species_name, u.x, u.y
        self.hp, self.max_hp = u.hp, u.max_hp
        self.attack = g.attack_of(u)
        self.defense = g.defense_of(u)
        self.range = u.range
        self.vision = g.vision_of(u)
        self.ability = u.ability
        self.cooldown = max(0, u.ready_at - t)
        self.ability_ready = self.cooldown == 0 and not (u.ability == "repair" and u.repaired)
        self._id = u.id

    def __repr__(self):
        return "me: " + self.name + " at (" + str(self.x) + ", " + str(self.y) + ") hp " + str(self.hp) + "/" + str(self.max_hp)


def _xy(thing, y=None):
    if y is not None:
        return thing, y
    if isinstance(thing, (tuple, list)) and len(thing) == 2:
        return thing[0], thing[1]
    return thing.x, thing.y


class View:
    """Everything your warrior can see this tick. Changing it changes nothing in the game."""

    def __init__(self, g, u):
        self._g, self._u = g, u
        self.me = Me(g, u)
        self.tick = g.tick
        self.width, self.height = WIDTH, HEIGHT
        self.enemies = [Seen(e) for e in u.sees]
        self.allies = [Seen(a) for a in g.units if a.alive and a is not u and a.species == u.species
                       and (a.x - u.x) ** 2 + (a.y - u.y) ** 2 <= self.me.vision ** 2 + 1]
        self.powerups = [PowerUp(p) for p in g.powerups if u.seen[p["y"] * WIDTH + p["x"]]
                         and (p["x"] - u.x) ** 2 + (p["y"] - u.y) ** 2 <= self.me.vision ** 2 + 1]
        self.messages = list(g.radio[u.species])

    def tile(self, x, y):
        """"grass", "sand", "water", "rock", "tree", "sea", or "unknown" (not seen yet)."""
        if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
            return "sea"
        if not self._u.seen[y * WIDTH + x]:
            return "unknown"
        return self._g.tiles[y * WIDTH + x]

    def can_walk(self, x, y):
        """True if you could stand on (x, y): a free grass, sand or water cell."""
        if self.tile(x, y) not in WALKABLE:
            return False
        for o in self.enemies + self.allies:
            if o.x == x and o.y == y:
                return False
        return not (x == self.me.x and y == self.me.y)

    def distance(self, x, y=None):
        """Steps from you to (x, y). You can also give a warrior or a power-up."""
        x, y = _xy(x, y)
        return abs(x - self.me.x) + abs(y - self.me.y)

    def enemies_in_range(self):
        """The enemies you can Attack right now."""
        return [e for e in self.enemies if self.distance(e) <= self.me.range]

    def step_toward(self, x, y=None):
        """A direction that gets you closer to (x, y), or None. Simple: it can get stuck behind rocks."""
        x, y = _xy(x, y)
        dx, dy = x - self.me.x, y - self.me.y
        options = []
        if dx > 0: options.append(("E", abs(dx)))
        if dx < 0: options.append(("W", abs(dx)))
        if dy > 0: options.append(("S", abs(dy)))
        if dy < 0: options.append(("N", abs(dy)))
        options.sort(key=lambda o: -o[1])
        for d, _ in options:
            sx, sy = STEP[d]
            if self.can_walk(self.me.x + sx, self.me.y + sy):
                return d
        return None

    def __repr__(self):
        return ("View(tick " + str(self.tick) + ", " + repr(self.me) + ", " + str(len(self.enemies)) +
                " enemies, " + str(len(self.allies)) + " allies, " + str(len(self.powerups)) + " power-ups)")


# ---------------------------------------------------------------- running student code safely

class TimeUp(Exception):
    pass


class _Watchdog:
    """One background thread. If student code runs past its deadline, it interrupts the main thread."""

    def __init__(self):
        self.lock = threading.Lock()
        self.deadline = None
        self.fired = False
        t = threading.Thread(target=self.loop, daemon=True)
        t.start()

    def loop(self):
        while True:
            time.sleep(0.003)
            with self.lock:
                if self.deadline is not None and time.perf_counter() > self.deadline:
                    self.deadline = None
                    self.fired = True
                    _thread.interrupt_main()


_watchdog = None


def run_limited(fn, seconds, *args):
    """Call fn(*args). Raises TimeUp if it runs longer than `seconds` (even an endless loop)."""
    global _watchdog
    if seconds is None:
        return fn(*args)
    if _watchdog is None:
        _watchdog = _Watchdog()
    wd = _watchdog
    with wd.lock:
        wd.fired = False
        wd.deadline = time.perf_counter() + seconds
    try:
        try:
            return fn(*args)
        finally:
            with wd.lock:
                wd.deadline = None
                fired = wd.fired
            if fired:
                time.sleep(0.05)          # let a late interrupt arrive here, not later
    except KeyboardInterrupt:
        if wd.fired:
            wd.fired = False
            raise TimeUp()
        raise


def explain(exc, path=None):
    """'line 12: NameError: ...' using the student's own file when possible."""
    if isinstance(exc, TimeUp):
        return "too slow: decide() took more than " + str(int(TIME_LIMIT * 1000)) + " ms"
    if isinstance(exc, SetupError):
        return str(exc)
    line = ""
    for fr in traceback.extract_tb(exc.__traceback__):
        if path is None or os.path.abspath(fr.filename) == os.path.abspath(path):
            line = "line " + str(fr.lineno) + ": "
    return line + type(exc).__name__ + ": " + str(exc)


def load_warrior(path):
    """Load a student file and return its warrior class (one class that inherits from a species)."""
    name = "warrior_" + str(abs(hash(os.path.abspath(path))))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    found = [c for c in vars(mod).values() if isinstance(c, type) and issubclass(c, Warrior)
             and c not in SPECIES and c is not Warrior and c.__module__ == name]
    if not found:
        raise SetupError("No warrior class found. Write: class YourName(Human): ... (or Tidekin, Synth, Xeno)")
    if len(found) > 1:
        raise SetupError("Write only one warrior class in this file. Found: " + ", ".join(c.__name__ for c in found))
    cls = found[0]
    cls._path = os.path.abspath(path)
    return cls


# ---------------------------------------------------------------- one warrior inside the engine

class Unit:
    def __init__(self, uid, cls, owner):
        self.id, self.cls, self.owner = uid, cls, owner
        self.species = next(i for i, r in enumerate(SPECIES) if issubclass(cls, r))
        self.species_name = SPECIES[self.species].species
        self.path = getattr(cls, "_path", None)
        self.reserve = bool(getattr(cls, "reserve", False))   # a Reserve bot (bots.RESERVES)
        self.notes = []                       # setup warnings
        self.errors = []                      # (tick, text)
        self.refused = []                     # (tick, text)
        self.obj = None
        self.x = self.y = 0
        self.alive, self.kills, self.dealt, self.taken, self.died_at = True, 0, 0, 0, None
        self.buff_atk = self.buff_def = 0
        self.buff_until = self.shield_until = self.ink_until = self.scan_until = -1
        self.overclock_until = self.cloak_until = -1
        self.stun_from = self.stun_until = -1
        self.drain, self.drain_by = 0, None
        self.ready_at, self.repaired, self.wade = 0, False, 0
        self.sees = []
        self.seen = bytearray(WIDTH * HEIGHT)
        self.said = ""
        self.timeouts = 0

    def setup(self):
        R = SPECIES[self.species]
        try:
            self.obj = run_limited(self.cls, INIT_LIMIT)
        except Exception as e:
            self.notes.append("__init__ failed: " + explain(e, self.path) + ". Playing with base stats.")
            self.obj = self.cls.__new__(self.cls)
            Warrior.__init__(self.obj)
        o = self.obj
        points = None
        if not getattr(o, "_made", False):
            self.notes.append("super().__init__() was not called. Playing with base stats.")
            Warrior.__init__(o)
        else:
            points = o._points
            if points is None:
                self.notes.append("spend() was not called: no extra points.")
        name = getattr(o, "name", None)
        if not isinstance(name, str) or not name.strip():
            name = self.cls.__name__
        self.name = name.strip()[:MAX_NAME]
        ability = getattr(o, "ability", None)
        if ability not in R.abilities:
            self.notes.append("ability must be one of " + ", ".join(R.abilities) + ". Using " + R.abilities[0] + ".")
            ability = R.abilities[0]
        self.ability = ability
        p = points or {"hp": 0, "attack": 0, "defense": 0, "vision": 0}
        self.points = dict(p)
        self.max_hp = R.base["hp"] + POINT_VALUE["hp"] * p["hp"]
        self.hp = self.max_hp
        self.attack = R.base["attack"] + p["attack"]
        self.defense = R.base["defense"] + p["defense"]
        self.range = R.base["range"]
        self.vision = R.base["vision"] + p["vision"]


# ---------------------------------------------------------------- the game

class Game:
    """warriors: a list of (class, owner) pairs. Each class inherits from one species."""

    def __init__(self, warriors, seed=1, max_ticks=MAX_TICKS, time_limit=TIME_LIMIT):
        self.seed, self.max_ticks, self.time_limit = seed, max_ticks, time_limit
        self.rng = random.Random(seed)
        random.seed(seed)                     # students' random: same battle every time
        self.tiles = make_map(seed)
        self.base_tiles = list(self.tiles)
        self.tick = 0
        self.units = [Unit(i, cls, owner) for i, (cls, owner) in enumerate(warriors)]
        for u in self.units:
            u.setup()
        count = {}
        for u in self.units:                  # same name twice: add a number
            count[u.name] = count.get(u.name, 0) + 1
            if count[u.name] > 1:
                u.name = (u.name[:MAX_NAME - 3] + " " + str(count[u.name]))
        self.place()
        self.powerups, self.next_pid, self.respawn = [], 0, []
        for i in range(POWERUPS):
            self.spawn_powerup(POWERUP_KINDS[i % 3])
        self.radio = [[] for _ in SPECIES]
        self.tides = {}                       # cell -> tick when it turns back
        self.winner = None
        self.update_vision()
        self.replay = {"format": 1, "seed": seed, "width": WIDTH, "height": HEIGHT, "max_ticks": max_ticks,
                       "tiles": ["".join(TILE_CODE[self.tiles[y * WIDTH + x]] for x in range(WIDTH)) for y in range(HEIGHT)],
                       "units": [{"id": u.id, "species": u.species, "name": u.name, "cls": u.cls.__name__, "owner": u.owner, "reserve": u.reserve, "x": u.x, "y": u.y,
                                  "hp": u.hp, "max_hp": u.max_hp, "attack": u.attack, "defense": u.defense,
                                  "range": u.range, "vision": u.vision, "ability": u.ability} for u in self.units],
                       "powerups": [dict(p) for p in self.powerups], "ticks": []}

    # ----- setup helpers
    def at(self, x, y):
        if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
            return "sea"
        return self.tiles[y * WIDTH + x]

    def unit_at(self, x, y):
        for u in self.units:
            if u.alive and u.x == x and u.y == y:
                return u
        return None

    def place(self):
        for r in range(len(SPECIES)):
            team = [u for u in self.units if u.species == r]
            self.rng.shuffle(team)
            sx, sy = STARTS[r]
            cells, seen, todo = [], {(sx, sy)}, [(sx, sy)]
            while todo and len(cells) < len(team):
                x, y = todo.pop(0)
                if self.at(x, y) in WALKABLE:
                    cells.append((x, y))
                for dx, dy in STEP.values():
                    c = (x + dx, y + dy)
                    if c not in seen and self.at(*c) in WALKABLE:
                        seen.add(c)
                        todo.append(c)
            for u, (x, y) in zip(team, cells):
                u.x, u.y = x, y

    def spawn_powerup(self, kind):
        for _ in range(200):
            x = 5 + self.rng.randrange(WIDTH - 10)
            y = 3 + self.rng.randrange(HEIGHT - 6)
            if self.at(x, y) not in ("grass", "sand") or self.unit_at(x, y):
                continue
            if any(p["x"] == x and p["y"] == y for p in self.powerups):
                continue
            p = {"id": self.next_pid, "kind": kind, "x": x, "y": y}
            self.next_pid += 1
            self.powerups.append(p)
            return p
        return None

    # ----- current stats
    def attack_of(self, u):
        a = u.attack + (u.buff_atk if u.buff_until >= self.tick else 0)
        return a * 2 if u.overclock_until >= self.tick else a

    def defense_of(self, u):
        d = u.defense + (u.buff_def if u.buff_until >= self.tick else 0)
        return d + (SHIELD_DEF if u.shield_until >= self.tick else 0)

    def vision_of(self, u):
        return 1 if u.ink_until >= self.tick else u.vision

    def update_vision(self):
        """Who sees whom, for the next decide(). Also marks seen cells."""
        alive = [u for u in self.units if u.alive]
        scanners = [s for s in alive if s.scan_until >= self.tick + 1]
        for u in alive:
            v = self.vision_of(u)
            for y in range(max(0, u.y - v), min(HEIGHT, u.y + v + 1)):
                for x in range(max(0, u.x - v), min(WIDTH, u.x + v + 1)):
                    if (x - u.x) ** 2 + (y - u.y) ** 2 <= v * v + 1:
                        u.seen[y * WIDTH + x] = 1
            sees = []
            for e in alive:
                if e.species == u.species or e.cloak_until >= self.tick + 1:
                    continue
                if (e.x - u.x) ** 2 + (e.y - u.y) ** 2 <= v * v + 1:
                    sees.append(e)
                elif any(s.species == u.species and (e.x - s.x) ** 2 + (e.y - s.y) ** 2 <= (s.vision + SCAN_BONUS) ** 2 + 1
                         for s in scanners):
                    sees.append(e)
            u.sees = sees

    # ----- one tick
    def ask(self, u):
        """Run the student's decide(); always returns a valid action object or Wait()."""
        u.said = ""
        if u.stun_from <= self.tick <= u.stun_until:
            u.said = "stunned (overclock)"
            return Wait()
        view = View(self, u)
        u.obj._outbox = None
        try:
            a = run_limited(u.obj.decide, self.time_limit, view)
        except Exception as e:
            if isinstance(e, TimeUp):
                u.timeouts += 1
            u.errors.append((self.tick, explain(e, u.path)))
            u.said = "error, so Wait()"
            return Wait()
        msg = getattr(u.obj, "_outbox", None)
        if msg:
            self.outbox.append((u, msg))
        if not isinstance(a, (Move, Attack, Use, Wait)):
            self.refuse(u, "decide() returned " + repr(a)[:30] + ", not Move, Attack, Use or Wait")
            return Wait()
        u.said = repr(a)[:40]
        return a

    def refuse(self, u, why):
        u.refused.append((self.tick, why))
        u.said = (u.said + "  (refused: " + why + ")")[:90] if u.said else "refused: " + why

    def target_unit(self, u, t, want_enemy):
        """The real unit behind a Seen copy, if u may target it."""
        tid = getattr(t, "_id", None)
        if tid is None or not isinstance(tid, int) or not (0 <= tid < len(self.units)):
            return None, "target must be an enemy from view.enemies" if want_enemy else "target must be an ally from view.allies"
        o = self.units[tid]
        if not o.alive:
            return None, o.name + " is already defeated"
        if want_enemy:
            if o.species == u.species:
                return None, o.name + " is on your team"
            if o not in u.sees or o.cloak_until >= self.tick:
                return None, o.name + " is not visible"
        elif o.species != u.species:
            return None, o.name + " is not on your team"
        return o, None

    def hurt(self, o, dmg, by, ev, cause):
        if not o.alive:
            return
        o.hp -= dmg
        o.taken += dmg
        if by is not None:
            by.dealt += dmg
        ev.append({"e": "hurt", "u": o.id, "dmg": dmg, "by": by.id if by else None, "cause": cause})
        if o.hp <= 0:
            self.kill(o, by, ev)

    def kill(self, o, by, ev):
        o.hp, o.alive, o.died_at = 0, False, self.tick
        if by is not None and by is not o:
            by.kills += 1
        ev.append({"e": "death", "u": o.id, "by": by.id if by else None})

    def use(self, u, a, ev):
        T = self.tick
        name = a.ability
        if name != u.ability:
            return self.refuse(u, '"' + str(name) + '" is not your ability (yours is "' + u.ability + '")')
        if u.cloak_until >= T and name != "cloak":
            return self.refuse(u, "you cannot use abilities while cloaked")
        if name == "repair" and u.repaired:
            return self.refuse(u, "repair works only once")
        if u.ready_at > T:
            return self.refuse(u, name + " is cooling down: " + str(u.ready_at - T) + " ticks left")
        spec = ABILITY[name]
        kind, reach = spec["target"], spec.get("reach", 0)
        target, cell = None, None
        if kind == "enemy":
            target, why = self.target_unit(u, a.target, True)
            if why:
                return self.refuse(u, why)
            if abs(target.x - u.x) + abs(target.y - u.y) > reach:
                return self.refuse(u, target.name + " is too far for " + name + " (more than " + str(reach) + ")")
        elif kind == "self_or_ally":
            if a.target is None or getattr(a.target, "_id", None) == u.id:
                target = u
            else:
                target, why = self.target_unit(u, a.target, False)
                if why:
                    return self.refuse(u, why)
                if abs(target.x - u.x) + abs(target.y - u.y) > reach:
                    return self.refuse(u, target.name + " must be next to you")
        elif kind == "cell":
            try:
                cell = _xy(a.target)
                cell = (int(cell[0]), int(cell[1]))
            except Exception:
                return self.refuse(u, name + " needs a cell (x, y) as target")
            if abs(cell[0] - u.x) + abs(cell[1] - u.y) > reach:
                return self.refuse(u, "cell " + str(cell) + " is too far for " + name + " (more than " + str(reach) + ")")
        # checks per ability
        if name == "tide":
            if self.at(*cell) not in ("grass", "sand") or any(p["x"] == cell[0] and p["y"] == cell[1] for p in self.powerups):
                return self.refuse(u, "tide needs a grass or sand cell without a power-up")
        if name == "teleport":
            if self.at(*cell) not in WALKABLE or self.unit_at(*cell):
                return self.refuse(u, "teleport needs a free grass, sand or water cell")
        u.ready_at = T + spec["cd"]
        ev.append({"e": "use", "u": u.id, "name": name,
                   "t": target.id if target is not None else (list(cell) if cell else None)})
        if name == "shield":
            u.shield_until = T + SHIELD_TICKS - 1
        elif name == "medkit":
            self.heal(target, MEDKIT_HEAL, ev, "medkit")
        elif name == "grenade":
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                o = self.unit_at(cell[0] + dx, cell[1] + dy)
                if o and o.species != u.species and o.cloak_until < T:
                    self.hurt(o, GRENADE_DMG, u, ev, "grenade")
        elif name == "tide":
            i = cell[1] * WIDTH + cell[0]
            self.tiles[i] = "water"
            self.tides[i] = T + TIDE_TICKS
            ev.append({"e": "tile", "x": cell[0], "y": cell[1], "k": "w"})
        elif name == "whirlpool":
            dx, dy = u.x - target.x, u.y - target.y
            step = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy > 0 else -1)
            nx, ny = target.x + step[0], target.y + step[1]
            if self.at(nx, ny) in WALKABLE and not self.unit_at(nx, ny):
                target.x, target.y = nx, ny
                ev.append({"e": "pull", "u": target.id, "x": nx, "y": ny})
            self.hurt(target, WHIRL_DMG, u, ev, "whirlpool")
        elif name == "ink":
            target.ink_until = T + INK_TICKS
        elif name == "scan":
            u.scan_until = T + SCAN_TICKS
        elif name == "overclock":
            u.overclock_until = T + OVERCLOCK_TICKS - 1
            u.stun_from, u.stun_until = T + OVERCLOCK_TICKS, T + OVERCLOCK_TICKS + STUN_TICKS - 1
        elif name == "repair":
            u.repaired = True
            self.heal(u, REPAIR_HEAL, ev, "repair")
        elif name == "cloak":
            u.cloak_until = T + CLOAK_TICKS - 1
        elif name == "teleport":
            u.x, u.y = cell
            ev.append({"e": "teleport", "u": u.id, "x": cell[0], "y": cell[1]})
        elif name == "blast":
            target.drain, target.drain_by = DRAIN_TICKS, u
            self.hurt(target, BLAST_DMG, u, ev, "blast")

    def heal(self, o, amount, ev, cause):
        amount = min(amount, o.max_hp - o.hp)
        if amount > 0 and o.alive:
            o.hp += amount
            ev.append({"e": "heal", "u": o.id, "hp": amount, "cause": cause})

    def step(self):
        """Play one tick. Returns the list of events."""
        if self.winner is not None:
            return []
        self.tick += 1
        T, ev = self.tick, []
        alive = [u for u in self.units if u.alive]
        self.outbox = []
        actions = [(u, self.ask(u)) for u in alive]
        # 1. abilities
        uses = [(u, a) for u, a in actions if isinstance(a, Use)]
        self.rng.shuffle(uses)
        for u, a in uses:
            if u.alive:
                self.use(u, a, ev)
        # 2. attacks, all at the same time
        hits = []
        for u, a in actions:
            if not isinstance(a, Attack) or not u.alive:
                continue
            if u.cloak_until >= T:
                self.refuse(u, "you cannot attack while cloaked")
                continue
            o, why = self.target_unit(u, a.target, True)
            if why:
                self.refuse(u, why)
                continue
            dist = abs(o.x - u.x) + abs(o.y - u.y)
            if dist > u.range:
                self.refuse(u, o.name + " is out of range (distance " + str(dist) + ", your range " + str(u.range) + ")")
                continue
            dmg = max(1, self.attack_of(u) - self.defense_of(o) // 2 + self.rng.randint(-1, 1))
            hits.append((u, o, dmg))
            ev.append({"e": "attack", "u": u.id, "t": o.id, "dmg": dmg})
        for u, o, dmg in hits:
            if o.alive:
                o.hp -= dmg
                o.taken += dmg
                u.dealt += dmg
                if u.species == 3:
                    o.drain, o.drain_by = DRAIN_TICKS, u
                if o.hp <= 0:
                    self.kill(o, u, ev)
        # 3. moves: a cell can take one warrior; two passes let short lines move
        movers = []
        for u, a in actions:
            if not isinstance(a, Move) or not u.alive:
                continue
            if a.direction not in DIRECTIONS:
                self.refuse(u, 'direction must be "N", "E", "S" or "W", not ' + repr(a.direction))
                continue
            dx, dy = STEP[a.direction]
            nx, ny = u.x + dx, u.y + dy
            if self.at(nx, ny) not in WALKABLE:
                self.refuse(u, "cannot walk into " + self.at(nx, ny) + " at (" + str(nx) + ", " + str(ny) + ")")
                continue
            if self.at(u.x, u.y) == "water" and u.species != 1:
                u.wade += 1
                if u.wade % 2 == 1:
                    u.said += "  (slow in water)"
                    continue
            movers.append((u, nx, ny))
        occupied = {(u.x, u.y) for u in self.units if u.alive}
        for _ in range(2):
            self.rng.shuffle(movers)
            left = []
            for u, nx, ny in movers:
                if (nx, ny) in occupied:
                    left.append((u, nx, ny))
                    continue
                occupied.discard((u.x, u.y))
                occupied.add((nx, ny))
                u.x, u.y = nx, ny
                ev.append({"e": "move", "u": u.id, "x": nx, "y": ny})
            movers = left
        for u, nx, ny in movers:
            u.said += "  (blocked)"
        # 4. power-ups
        for u in self.units:
            if not u.alive:
                continue
            for p in list(self.powerups):
                if p["x"] == u.x and p["y"] == u.y:
                    self.powerups.remove(p)
                    length = BUFF_TICKS * (2 if u.species == 0 else 1)
                    if p["kind"] == "attack":
                        u.buff_atk, u.buff_def, u.buff_until = 3, 0, T + length
                    elif p["kind"] == "defense":
                        u.buff_atk, u.buff_def, u.buff_until = 0, 3, T + length
                    else:
                        self.heal(u, HEAL_POWERUP, ev, "power-up")
                    ev.append({"e": "pickup", "u": u.id, "p": p["id"], "kind": p["kind"]})
                    self.respawn.append((T + RESPAWN_TICKS, p["kind"]))
        # 5. drain and healing
        for u in self.units:
            if not u.alive:
                continue
            if u.drain > 0:
                u.drain -= 1
                self.hurt(u, 1, u.drain_by if (u.drain_by and u.drain_by is not u) else None, ev, "drain")
                if not u.alive:
                    continue
            if u.species == 3 and T % 3 == 0:
                self.heal(u, 1, ev, "regen")
            if u.species == 1 and self.at(u.x, u.y) == "water":
                self.heal(u, 2, ev, "water")
        # 6. tides end, power-ups come back
        for i, until in list(self.tides.items()):
            if until <= T:
                del self.tides[i]
                self.tiles[i] = self.base_tiles[i]
                ev.append({"e": "tile", "x": i % WIDTH, "y": i // WIDTH, "k": TILE_CODE[self.tiles[i]]})
        for item in [r for r in self.respawn if r[0] <= T]:
            self.respawn.remove(item)
            p = self.spawn_powerup(item[1])
            if p:
                ev.append({"e": "spawn", "p": p["id"], "kind": p["kind"], "x": p["x"], "y": p["y"]})
        # 7. radio: teammates read it next tick
        self.radio = [[] for _ in SPECIES]
        for u, msg in self.outbox:
            self.radio[u.species].append((u.name, msg))
        self.update_vision()
        # 8. the end?
        left = sorted({u.species for u in self.units if u.alive})
        if len(left) <= 1 or T >= self.max_ticks:
            if len(left) == 1:
                self.winner = left[0]
            elif not left:
                self.winner = -1
            else:
                score = {r: (sum(1 for u in self.units if u.alive and u.species == r),
                             sum(u.hp for u in self.units if u.alive and u.species == r)) for r in left}
                self.winner = max(left, key=lambda r: score[r])
            ev.append({"e": "win", "species": self.winner})
        self.record(ev)
        return ev

    def flags(self, u):
        T = self.tick
        return ((u.shield_until >= T) * 1 | (u.buff_until >= T and u.buff_atk > 0) * 2 |
                (u.buff_until >= T and u.buff_def > 0) * 4 | (u.cloak_until >= T) * 8 | (u.ink_until >= T) * 16 |
                (u.overclock_until >= T) * 32 | (u.stun_from <= T <= u.stun_until) * 64 | (u.drain > 0) * 128)

    def record(self, ev):
        self.replay["ticks"].append({
            "t": self.tick, "ev": ev,
            "u": [[u.id, u.x, u.y, u.hp, self.flags(u)] for u in self.units if u.alive],
            "said": {str(u.id): u.said for u in self.units if u.alive or u.died_at == self.tick},
            "radio": [[r, n, m] for r in range(len(SPECIES)) for n, m in self.radio[r]],
        })
        if self.winner is not None:
            self.replay["winner"] = self.winner
            self.replay["stats"] = [{"id": u.id, "reserve": u.reserve, "kills": u.kills, "dealt": u.dealt, "taken": u.taken,
                                     "survived": u.died_at or self.tick} for u in self.units]

    def run(self):
        while self.winner is None:
            self.step()
        return self.winner

    def species_summary(self):
        """One line per species: damage by students and, apart, by Reserve bots."""
        lines = []
        for r, R in enumerate(SPECIES):
            mine = [u for u in self.units if u.species == r]
            res = [u for u in mine if u.reserve]
            line = (R.species + ": " + str(len(mine) - len(res)) + " students, damage " +
                    str(sum(u.dealt for u in mine if not u.reserve)))
            if res:
                line += "; " + str(len(res)) + " Reserve, damage " + str(sum(u.dealt for u in res))
            lines.append(line + ("   WINNER" if self.winner == r else ""))
        return lines

    def report(self, u):
        """A short text report on one warrior: what to fix first."""
        lines = [u.name + " (" + u.species_name + ", class " + u.cls.__name__ + ")",
                 "  stats: hp " + str(u.max_hp) + ", attack " + str(u.attack) + ", defense " + str(u.defense) +
                 ", range " + str(u.range) + ", vision " + str(u.vision) + ", ability " + u.ability,
                 "  " + ("survived to the end" if u.alive else "defeated at tick " + str(u.died_at)) +
                 ", defeated " + str(u.kills) + ", damage dealt " + str(u.dealt) + ", damage taken " + str(u.taken)]
        if u.reserve:
            lines.append("  RESERVE BOT: fills an empty place in the species. Its damage is not a student's.")
        for n in u.notes:
            lines.append("  SETUP: " + n)
        if u.errors:
            lines.append("  ERRORS in decide(): " + str(len(u.errors)) + " ticks (each one became Wait())")
            shown = []
            for t, e in u.errors:
                if e not in shown:
                    shown.append(e)
                    lines.append("    tick " + str(t) + ": " + e)
                if len(shown) == 3:
                    break
        if u.refused:
            lines.append("  REFUSED actions: " + str(len(u.refused)) + " (each one became Wait())")
            kinds = {}
            for t, why in u.refused:
                key = why.split(" (")[0][:40]
                kinds.setdefault(key, (t, why, 0))
                kinds[key] = (kinds[key][0], kinds[key][1], kinds[key][2] + 1)
            for t, why, n in sorted(kinds.values(), key=lambda k: -k[2])[:4]:
                lines.append("    " + str(n) + "x, first at tick " + str(t) + ": " + why)
        return "\n".join(lines)
