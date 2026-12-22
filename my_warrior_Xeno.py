# Four Species - Week 15 - my warrior
# Your species: Xeno. Your ability: cloak, teleport or blast.
from warriors import Xeno, Move, Attack, Use, Wait
import random


class MyWarrior(Xeno):
    def __init__(self):
        super().__init__()                      # always the first line
        self.name = "Car Lost"                       # TODO 1: a name, 12 letters at most
        self.ability = "overclock"                   # TODO 2: cloak, teleport or blast
        self.spend(hp=0, attack=10, defense=0)   # TODO 3: your 10 points
        self.goal = 'BASE'
    def decide(self, view):
        # TODO 4: your rules, the most important first
        return Wait()
        


if __name__ == "__main__":                      # in Thonny: a practice battle in your browser
    from arena import practice
    practice(MyWarrior)
