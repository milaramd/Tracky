"""More front bumpers: front-csl, front-gtr, front-street, front-german. python3 -P tools/kit/body_fronts.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_front as BF; from body_front import PL, shell, arch_domain, arch_return, opening, hole, ribbon, strip, plate_and_holder, dens; from shapely.affinity import rotate
C = 'bumper-front__cover'; GR = 'bumper-front__lower-grille'; REP = ['bumper-front', 'fog-l', 'fog-r']
def solid(part, node, mat, u, q, rad, cells, both=False, caps=True):
    """closed or inside-open section (nu, k, 2) of (offset, z) swept along the bumper's plan, ends capped; both: also the mirrored one"""
    S = sweep(PL, u, q, rad, cells); m = len(u) // 2; n = PL.n(u[m]); j = np.argmax(S.P[m, :, :2] @ n); S.sg *= np.sign(S.nrm(np.array([[m / D, np.clip(j / D, .2, S.nv - .2)]]))[0, :2] @ n)
    g = np.stack(np.meshgrid(np.arange(S.nu + 1.), np.arange(S.nv + 1.), indexing='ij'), -1).reshape(-1, 2); V, _, F = gridmesh(S.at(g).reshape(S.nu + 1, S.nv + 1, 3)); add = part.both if both else part.add; add(node, mat, V, S.nrm(g), F)
    for i in (0, S.nu) if caps else ():
        t = Part(); c = S.at(np.stack([np.full(S.nv + 1, float(i)), np.arange(S.nv + 1.)], 1)); d = PL.f(u[-1 if i else 0], 1); fill(t, node, mat, c, np.r_[d, 0] * (1 if i else -1))
        for L in t.m.values(): add(node, mat, *L[0][:3])
    return S
def comb(V, N, F):
    """turns the diagonals of a mesh along its creases: smoother shade from the same number of triangles"""
    for _ in range(5):
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); o = np.concatenate([F[:, 2], F[:, 0], F[:, 1]]); key = e.min(1) * len(V) + e.max(1); s = np.argsort(key, kind='stable'); d = np.flatnonzero(key[s][1:] == key[s][:-1]); i, j = s[d], s[d + 1]; (a, b), c, g = e[i].T, o[i], o[j]
        gain = np.linalg.norm(N[a] - N[b], axis=1) - np.linalg.norm(N[c] - N[g], axis=1); x, y = [(np.cross(V[g] - V[c], V[q] - V[c]) * (N[a] + N[b])).sum(1) for q in (a, b)]; ok = np.flatnonzero((gain > .004) & (x * y < 0) & (np.minimum(abs(x), abs(y)) > .25 * (abs(x) + abs(y)))); F = F.copy(); used = set()
        for k in ok[np.argsort(-gain[ok])]:
            t = {i[k] % len(F), j[k] % len(F)}
            if not t & used: used |= t; F[i[k] % len(F)], F[j[k] % len(F)] = (c[k], g[k], a[k]), (c[k], g[k], b[k])
        if not used: break
    return V, N, F
def leaning(u0, z0, slope):
    """shift of the mesh columns so that they run along a crease that leans outwards: no steps in its shade"""
    return lambda u, z: np.sign(u) * slope * (z - z0) * (1 - ss(.345, .495, z)) * np.exp(-((np.abs(u) - u0) / .12) ** 2)
def cover(p, Lc, rad, cells, U, bump, holes, low, lean=lambda u, z: 0 * z):
    """shell with holes [(loop, hole options)]; low = rows at the bottom that no hole may use. Returns the surface and place(points, depth) for grilles"""
    Q, rad = BF.shell_profile(Lc, rad, U); q = fillets(Q, rad, cells); z = q[..., 1]; u = U[:, None] + lean(U[:, None], z); c, n = PL(u), PL.n(u); P = c + n * q[..., :1]; P = P + n * bump(P[..., 0], z, u)[..., None]; S = Surface(np.concatenate([P, z[..., None]], -1)); S.sg = np.sign(-S.nrm(np.array([[S.nu / 2, S.nv / 2]]))[0, 1])
    dom, r, l = arch_domain(S); rows = (6, S.nv - low); V, N, F, B = trimmed(S, dom, [opening(S, h, rows, 0) for h, _ in holes]); p.add(C, 'paint', *comb(V, N, F)); arch_return(p, C, S, r, l)
    for b, (_, o) in zip(B[1:], holes): hole(p, S, b, **{'cap': 'flat', **o})
    def place(q, off): i = opening(S, q, rows, 0); return S.at(i) + np.array([0, off, 0]), S.nrm(i)
    return S, rows, place
