# Four Species - Week 15 - my warrior
# Your species: Tidekin. Your ability: tide, whirlpool or ink.
from warriors import Tidekin, Move, Attack, Use, Wait
import random


class MyWarrior(Tidekin):
    def __init__(self):
        super().__init__()                      # always the first line
        self.name = "..."                       # TODO 1: a name, 12 letters at most
        self.ability = "tide"                   # TODO 2: tide, whirlpool or ink
        self.spend(hp=4, attack=3, defense=3)   # TODO 3: your 10 points

    def decide(self, view):
        # TODO 4: your rules, the most important first
        return Wait()


if __name__ == "__main__":                      # in Thonny: a practice battle in your browser
    from arena import practice
    practice(MyWarrior)
