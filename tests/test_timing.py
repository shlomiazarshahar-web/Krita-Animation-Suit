"""Checks the timing calculation of On 2s / 3s. Needs no Krita: python tests/test_timing.py"""
import ast
import os
import random

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "animator_tools", "holds.py")
tree = ast.parse(open(path).read())
wanted = [node for node in tree.body
          if isinstance(node, ast.FunctionDef) and node.name in ("new_times", "moves", "_spread", "_follow")]
scope = {}
exec(compile(ast.Module(wanted, []), path, "exec"), scope)
new_times, moves, follow = scope["new_times"], scope["moves"], scope["_follow"]

assert new_times([0, 1, 2, 3], {0, 1, 2, 3}, set(), 2) == [0, 2, 4, 6]
assert new_times([0, 1, 5, 9], {1}, set(), 2) == [0, 1, 3, 7]
assert new_times([0, 2, 8, 9], {0, 2, 8}, {2}, 3) == [0, 3, 9, 12]
assert len(moves(list(range(100)), list(range(0, 200, 2)))) == 7

random.seed(1)
for _ in range(20000):
    old = [0]
    for _ in range(random.randrange(30)):
        old.append(old[-1] + random.choice((1, 1, 2, 3, 12)))
    chosen = {time for time in old if random.random() < 0.7}
    blank = {time for time in chosen if random.random() < 0.2}
    new = new_times(old, chosen, blank, random.randint(1, 4))
    place = {time: name for name, time in enumerate(old)}
    for times, offset in moves(old, new):
        taken = {time: place.pop(time) for time in times}
        for time, name in taken.items():
            assert time + offset not in place and time + offset > 0
            place[time + offset] = name
    assert [place[time] for time in new] == list(range(len(old)))
    for i, time in enumerate(old):
        assert follow(old, new, time) == new[i]
        assert follow([0, 8], [0, 2], 6) == 1
print("OK")
