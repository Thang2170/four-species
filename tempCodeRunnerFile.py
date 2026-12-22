# Four Species - Week 15 - my warrior
# Your species: Synth. Your ability: scan, overclock or repair.
from warriors import Synth, Move, Attack, Use, Wait
import random


def find_and_attack(view):
    targets = view.enemies_in_range()
    if targets:
        lowest_target = targets[0]
        for target in targets:
            if lowest_target.hp > target.hp:
                lowest_target = target
        return Attack(lowest_target)
    return Wait()

class MyWarrior(Synth):
    def __init__(self):
        super().__init__()                      # always the first line
        self.name = "Car Lost"                       # TODO 1: a name, 12 letters at most
        self.ability = "overclock"                   # TODO 2: cloak, teleport or blast
        self.spend(hp=0, attack=10, defense=0)   # TODO 3: your 10 points
        self.goal = 'BASE'
    def decide(self, view):
        # TODO 4: your rules, the most important first
        if view.tick > 5:
            self.goal = 'SCOUT'
        if self.goal == 'BASE':
            find_and_attack(view)

        elif self.goal == 'SCOUT':
            find_and_attack(view)
            return Move(random.choice(["N", "E", "S", "W"]))
        return Move(random.choice(["N", "E", "S", "W"]))

if __name__ == "__main__":                      # in Thonny: a practice battle in your browser
    from arena import practice
    practice(MyWarrior)
# staying at base         if self.goal == 'BASE':
#             find_and_attack(view)