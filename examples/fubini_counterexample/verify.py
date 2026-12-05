"""Checks for every piece of maths in plan.md (this folder).

Run: .venv\\Scripts\\python.exe examples\\fubini_counterexample\\verify.py   (about 5 s)

Symbolic checks use sympy; every region integral is also checked numerically with scipy.
Note: sympy's own integrate() on the square/strip regions returns tangled atan forms with
branch problems, and simplify() on them hangs, so region integrals are built from the
verified antiderivatives instead (rect() below).
"""

import numpy as np
import sympy as sp
from scipy import integrate

x, y, e, d, t, lam, r, th, a, c = sp.symbols("x y epsilon delta t lambda r theta a c", positive=True)
f = (x**2 - y**2) / (x**2 + y**2) ** 2
f_num = sp.lambdify((x, y), f, "numpy")
PI4 = sp.pi / 4


def same(p, q):
    return sp.simplify(p - q) == 0


def num_rect(x0, x1, y0, y1):
    """Numeric integral of f over [x0,x1] x [y0,y1] (proper: rectangle avoids the origin)."""
    val, _ = integrate.dblquad(lambda yy, xx: f_num(xx, yy), x0, x1, y0, y1, epsabs=1e-11, epsrel=1e-11)
    return val


# 1. Antiderivatives (doc milestones 1 and 3) and the outer antiderivative used below
assert same(sp.diff(-x / (x**2 + y**2), x), f)
assert same(sp.diff(y / (x**2 + y**2), y), f)
assert same(sp.diff(sp.atan(y / c), y), c / (c**2 + y**2))


def rect(x0, x1, y0, y1):
    """Exact integral of f over [x0,x1] x [y0,y1], 0 < x0, from the antiderivatives above:
    inner dx gives x0/(x0^2+y^2) - x1/(x1^2+y^2); outer dy gives atan(y/x0) - atan(y/x1)."""
    x0, x1, y0, y1 = map(sp.S, (x0, x1, y0, y1))   # keep 1/1 exact (Python would make it 1.0)
    return (sp.atan(y1 / x0) - sp.atan(y0 / x0)) - (sp.atan(y1 / x1) - sp.atan(y0 / x1))


# 2. Antisymmetry, homogeneity of degree -2, polar form
assert same(f.subs({x: y, y: x}, simultaneous=True), -f)
assert same(f.subs({x: lam * x, y: lam * y}, simultaneous=True), f / lam**2)
assert same(sp.trigsimp(f.subs({x: r * sp.cos(th), y: r * sp.sin(th)}, simultaneous=True)), sp.cos(2 * th) / r**2)

# 3. The two iterated integrals (doc milestones 2 and 3)
assert same(sp.integrate(sp.integrate(f, (x, 0, 1)), (y, 0, 1)), -PI4)
assert same(sp.integrate(sp.integrate(f, (y, 0, 1)), (x, 0, 1)), PI4)

# 4. Cut-off integral I(eps, delta) over [eps,1] x [delta,1] (doc milestone 4)
I_doc = sp.atan(1 / e) - sp.atan(d / e) - PI4 + sp.atan(d)
assert same(sp.integrate(f, (x, e, 1)), e / (e**2 + y**2) - 1 / (1 + y**2))
assert same(rect(e, 1, d, 1), I_doc)
for ev, dv in [(0.05, 0.3), (0.3, 0.05), (0.2, 0.2), (0.01, 0.7)]:
    assert abs(float(I_doc.subs({e: ev, d: dv})) - num_rect(ev, 1, dv, 1)) < 1e-8, (ev, dv)

# 5. Identity atan(1/a) + atan(a) = pi/2 for a > 0: derivative 0 on (0, oo), value pi/2 at a = 1.
assert same(sp.diff(sp.atan(1 / a) + sp.atan(a), a), 0)
assert same((sp.atan(1 / a) + sp.atan(a)).subs(a, 1), sp.pi / 2)
I_reg = sp.pi / 2 - sp.atan(e) - sp.atan(d / e) - PI4 + sp.atan(d)   # = I_doc, no 1/eps term

