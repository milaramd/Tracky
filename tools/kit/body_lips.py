"""Front lips and canards: lip-csl-splitters, lip-m-tech, lip-race, lip-street, lip-schnitzer, canards-single, canards-double (build body_fronts.py first). python3 -P tools/kit/body_lips.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_ray as RAY; from body_fronts import PL, solid, spaced, dens
from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
def skin(id):
    """offset(u, z) of the painted cover of a bumper (None = the car's own) from the plan curve"""
    T = np.concatenate([P[F] for n, m, P, F, _ in (RAY.loadkit(id)[0] if id else [(n, m, P, F, 0) for (n, m), (P, F, _) in car().items()]) if n == 'bumper-front__cover' and m == 'paint']); sc = rs.EmbreeScene(); TriangleMesh(sc, T.astype(np.float32))
    def f(u, z): u, z = np.broadcast_arrays(np.abs(np.asarray(u, float)), np.asarray(z, float)); c, n = PL(u.ravel()), PL.n(u.ravel()); h = sc.run(np.c_[c + n * .3, z.ravel()].astype(np.float32), np.c_[-n, 0 * z.ravel()].astype(np.float32), query='DISTANCE').astype(float); d = .3 - h; d[(d < -.10) | (h > 1)] = np.nan; return d.reshape(u.shape)
    return f
def smooth(u, v, w=11): k = np.isfinite(v); v = np.interp(u, u[k], v[k]); h = np.hanning(w + 2)[1:-1]; return np.convolve(np.pad(v, w // 2, mode='edge'), h / h.sum(), 'valid')
def sec(*pts): return np.stack([np.stack(np.broadcast_arrays(*[np.asarray(v, float) for v in p]), 1) for p in pts], 1)
X = lambda u: np.abs(PL(u)[:, 0]); LIP = 'bumper-front__splitter'

def csl():
    p = Part(); u = spaced(.352, .800, 40, lambda t: 1 + 1.2 * np.exp(-((t - .352) / .05) ** 2)); x = X(u); t = (u - u[0]) / np.ptp(u); f = skin('front-m3'); g = skin('front-csl'); zb = .1475 + .012 * ss(.70, .84, x); zt = zb + .018 + .052 * ss(0, .20, t); sk = lambda z: smooth(u, np.fmax(f(u, z), g(u, z)), 21); top = sk(zt); zm = zt - .50 * (zt - zb); low = np.maximum(sk(zb + .016), sk(zb + .024)); o = np.maximum(.056 - .024 * ss(.35, 1, t) - .034 * ss(.70, .84, x), low + .015); m = np.maximum(top + .35 * (o - top), sk(zm) + .006)
    q = sec((top - .012, zt), (top + .0035, zt), (m, zm), (o, zb + .007), (o, zb), (o - .050, zb), (o - .060, zb + .013)); solid(p, LIP, 'carbon', u, q, [.0025, .03, .003, .003, .004], [1, 2, 4, 4, 4, 2, 1, 2, 4, 1, 1], both=True)
    p.write('lip-csl-splitters', 'lip', 'M3 CSL style corner splitters', [], 'Two carbon flaps for the lower corners of the CSL or M3 style bumper', needs=['front-csl', 'front-m3'], facts='lip-race'); return p
def mtech():
    p = Part(); u = spaced(-.980, .980, 116, dens((.462, .05, 2.2), (.80, .15, .5))); x = X(u); foot = ss(.405, .468, x); side = ss(.70, .84, x); e = np.clip((.980 - np.abs(u)) / .10, .0, 1); k = np.sqrt(1 - (1 - e) ** 2); zL = .200 - .032 * foot + .014 * side; d = .015 + .011 * foot - .034 * side; o = d + .008 + (.034 + .008 * foot) * k
    q = sec((d - .055, zL + .001), (d - .004, zL - .001), (d + .0035, zL + .004), (d + .0035, zL + .020), (d + .0065, zL + .020), (d + .009, zL + .004), (o, zL - .008), (o, zL - .013), (d - .055, zL - .006)); solid(p, LIP, 'carbon', u, q, [.003, .002, .0012, .0012, .012, .0025, .0025], [1, 1, 1, 1, 1, 1, 1, 1, 3, 3, 1, 2, 1, 2, 2])
    p.write('lip-m-tech', 'lip', 'M-Tech style carbon lip', [], 'One piece, follows the stepped lower edge of the M-Tech bumper', needs='front-m-tech', facts='front-lip'); return p
def rod(p, a, b, r=.0042):
    """turnbuckle between two points: rod, hexagon sleeve, two eyes"""
    L = np.linalg.norm(b - a); ax = unit(b - a); p.both('bumper-front__rods', 'steelbolt', *lathe([(r, L), (r, 0)][::-1], a, ax, n=10)); p.both('bumper-front__rods', 'lip', *lathe([(0, .30 * L), (.0075, .30 * L), (.0075, .30 * L), (.0075, .46 * L), (.0075, .46 * L), (0, .46 * L)], a, ax, n=6))
    for c in (a, b): p.both('bumper-front__rods', 'steelbolt', *lathe([(0, -.0085), (.0085, -.0085), (.0085, -.0085), (.0085, .0085), (.0085, .0085), (0, .0085)], c, (1, 0, 0), n=14))
def plate3(part, node, mat, o, a, b, n, t):
    """flat box: corner o, edge vectors a and b, thickness t along n"""
    o, a, b, n = (np.asarray(v, float) for v in (o, a, b, n))
    for c, u_, v_, m in ((o + n * t, a, b, n), (o, a, b, -n), (o, a, n * t, -unit(b)), (o + b, a, n * t, unit(b)), (o, b, n * t, -unit(a)), (o + a, b, n * t, unit(a))): part.both(node, mat, [c, c + u_, c + u_ + v_, c + v_], np.tile(m, (4, 1)), [[0, 1, 2], [0, 2, 3]])
def race():
    p = Part(); u = spaced(-.978, .978, 108, dens((.80, .16, 1.0))); a = np.abs(u); x = X(u); side = ss(.70, .84, x); k = np.sqrt(1 - (1 - np.clip((.978 - a) / .05, 0, 1)) ** 2); z = .1490; o = .096 - .052 * ss(.66, .84, x) - .006 * (1 - k); Z = 0 * u
    q = sec((-.13 + Z, z), (o, z), (o, z - .010), (-.13 + Z, z - .010)); solid(p, LIP, 'carbon', u, q, [.003, .003], [5, 2, 1, 2, 3])
    v = spaced(-.955, .955, 84, dens((.80, .16, 1.0))); s = ss(.70, .84, X(v)); d = -.047 - .022 * s; solid(p, 'bumper-front__air-dam', 'trim', v, sec((d - .004, z - .002), (d - .004, z + .054 + .016 * s), (d, z + .054 + .016 * s), (d, z - .002)), [.0015, .0015], [1, 1, 1, 1, 1])      # closes the gap under the shallower bumpers
    w = np.linspace(.800, .974, 12 * D + 1); i = (w - w[0]) / np.ptp(w); of = .096 - .052 * ss(.66, .84, X(w)) - .004; h = z + .012 + .058 * ss(0, .42, i) - .004 * i; solid(p, 'bumper-front__side-fences', 'lip', w, sec((of - .004, z - .002), (of - .004, h), (of, h), (of, z - .002)), [.0015, .0015], [2, 1, 1, 1, 2], both=True)
    um = .46; c, n = PL(um), PL.n(um); P = lambda d, z: np.r_[c + n * d, z]; A, B = P(.074, z + .022), P(.022, .4300); rod(p, A, B); N = np.r_[n, 0]; T = np.array([-n[1], n[0], 0])
    for s in (-1, 1): plate3(p, 'bumper-front__rods', 'steelbolt', A + T * (s * .0115 - .0012) + [0, 0, -.022] - N * .011, N * .022, [0, 0, .032], T, .0024); plate3(p, 'bumper-front__rods', 'steelbolt', B + T * (s * .0115 - .0012) + [0, 0, -.010] - N * .034, N * .044, [0, 0, .020], T, .0024)
    p.write('lip-race', 'lip', 'Race splitter with rods', [], 'Flat carbon board with side fences and support rods; track use only', needs=['front-m3', 'front-csl', 'front-gtr', 'front-m-tech', 'front-german']); return p
def street():
    p = Part(); u = spaced(-.955, .955, 108, dens((.80, .16, 1.2))); a = np.abs(u); f = skin(None); b = smooth(u, np.fmax(f(u, .212), f(u, .218)), 41); x = X(u); up = ss(.70, .91, a); z = .2064 - .0065 * ss(.66, .76, x); o = b + .050 - .012 * up; h = .004 + .058 * up
    q = sec((b - .09, z), (o - .006, z), (o - .0045, z + h), (o, z + h), (o + .0015, z - .008), (b - .09, z - .008)); solid(p, LIP, 'lip', u, q, [.010, .0015, .0015, .0035], [3, 3, 3, 1, 1, 1, 4, 2, 2])
    p.write('lip-street', 'lip', 'Street chin lip', [], 'Satin black, ends turned up; screws under the original bumper', needs=None, facts='front-lip'); return p
def schnitzer():
    p = Part(); u = spaced(-.966, .966, 124, dens((.42, .10, 1.2), (.80, .14, .6))); a = np.abs(u); x = X(u); f = skin(None); w = ss(.30, .50, x); side = ss(.70, .84, x)
    zt = .226 + .034 * ss(.46, .66, x); top = smooth(u, np.fmax.reduce([f(u, zt + v) for v in (-.006, 0, .006)]), 41); zb = .190 - .038 * w + .004 * side; d = np.maximum(top + .010, .010 + .014 * w - .040 * side); y = zb + .30 * (zt - zb)
    q = sec((top - .010, zt), (top + .0035, zt), (d - .004, y + .012), (d, zb + .004), (d - .003, zb), (d - .060, zb + .003)); solid(p, LIP, 'paint', u, q, [.0025, .06, .006, .004], [1, 2, 5, 4, 3, 2, 1, 2, 2])
    p.write('lip-schnitzer', 'lip', 'AC Schnitzer style front spoiler', [], 'Painted add-on for the original bumper, with the wave in the lower edge', needs=None, facts='front-lip'); return p
def canard(p, z0, z1, u0=.812, u1=.975, w=.095, th=.0035):
    """curved dive plane: rises to the rear, outer edge turned up; the root lies inside every bumper it fits"""
    n = 14; m = 7; s = np.linspace(0, 1, n * D + 1); t = np.linspace(0, 1, m * D + 1); u = u0 + (u1 - u0) * s; z = z0 + (z1 - z0) * s ** 1.55; c, nn = PL(u), PL.n(u); root = np.nanmin([skin(i)(u, z) for i in FIT], 0) - .004; reach = w * (.06 + .94 * np.minimum(s / .72, 1)) * (1 - .22 * ss(.72, 1, s)); d = root[:, None] + (reach - root)[:, None] * t; zz = z[:, None] + (.020 * ss(0, .6, s))[:, None] * ss(.55, 1, t) ** 1.4 + .010 * s[:, None] * t
    P = np.concatenate([c[:, None] + nn[:, None] * d[..., None], zz[..., None]], -1); S = Surface(P); S.sg = np.sign(S.nrm(np.array([[n / 2, 1.]]))[0, 2]); g = np.stack(np.meshgrid(np.arange(n + 1.), np.arange(m + 1.), indexing='ij'), -1).reshape(-1, 2); V, N = S.at(g), S.nrm(g); F = gridmesh(V.reshape(n + 1, m + 1, 3))[2]; p.both('bumper-front__canards', 'carbon', V, N, F); p.both('bumper-front__canards', 'carbon', V - N * th, -N, F)
    i = np.concatenate([np.stack([np.zeros(m + 1), np.arange(m + 1.)], 1), np.stack([np.arange(1., n + 1), np.full(n, float(m))], 1), np.stack([np.full(m, float(n)), np.arange(m - 1., -1, -1)], 1)]); A, M = S.at(i), S.nrm(i); T = unit(np.gradient(A, axis=0)); o = np.cross(T, M); o *= np.sign((o * (A - V.mean(0))).sum(1).mean()); G = np.stack([A, A - M * th * .5 + o * th * .45, A - M * th], 1); E, _, F = gridmesh(G); p.both('bumper-front__canards', 'carbon', E, np.stack([unit(o + M * .7), o, unit(o - M * .7)], 1).reshape(-1, 3), F)
FIT = ['front-m3', 'front-csl', 'front-gtr', 'front-m-tech', 'front-street', 'front-german']
def single(): p = Part(); canard(p, .282, .372, w=.090); p.write('canards-single', 'canards', 'Carbon canards, single', [], 'One dive plane per corner; screwed through the bumper', needs=FIT); return p
def double(): p = Part(); canard(p, .262, .338, w=.090); canard(p, .358, .430, u0=.830, w=.074); p.write('canards-double', 'canards', 'Carbon canards, double', [], 'Two dive planes per corner; screwed through the bumper, track look', needs=FIT); return p
ALL = {'lip-csl-splitters': csl, 'lip-m-tech': mtech, 'lip-race': race, 'lip-street': street, 'lip-schnitzer': schnitzer, 'canards-single': single, 'canards-double': double}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
