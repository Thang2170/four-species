# Four Species - Week 15 - my warrior
# Your species: Synth. Your ability: scan, overclock or repair.
from warriors import Synth, Move, Attack, Use, Wait
import random



class MyWarrior(Synth):
    def __init__(self):
        super().__init__()                      # always the first line
        self.name = "Car Lost"                       # TODO 1: a name, 12 letters at most
        self.ability = "overclock"                   # TODO 2: cloak, teleport or blast
        self.spend(hp=0, attack=10, defense=0)   # TODO 3: your 10 points
        self.goal = 'BASE'
        self.tick = 0
    def decide(self, view):
        self.tick = view.tick
        # TODO 4: your rules, the most important first
        def find_and_attack(view):
            targets = view.enemies_in_range()
            lowest_target = None
            if targets:
                lowest_target = targets[0]
                for target in targets:
                    if lowest_target.hp > target.hp:
                        lowest_target = target
            return lowest_target
        def send_message(me, enemy):
            my_name = me.name.replace(' ','_')
            self.say(f'{my_name} {enemy.name} {enemy.max_hp} {enemy.hp} {enemy.x} {enemy.y}')
        if view.tick > 10:
            self.goal = 'SCOUT'
        if self.goal == 'BASE':
            target = find_and_attack(view)
            if target:
                
                if view.me.ability_ready:
                    return Use(self.ability)
                return Attack(target)
            return Wait()
        elif self.goal == 'SCOUT':
            target = find_and_attack(view)
            if target:
                send_message(self,target)
                if view.me.ability_ready:
                    return Use(self.ability)
                return Attack(target)
            return Move(random.choice(["N", "E", "S", "W"]))
        return Move(random.choice(["N", "E", "S", "W"]))

if __name__ == "__main__":                      # in Thonny: a practice battle in your browser
    from arena import practice
    practice(MyWarrior)
# staying at base         if self.goal == 'BASE':
#             find_and_attack(view)