# 6. The three limits in the doc, and the general direction delta = t * eps
assert same(sp.limit(sp.limit(I_reg, e, 0, "+"), d, 0, "+"), -PI4)   # eps first: hugs y-axis
assert same(sp.limit(sp.limit(I_reg, d, 0, "+"), e, 0, "+"), PI4)    # delta first: hugs x-axis
assert same(I_reg.subs(d, e), 0)                                     # diagonal: I(eps, eps) = 0 exactly
assert same(sp.limit(I_reg.subs(d, t * e), e, 0, "+"), PI4 - sp.atan(t))
# t = delta/eps = tan(phi), phi = angle of the corner (eps, delta) from the x-axis,
# so along any ray the limit is pi/4 - phi: phi -> pi/2 gives -pi/4, phi -> 0 gives +pi/4.

# 7. Decomposition. For eps < delta: [eps,1]x[delta,1] = square [delta,1]^2 + strip [eps,delta]x[delta,1].
#    The square integrates to 0 (antisymmetry; exactly, via the identity in 5).
assert same(rect(a, 1, a, 1), sp.atan(1 / a) + sp.atan(a) - sp.pi / 2)   # = 0 by 5
for mv in [0.05, 0.3, 0.7]:
    assert abs(num_rect(mv, 1, mv, 1)) < 1e-8
for ev, dv in [(0.05, 0.3), (0.001, 0.4), (0.1, 0.11)]:      # strip along the y-axis carries all of I
    assert abs(float(I_doc.subs({e: ev, d: dv})) - num_rect(ev, dv, dv, 1)) < 1e-8
for ev, dv in [(0.3, 0.05), (0.4, 0.001)]:                   # delta < eps: strip [eps,1]x[delta,eps] along x-axis
    assert abs(float(I_doc.subs({e: ev, d: dv})) - num_rect(ev, 1, dv, ev)) < 1e-8
# Each strip lies in a single sign lobe: f <= 0 where y >= x, f >= 0 where y <= x.
gx, gy = np.meshgrid(np.linspace(0.001, 0.3, 200), np.linspace(0.3, 1, 200))
assert f_num(gx, gy).max() <= 0                 # strip [0,0.3] x [0.3,1]
assert f_num(gy, gx).min() >= 0                 # its mirror image

# 8. After eps -> 0 the y-axis strip is [0,delta] x [delta,1]; it gets thinner but its integral -> -pi/4
S = sp.integrate(sp.integrate(f, (x, 0, d)), (y, d, 1))
assert same(S, PI4 - sp.atan(1 / d))
assert same(sp.limit(PI4 - (sp.pi / 2 - sp.atan(d)), d, 0, "+"), -PI4)    # S via identity in 5
for dv in [0.5, 0.2, 0.05]:
    assert abs(float(S.subs(d, dv)) - num_rect(1e-12, dv, dv, 1)) < 1e-6
# Scale invariance: zooming by 1/delta maps the strip to [0,1] x [1, 1/delta] with the same integral;
# as delta -> 0 that becomes the infinite strip [0,1] x [1, oo), whose integral is -pi/4.
assert same(sp.integrate(sp.integrate(f, (x, 0, 1)), (y, 1, 1 / d)), S)
assert same(sp.integrate(sp.integrate(f, (x, 0, 1)), (y, 1, sp.oo)), -PI4)

# Numbers the scenes will display
print(f"pi/4 = {np.pi / 4:.4f}")
print("I(eps, delta) at sample corners:")
for ev, dv in [(0.35, 0.35), (0.0, 0.35), (0.35, 0.0), (1e-4, 0.0), (0.0, 1e-4)]:
    val = np.arctan2(1, ev) - np.arctan2(dv, ev) - np.pi / 4 + np.arctan(dv)
    print(f"  eps={ev:<6} delta={dv:<6} I={val:+.4f}")
print("strip integral S(delta) = pi/4 - atan(1/delta):")
for dv in [0.5, 0.2, 0.1, 0.05, 0.01]:
    print(f"  delta={dv:<5} S={np.pi / 4 - np.arctan(1 / dv):+.4f}")
print("ALL CHECKS PASSED")
