"""Four Species: the classes you use. Do not change this file.

Your warrior is a class that inherits from one species:

    from warriors import Tidekin, Move, Attack, Use, Wait

    class Coralis(Tidekin):
        def __init__(self):
            super().__init__()                  # always first
            self.name = "Coralis"
            self.spend(hp=4, attack=3, defense=2, vision=1)
            self.ability = "ink"

        def decide(self, view):                 # called every tick
            return Wait()
"""

DIRECTIONS = ("N", "E", "S", "W")
POINTS = 10                       # points you can spend
POINT_VALUE = {"hp": 10, "attack": 1, "defense": 1, "vision": 1}
MAX_VISION_POINTS = 3
MAX_SAY = 30                      # letters in one radio message
MAX_NAME = 12                     # letters in a name


# ---------------------------------------------------------------- actions
# decide() returns ONE of these. The engine does it at the end of the tick.

class Move:
    """Move one cell: "N", "E", "S" or "W"."""
    def __init__(self, direction):
        self.direction = direction

    def __repr__(self):
        return 'Move("' + str(self.direction) + '")'


class Attack:
    """Hit an enemy from view.enemies. It must be in range."""
    def __init__(self, target):
        self.target = target

    def __repr__(self):
        return "Attack(" + str(getattr(self.target, "name", self.target)) + ")"


class Use:
    """Use your ability. Some abilities need a target: an enemy, an ally, or a cell (x, y)."""
    def __init__(self, ability, target=None):
        self.ability = ability
        self.target = target

    def __repr__(self):
        if self.target is None:
            return 'Use("' + str(self.ability) + '")'
        return 'Use("' + str(self.ability) + '", ' + str(getattr(self.target, "name", self.target)) + ")"


class Wait:
    """Do nothing this tick."""
    def __repr__(self):
        return "Wait()"


class SetupError(Exception):
    """A mistake in __init__: the message says what to fix."""


# ---------------------------------------------------------------- the base class

class Warrior:
    species = None
    base = {}             # the species' stats before your points
    abilities = ()        # the species' 3 abilities: you pick one

    def __init__(self):
        self.name = type(self).__name__
        self.ability = None
        self._points = None       # what spend() recorded
        self._outbox = None       # what say() recorded this tick
        self._made = True         # proves Warrior.__init__ ran

    def spend(self, hp=0, attack=0, defense=0, vision=0):
        """Spend up to 10 points. 1 point = +10 hp, +1 attack, +1 defense or +1 vision."""
        if not getattr(self, "_made", False):
            raise SetupError("Call super().__init__() first, before spend().")
        if self._points is not None:
            raise SetupError("You can call spend() only once.")
        wanted = {"hp": hp, "attack": attack, "defense": defense, "vision": vision}
        for stat, n in wanted.items():
            if type(n) is not int:
                raise SetupError(stat + " must be a whole number, not " + repr(n) + ".")
            if n < 0:
                raise SetupError(stat + " cannot be negative.")
        total = hp + attack + defense + vision
        if total > POINTS:
            raise SetupError("You spent " + str(total) + " points. The limit is " + str(POINTS) + ".")
        if vision > MAX_VISION_POINTS:
            raise SetupError("You can spend at most " + str(MAX_VISION_POINTS) + " points on vision.")
        self._points = wanted

    def say(self, text):
        """Send a radio message to your species. They read it next tick in view.messages."""
        self._outbox = str(text)[:MAX_SAY]

    def decide(self, view):
        """Write your own decide() in your class. This one only waits."""
        return Wait()


# ---------------------------------------------------------------- the four species

class Human(Warrior):
    species = "Human"
    base = {"hp": 110, "attack": 8, "defense": 3, "range": 1, "vision": 5}
    abilities = ("shield", "medkit", "grenade")
    trait = "Power-ups last twice as long."


class Tidekin(Warrior):
    species = "Tidekin"
    base = {"hp": 110, "attack": 6, "defense": 2, "range": 2, "vision": 5}
    abilities = ("tide", "whirlpool", "ink")
    trait = "Heals 2 hp each tick in water. Others are slow in water."


class Synth(Warrior):
    species = "Synth"
    base = {"hp": 70, "attack": 4, "defense": 2, "range": 3, "vision": 6}
    abilities = ("scan", "overclock", "repair")
    trait = "Long-range laser. Heals only from power-ups and repair."


class Xeno(Warrior):
    species = "Xeno"
    base = {"hp": 106, "attack": 10, "defense": 2, "range": 1, "vision": 4}
    abilities = ("cloak", "teleport", "blast")
    trait = "Its body repairs 1 hp every 3 ticks. Its attacks drain the mind."


SPECIES = (Human, Tidekin, Synth, Xeno)