def wire(p, place, loop, off, pitch, w, mat='mesh', square=False, ang=38.):
    """mesh behind an opening: diamonds, or upright squares"""
    P = Polygon(loop).buffer(-.003); R2 = np.array([[1, 1], [-1, 1]]) / 2 ** .5
    if square: bars(p, GR, mat, lambda q: place(q @ R2.T, off), rotate(P, 45, origin=(0, 0)), pitch=pitch, w=w, ang=45.)
    else: bars(p, GR, mat, lambda q: place(q, off), P, pitch=pitch, w=w, ang=ang)
def fin(p, mat, P, e, depth):
    """bar with a rounded front edge along P, half thickness e"""
    b = np.array([0, 1, 0]); G = np.stack([P + b * depth + e, P + b * .004 + e, P, P + b * .004 - e, P + b * depth - e], 1); V, N, F = gridmesh(G); N *= np.sign((N.reshape(G.shape)[:, 2] @ -b).sum()); p.add(GR, mat, V, N, F)
def circle(x, z, r, n=36): t = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.stack([x + r * np.cos(t), z + r * np.sin(t)], 1)
def corner(a, b, r):
    """distance inside the quadrant a > 0, b > 0 with a rounded corner"""
    return np.where((a < r) & (b < r), r - np.hypot(r - a, r - b), np.minimum(a, b))

def csl():
    p = Part(); U = spaced(-1.075, 1.075, 132, dens((.54, .10, 1.7), (.80, .12, .5))); hc = (.560, .316)
    def Lc(u, x):   # the lower corner is the M3's: the splitters fit both
        side = ss(.70, .84, x); mid = 1 - ss(.36, .46, x); zL = .158 - .004 * mid + .012 * side; dL = .020 - .004 * mid - .034 * side
        return [(.0015 - .001 * side, .4745), (-.0005 - .001 * side, .440), (-.006 - .004 * side, .330), (-.002 - .006 * side, .232 + .010 * (1 - mid)), (dL, zL + .013), (dL - .003, zL), (dL - .06, zL + .004)]
    def bump(x, z, u):
        a = np.abs(x); q = corner(a - .418 - (z - .225) * .42, .402 - z, .070); rec = -.0125 * ss(-.006, .020, q) * (1 - .55 * ss(.02, .13, q)) * (1 - ss(.60, .79, a)) * ss(.226, .270, z)
        return rec - .013 * (1 - ss(.038, .095, np.hypot(x - hc[0], z - hc[1])))
    mouth = rounded([(-.440, .372), (.440, .372), (.350, .200), (-.350, .200)], [.028, .028, .042, .042], .012); duct = circle(*hc, .0485)
    S, rows, place = cover(p, Lc, [.007, .014, .10, .5, .05, .007, .007], [3, 4, 2, 2, 2, 2, 12, 2, 8, 3, 3, 2, 1, 2, 2], U, bump, [(mouth, dict(depth=.075, r=.011, lip=.020)), (duct, dict(depth=.085, r=.008, lip=.020))], 4, leaning(.46, .225, .43))
    wire(p, place, mouth, .026, .0185, .0014); wire(p, place, circle(*hc, .043), .034, .0135, .0011, square=True)
    for s in (1, -1): x = np.linspace(.50, .826, 40); ribbon(p, C, S, opening(S, np.stack([s * x, .4700 + 0 * x], 1), (4, S.nv - 4), 0), w=.0022, closed=False)
    plate_and_holder(p, -2.1455, .4155, depth=.034); ribbon(p, C, S, opening(S, circle(-.468, .424, .024, 28), rows, 0))
    p.write('front-csl', 'front', 'M3 CSL style front bumper', REP, 'One round intake, no fog lamps; made for the carbon corner splitters'); return p
