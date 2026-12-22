"""Practice bots: simple warriors that fill the teams in a practice battle.

They are easy on purpose: attack what is in range, walk to what they see,
otherwise wander. Your warrior should beat them.
"""
import random

from warriors import Attack, Human, Move, Synth, Tidekin, Use, Wait, Xeno

NO_TARGET = ("shield", "scan", "overclock", "repair", "cloak")
ENEMY_TARGET = ("whirlpool", "ink", "blast")


def bot_decide(self, view):
    me = view.me
    near = view.enemies_in_range()
    if me.ability_ready and view.enemies:
        closest = min(view.enemies, key=view.distance)
        if self.ability in NO_TARGET and near and me.hp < me.max_hp * 0.6:
            return Use(self.ability)
        if self.ability in ENEMY_TARGET and view.distance(closest) <= 3:
            return Use(self.ability, closest)
        if self.ability == "grenade" and view.distance(closest) <= 3:
            return Use("grenade", (closest.x, closest.y))
    if near:
        return Attack(min(near, key=lambda e: e.hp))
    if view.enemies:
        goal = min(view.enemies, key=view.distance)
        goal = (goal.x, goal.y)
    elif view.powerups:
        p = min(view.powerups, key=view.distance)
        goal = (p.x, p.y)
    else:
        if self.goal is None or self.goal == (me.x, me.y) or random.random() < 0.05:
            self.goal = (random.randint(8, view.width - 9), random.randint(5, view.height - 6))
        goal = self.goal
    d = view.step_toward(goal)
    if d is None:
        self.goal = None
        d = random.choice(["N", "E", "S", "W"])
    return Move(d)


class HumanBot(Human):
    def __init__(self):
        super().__init__()
        self.name = "Trooper"
        self.spend(hp=4, attack=3, defense=3)
        self.ability = "shield"
        self.goal = None
    decide = bot_decide


class TidekinBot(Tidekin):
    def __init__(self):
        super().__init__()
        self.name = "Reefling"
        self.spend(hp=4, attack=3, defense=3)
        self.ability = "whirlpool"
        self.goal = None
    decide = bot_decide


class SynthBot(Synth):
    def __init__(self):
        super().__init__()
        self.name = "Drone"
        self.spend(hp=4, attack=3, defense=3)
        self.ability = "repair"
        self.goal = None
    decide = bot_decide


class XenoBot(Xeno):
    def __init__(self):
        super().__init__()
        self.name = "Spawn"
        self.spend(hp=4, attack=3, defense=3)
        self.ability = "blast"
        self.goal = None
    decide = bot_decide


BOTS = (HumanBot, TidekinBot, SynthBot, XenoBot)


# ---------------------------------------------------------------- reserve bots
# A Reserve only fills an empty place in a species (a student who dropped, or is absent
# with no code). It is weak ON PURPOSE, so it never wins a battle for its species:
# 7 of the 10 points, never uses its ability or the radio, never chases anyone.
# It hits what is already in range; otherwise it wanders. tools/reserve_test.py
# checks it (200 battles: a species wins 49 with 1 Reserve, 55 with all students).

def reserve_decide(self, view):
    near = view.enemies_in_range()
    if near:
        return Attack(random.choice(near))
    me = view.me
    if self.goal is None or self.goal == (me.x, me.y) or random.random() < 0.1:
        self.goal = (random.randint(2, view.width - 3), random.randint(2, view.height - 3))
    d = view.step_toward(self.goal)
    if d is None:
        self.goal = None
        return Wait()
    return Move(d)


def _reserve(species):
    def __init__(self):
        species.__init__(self)
        self.name = "Reserve"
        self.spend(hp=4, attack=2, defense=1)
        self.ability = species.abilities[0]
        self.goal = None
    return type(species.species + "Reserve", (species,), {"__init__": __init__, "decide": reserve_decide, "reserve": True})


RESERVES = tuple(_reserve(r) for r in (Human, Tidekin, Synth, Xeno))
