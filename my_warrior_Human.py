# Four Species - Week 15 - my warrior
# Your species: Human. Your ability: shield, medkit or grenade.
from warriors import Human, Move, Attack, Use, Wait
import random


class MyWarrior(Human):
    def __init__(self):
        super().__init__()                      # always the first line
        self.name = "..."                       # TODO 1: a name, 12 letters at most
        self.ability = "shield"                   # TODO 2: shield, medkit or grenade
        self.spend(hp=4, attack=3, defense=3)   # TODO 3: your 10 points

    def decide(self, view):
        # TODO 4: your rules, the most important first
        return Wait()


if __name__ == "__main__":                      # in Thonny: a practice battle in your browser
    from arena import practice
    practice(MyWarrior)