def gtr():
    p = Part(); U = spaced(-1.075, 1.075, 132, dens((.418, .014, 5), (.60, .16, .5), (.80, .12, .5)))
    def Lc(u, x):
        side = ss(.70, .84, x); st = ss(.408, .421, x); zL = .171 - .013 * st + .008 * side; d = .036 + .008 * st - .018 * side; zt = .238 + .004 * st + .006 * side
        return [(.0085 - .003 * side, .4800), (.0080 - .003 * side, .4530), (-.0015 - .002 * side, .4440), (-.0060 - .004 * side, .330), (-.0040 - .006 * side, zt + .010), (d - .003, zt), (d, zL + .004), (d - .006, zL), (d - .075, zL + .003)]
    def bump(x, z, u): a = np.abs(x); q = corner(a - .436 - (z - .25) * .24, .428 - z, .040); return -.0125 * ss(-.006, .022, q) * (1 - .6 * ss(.10, .30, q)) * (1 - ss(.73, .82, a)) * ss(.246, .285, z)
    mouth = rounded([(-.412, .404), (0, .410), (.412, .404), (.384, .255), (-.384, .255)], [.036, 0, .036, .090, .090], .012); duct = rounded([(.722, .392), (.722, .288), (.505, .284), (.478, .388)], [.048, .048, .034, .030], .0085)
    S, rows, place = cover(p, Lc, [.007, .010, .006, .012, .6, .018, .008, .005, .006], [3, 3, 1, 2, 1, 2, 1, 2, 13, 1, 7, 4, 1, 2, 3, 2, 1, 2, 2], U, bump, [(mouth, dict(depth=.080, r=.012, lip=.024)), (duct, dict(depth=.085, r=.009, lip=.018)), (mirror(duct), dict(depth=.085, r=.009, lip=.018))], 11, leaning(.47, .25, .25))
    wire(p, place, mouth, .030, .0150, .0010, 'steelbolt', True)
    for L in (duct, mirror(duct)): wire(p, place, L, .018, .0130, .0010, 'steelbolt', True)
    c, n = place(np.array([[.612, .338]]), .034); p.both('bumper-front__ducts', 'trim', *lathe([(.030, .05), (.031, .012), (.036, .001), (.039, .0), (.041, .004), (.041, .05)], c[0], (0, 1, 0), n=30))      # hose funnel to the brake
    for s in (1, -1): z = np.linspace(.505, .4545, 10); ribbon(p, C, S, opening(S, np.stack([np.full(10, s * .336), z], 1), (1, S.nv - 11), 0), w=.0016, closed=False)
    t = np.linspace(0, 1, 13); z = .431 - .108 * t; y0 = place(np.array([[-.352, .431]]), 0)[0][0, 1]; y = y0 + .004 - .024 * np.sin(np.pi * np.minimum(t * .62, 1)); T = np.stack([np.stack([np.full(13, -.352 + a), y + b, z], 1) for a, b in ((-.019, 0), (-.019, -.003), (.019, -.003), (.019, 0), (-.019, 0))], 1)   # tow strap
    for k, m in enumerate(([-1, 0, 0], [0, -1, .2], [1, 0, 0], [0, 1, 0])): V, _, F = gridmesh(T[:, k:k + 2]); p.add('bumper-front__tow-strap', 'red', V, np.tile(unit(np.array(m, float)), (len(V), 1)), F)
    p.add('bumper-front__tow-strap', 'red', T[-1, :4], np.tile([0, 0, -1.], (4, 1)), [[0, 1, 2], [0, 2, 3]])
    plate_and_holder(p, -2.1535, .4300, depth=.030, wz=.0585); p.write('front-gtr', 'front', 'M3 GTR style front bumper', REP, 'Meshed brake ducts instead of fog lamps, red tow strap; track look', facts='front-street'); return p
