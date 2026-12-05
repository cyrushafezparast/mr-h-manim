"""Checks for every number and equation in plan.md (this folder).

Run: .venv\\Scripts\\python.exe videos\\particles_in_boxes\\verify.py
Brute force (itertools) against the formula W = n! / prod(n_s!), with sympy for exact factorials.
"""
from itertools import permutations, product
from math import factorial, prod

import sympy as sp


def cut(ordering, widths):
    """The box-filling rule: first n_1 of the line go to box 1, next n_2 to box 2, ..."""
    boxes, i = [], 0
    for w in widths:
        boxes.append(frozenset(ordering[i:i + w]))
        i += w
    return tuple(boxes)


def ways_by_brute_force(n, widths):
    """W counted directly: maps particle -> box with the right number in each box."""
    count = 0
    for assignment in product(range(len(widths)), repeat=n):
        if all(assignment.count(s) == w for s, w in enumerate(widths)):
            count += 1
    return count


def formula(n, widths):
    return factorial(n) // prod(factorial(w) for w in widths)


def group(widths, letters):
    """All orderings, grouped by the way they produce."""
    groups = {}
    for o in permutations(letters):
        groups.setdefault(cut(o, widths), []).append("".join(o))
    return groups


def shuffle_patterns(widths):
    """Column labels of the rectangle: one permutation per box (by position, not by name)."""
    return list(product(*(list(permutations(range(w))) for w in widths)))


def rectangle(widths, letters):
    """Row = a way (in alphabetical order inside each box), column = a shuffle pattern."""
    ways = sorted(group(widths, letters), key=lambda b: [sorted(x) for x in b])
    rows = []
    for way in ways:
        canon = [sorted(box) for box in way]
        row = []
        for pattern in shuffle_patterns(widths):
            row.append("".join(ch for box, perm in zip(canon, pattern) for ch in (box[k] for k in perm)))
        rows.append(row)
    return ways, rows


def check_example(letters, widths):
    n = len(letters)
    groups = group(widths, letters)
    sizes = {len(v) for v in groups.values()}
    deg = prod(factorial(w) for w in widths)
    W = len(groups)
    assert sizes == {deg}, (sizes, deg)                      # every way counted the same number of times
    assert W == formula(n, widths) == ways_by_brute_force(n, widths)
    assert factorial(n) == W * deg                           # n! = W x prod n_s!
    ways, rows = rectangle(widths, letters)
    cells = [c for r in rows for c in r]
    assert sorted(cells) == sorted("".join(p) for p in permutations(letters))  # rectangle uses each ordering once
    for way, row in zip(ways, rows):
        assert all(cut(c, widths) == way for c in row)        # each row produces its own way
    print(f"\n== n = {n}, widths {widths}")
    print(f"  orderings n! = {factorial(n)}, each way counted {deg} times, W = {factorial(n)}/{deg} = {W}")
    print(f"  extra copies n! - W = {factorial(n) - W}")
    print("  orderings (lexicographic):", " ".join("".join(p) for p in permutations(letters)))
    for way, row in zip(ways, rows):
        label = " | ".join("{" + ",".join(sorted(b)) + "}" for b in way)
        print(f"  {label:<14} <- {' '.join(row)}")


# Clip 1-3: three particles, box 1 holds 2, box 2 holds 1.
check_example("ABC", (2, 1))
# Slot-filling count shown in clip 2: 3 x 2 x 1.
assert 3 * 2 * 1 == factorial(3) == 6

# Clip 4: four particles, two boxes of two. Boxes are distinct: {A,B}|{C,D} != {C,D}|{A,B}.
check_example("ABCD", (2, 2))
g = group((2, 2), "ABCD")
assert (frozenset("AB"), frozenset("CD")) in g and (frozenset("CD"), frozenset("AB")) in g

# Clip 1 hook: 20 particles, 10 in each box.
W20 = sp.factorial(20) / (sp.factorial(10) ** 2)
assert W20 == sp.binomial(20, 10) == 184756
print(f"\n== hook: n = 20, widths (10, 10): W = {W20}, 20! = {sp.factorial(20)}")

# Clip 5: the general formula, against brute force for every case with n <= 6, N <= 4,
# empty boxes included (0! = 1), and the degeneracy is the same for every way.
checked = 0
for N in range(1, 5):
    for n in range(0, 7):
        for widths in product(range(n + 1), repeat=N):
            if sum(widths) != n:
                continue
            letters = "ABCDEF"[:n]
            assert ways_by_brute_force(n, widths) == formula(n, widths)
            sizes = {len(v) for v in group(widths, letters).values()}
            assert sizes == {prod(factorial(w) for w in widths)}
            checked += 1
assert sp.factorial(0) == 1 and sp.factorial(1) == 1
print(f"\n== general: W = n!/prod(n_s!) and uniform degeneracy hold in all {checked} cases (n <= 6, N <= 4)")

# Symbolic statement shown on screen: W = n! prod_{s=1}^{N} 1/n_s!  (N = 3 instance)
n1, n2, n3 = sp.symbols("n_1 n_2 n_3", integer=True, nonnegative=True)
lhs = sp.factorial(n1 + n2 + n3) * sp.Mul(*[1 / sp.factorial(k) for k in (n1, n2, n3)])
assert sp.simplify(lhs.subs({n1: 2, n2: 1, n3: 0}) - 3) == 0
assert sp.simplify(lhs.subs({n1: 2, n2: 2, n3: 0}) - 6) == 0
print("\nAll checks passed.")