def street():
    p = Part(); U = spaced(-1.075, 1.075, 120, dens((.62, .10, 1.0), (.79, .09, 1.3)))
    def Lc(u, x):
        side = ss(.70, .84, x); zL = .146 + .006 * side; dL = .032 - .030 * side
        return [(.0010 - .001 * side, .470), (.0065 - .003 * side, .4080), (-.0060 - .004 * side, .330), (-.0080 - .004 * side, .245), (dL, zL + .020), (dL - .001, zL), (dL - .06, zL + .003)]
    mouth = rounded([(-.505, .352), (.505, .352), (.598, .200), (-.598, .200)], [.026, .026, .034, .034], .012); slit = rounded([(.704, .378), (.732, .362), (.732, .222), (.682, .222)], [.010, .010, .012, .012], .0075)
    S, rows, place = cover(p, Lc, [.007, .30, .008, .35, .09, .010, .006], [4, 4, 4, 2, 3, 3, 5, 2, 4, 4, 5, 2, 2, 2, 2], U, lambda x, z, u: 0 * z, [(mouth, dict(depth=.080, r=.008, lip=.018)), (slit, dict(depth=.060, r=.006, lip=.014)), (mirror(slit), dict(depth=.060, r=.006, lip=.014))], 6)
    wire(p, place, mouth, .032, .0215, .0014, ang=30.)
    for x in (-.300, .300):   # fins in the mouth
        z = np.linspace(.203, .349, 9); fin(p, 'lip', place(np.stack([x + (z - .356) * -.18 * np.sign(x), z], 1), .003)[0], np.array([.0055, 0, 0]), .055)
    u = spaced(-.978, .978, 104, dens((.80, .16, 1.2))); a = np.abs(u); x = np.abs(PL(u)[:, 0]); side = ss(.70, .84, x); up = ss(.76, .95, a); z = .1455 + .006 * side; d = .032 - .030 * side; o = d + .044 - .016 * up; h = .003 + .050 * up; Z = np.zeros_like(u)
    solid(p, 'bumper-front__splitter', 'lip', u, np.stack([np.stack([d - .09 + Z, z], 1), np.stack([o - .005, z], 1), np.stack([o - .004, z + h], 1), np.stack([o, z + h], 1), np.stack([o + .001, z - .007], 1), np.stack([d - .09 + Z, z - .007], 1)], 1), [.010, .0015, .0015, .003], [2, 3, 3, 1, 1, 1, 4, 2, 2])
    plate_and_holder(p, -2.1455, .4200, depth=.034); ribbon(p, C, S, opening(S, circle(-.440, .432, .022, 28), rows, 0))
    p.write('front-street', 'front', 'Street kit front bumper', REP, 'Deep one-piece bumper with its own splitter; pairs with the street rear bumper'); return p
def german():
    p = Part(); U = spaced(-1.075, 1.075, 100, dens((.38, .03, 1.2), (.62, .08, .9), (.80, .12, .5)))
    def Lc(u, x): side = ss(.70, .84, x); return [(-.0010, .455), (-.0035 - .004 * side, .345), (-.0050 - .005 * side, .300), (.0150 - .031 * side, .222), (.0120 - .033 * side, .174), (-.045 - .020 * side, .170)]
    lamp = rounded([(.379, .4160), (.627, .4160), (.627, .3440), (.379, .3440)], .025, .008); mid = rounded([(-.352, .284), (.352, .284), (.338, .236), (-.338, .236)], .010, .011); wing = rounded([(.377, .284), (.606, .274), (.592, .246), (.363, .236)], [.008, .012, .012, .008], .008); o = dict(depth=.060, r=.006, lip=.014)
    S, rows, place = cover(p, Lc, [.007, .8, .35, .06, .05, .022], [3, 4, 3, 1, 8, 1, 4, 3, 7, 3, 3, 4, 2], U, lambda x, z, u: 0 * x, [(mid, o), (wing, o), (mirror(wing), o), (lamp, dict(depth=.020, r=.005, lip=.012, cap=False)), (mirror(lamp), dict(depth=.020, r=.005, lip=.012, cap=False))], 6)
    wire(p, place, mid, .018, .0165, .0012)
    for s in (1, -1): x = np.linspace(.366, .600, 16); fin(p, 'chrome', place(np.stack([s * x, .2602 + 0 * x], 1), .010)[0], np.array([0, 0, .0026]), .030)
    strip(p, 'bumper-front__moulding', shell(Lc, None, [.007, .8, .35, .06, .05, .022], [1] * 13, U)[1], U, mat='paint'); plate_and_holder(p, -2.1445, .4105)
    p.write('front-german', 'front', '2000s German style front bumper', ['bumper-front'], 'Smooth one-piece look in body colour; keeps the original fog lamps', facts='front-street'); return p
ALL = {'front-german': german, 'front-csl': csl, 'front-gtr': gtr, 'front-street': street}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
