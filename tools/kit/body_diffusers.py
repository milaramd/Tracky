"""Diffusers (diffuser-*) and exhaust tips (exhaust-*). python3 -P tools/kit/body_diffusers.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; from body_rear import PR; from scipy.ndimage import gaussian_filter
U_ = lambda x: float(u_of_x(PR, x)); Y_ = lambda x: float(PR(U_(x))[1]); both = lambda half: half + [(-a, b) for a, b in half[::-1]]   # half outline (x, z), x > 0 first
TIPS = 'exhaust-rear__tips'; DIF = 'bumper-rear__diffuser'; SATIN = 'housing'   # satin black; not 'lip', the app gives that name the finish of a polished rim lip

# ---------- solids ----------
def slab(p, node, mat, L, o, e1, e2, th, b=.0016):
    """plate with rounded rims: loop L in the axes e1, e2 from o, thickness th"""
    L = np.asarray(L, float); L = L if Polygon(L).exterior.is_ccw else L[::-1]; e1, e2 = unit(np.array(e1, float)), unit(np.array(e2, float)); a = unit(np.cross(e1, e2)); t = unit(np.roll(L, -1, 0) - np.roll(L, 1, 0)); m = np.stack([t[:, 1], -t[:, 0]], 1); f = lambda q: q[:, :1] * e1 + q[:, 1:] * e2; G, N = [], []
    for s, c in ((-1, (np.pi / 2, 0)), (1, (0, np.pi / 2))):
        for v in c: G.append(np.array(o) + f(L - m * b * (1 - np.cos(v))) + a * s * (th / 2 - b * (1 - np.sin(v)))); N.append(f(m) * np.cos(v) + a * s * np.sin(v))
    V, _, F = gridmesh(np.stack(G, 1), True); p.add(node, mat, V, np.stack(N, 1).reshape(-1, 3), F); fill(p, node, mat, G[0], -a); fill(p, node, mat, G[-1], a)
def fin(p, mat, x, poly, r, th=.007, yaw=0., lean=0., node=DIF):
    """upright fin: poly = (outward from the bumper line, z); yaw and lean in degrees, away from the middle"""
    s = np.sign(x) or 1; y, l = np.radians(yaw) * s, np.radians(lean) * s; q = rounded(poly, r, .02, 4); z0 = q[:, 1].max(); slab(p, node, mat, q - [0, z0], (x, Y_(x), z0), (np.sin(y), np.cos(y), 0), (-np.sin(l), 0, np.cos(l)), th)
def loft(p, node, rings):
    """skins between loops of equal length: [(material, [loop, loop, ...]), ...], each group smooth, the first one faces away from the axis"""
    sg = None
    for mat, g in rings:
        G = np.stack(g, 1); V, N, F = gridmesh(G, True); sg = sg or np.sign((N.reshape(G.shape)[:, 0] * (G[:, 0] - G[:, 0].mean(0))).sum()); p.add(node, mat, V, N * sg, F)
def star(poly, r, n=44):
    """loop sampled at even angles round its middle"""
    q = rounded(poly, r, .002, 8); c = np.array([0, (q[:, 1].min() + q[:, 1].max()) / 2]); d = q - c; a = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); d, a = (d, a) if a[-1] > a[0] else (d[::-1], a[::-1]); t = np.linspace(0, 2 * np.pi, n, endpoint=False); t = a[0] + (t - a[0]) % (2 * np.pi); return c + np.stack([np.interp(t, np.r_[a, a[0] + 2 * np.pi], np.r_[d[:, i], d[0, i]]) for i in (0, 1)], 1)
def f1_light(p, d, z0, z1, w=.036, back=-.05, rake=.18, node=DIF):
    """rain light in a black pod in the middle: ribbed red block, d = outermost point"""
    y0 = Y_(0) + d; zc = (z0 + z1) / 2; O = star([(-w, z1), (w, z1), (w * .92, z0 + .022), (w * .52, z0), (-w * .52, z0), (-w * .92, z0 + .022)], .006); h = w * .50; I = star([(-h, z1 - .013), (h, z1 - .013), (h, z0 + .014), (-h, z0 + .014)], .004)
    at = lambda q, s, k=1.: np.c_[zc * 0 + q[:, 0] * k, y0 - s + (q[:, 1] - zc) * rake, zc + (q[:, 1] - zc) * k]; bk = np.c_[O[:, 0], np.full(len(O), Y_(0) + back), O[:, 1]]
    loft(p, node, [(SATIN, [bk, at(O, .003)]), (SATIN, [at(O, .003), at(O, .0008, .985), at(O, 0, .955)]), (SATIN, [at(O, 0, .955), at(I, 0)]), ('housing', [at(I, 0), at(I, .010)])])
    n = 7; g = np.linspace(I[:, 1].min() - .001, I[:, 1].max() + .001, n + 1)
    for a, b in zip(g[:-1], g[1:]):
        t = np.linspace(0, 1, 5); z = a + (b - a) * t; s = .0095 - .0050 * np.sin(np.pi * t) ** .6; G = np.stack([np.stack([np.full(5, x), y0 - s + (z - zc) * rake, z], 1) for x in (-h - .001, 0, h + .001)]); V, N, F = gridmesh(G); p.add('bumper-rear__f1-light', 'led-red', V, N * np.sign(N[:, 1].sum()), F)

# ---------- panels on the bumper line ----------
def panel(p, mat, rows, rad, cells, out, r=.004, x=(-.70, .70), n=120, bump=None, re=.0035, depth=.012, node=DIF, holes=()):
    """skin through rows [(z, offset)...] from top to bottom, offset a number or f(x), cut along the loop out = [(x, z)...] with radii r; rolled edge all round"""
    u = np.linspace(U_(x[0]), U_(x[1]), n * D + 1); X = PR(u)[:, 0]; ev = lambda v: np.broadcast_to(v(X) if callable(v) else v, X.shape); S = sweep(PR, u, np.stack([np.stack([ev(d), ev(z)], 1) for z, d in rows], 1), rad, cells, bump); ix = lambda q: uz(S, u, np.c_[u_of_x(PR, q[:, 0]), q[:, 1]])
    q = rounded(out, r, .013, 5); V, N, F, B = trimmed(S, ix(q if Polygon(q).exterior.is_ccw else q[::-1]), [ix(h if Polygon(h).exterior.is_ccw else h[::-1]) for h in holes]); p.add(node, mat, V, N, F)
    for k, b in enumerate(B): P = S.at(b); G, N, _ = edge(S, b, re, np.array([depth(*v) for v in P[:, [0, 2]]]) if callable(depth) else depth, 1 if k == 0 else -1, steps=3); put_edge(p, node, mat, G, N)
    return S, u
def dist(poly):
    """signed distance to a loop, positive inside"""
    P = Polygon(poly); shapely.prepare(P)
    def f(x, z): q = shapely.points(x, z); d = shapely.distance(P.exterior, q); return np.where(shapely.contains(P, q), d, -d)
    return f

TW = lambda x: ss(-.655, -.53, x)   # the insert dives behind the bumper corner on the right; on the left it ends at the pipes
def tech(id, name, note, fins, light=None, low=.262):
    p = Part(); m = lambda a, b=-.0168: lambda x: b + (a - b) * TW(x)
    out = [(.396, .390), (.396, .318), (.372, low + .001), (-.585, low + .001), (-.668, .306), (-.668, .390)]
    panel(p, SATIN, [(.390, -.0175), (.350, -.0165), (.326, m(.0045)), (.303, m(.0035)), (.282, m(-.028, -.040)), (low, -.125)], [.004, .006, .006, .012], [2, 1, 2, 2, 2, 2, 1, 2, 4], out, [.004, .03, .02, .05, .02, .004], (-.675, .405), 92)
    fins(p)
    if light: f1_light(p, *light)
    p.write(id, 'diffuser', name, [], note, needs=['rear-m-tech', 'rear-facelift']); return p
def fins_tech():
    def f(p):
        for x in (.345, .115, -.115, -.345): fin(p, SATIN, x, [(-.014, .347), (.026, .325), (.047, .290), (.043, .247), (.030, .238), (-.112, .238), (-.112, .276)], [.004, .03, .03, .006, .006, .006, .004])
    return tech('diffuser-fins-tech', 'Diffuser with four fins, M-Tech', 'Clips in place of the black insert; usually sold without papers', f)
def f1():
    def f(p):
        for x in (.352, .222, .098, -.098, -.222, -.352): fin(p, SATIN, x, [(-.014, .349), (.018, .338), (.052, .306), (.072, .262), (.064, .230), (.040, .219), (-.115, .219), (-.115, .262)], [.004, .02, .06, .014, .006, .008, .006, .004], .008, yaw=0 if abs(x) < .1 else 4)
    return tech('diffuser-f1', 'Diffuser with F1 light, M-Tech', 'The red light may only work as a rear fog or brake light with an E mark', f, light=(.060, .228, .345), low=.250)

M3ARCH = [(.430, .290), (.416, .3745), (.189, .3760), (.176, .280)]   # cut-out round a pair of M3 pipes
def m3_out(top, side, low, mid): return both([(.6435, top), side, (.612, low), (.440, low + .001), M3ARCH[1], M3ARCH[2], (.180, mid)])
def csl_bump(h=.0065, lip=.006, c=((.462, .26), (.440, .412))):
    P = dist(rounded(both(list(c)), .034, .006)); A = [dist(rounded([(s * a, b) for a, b in M3ARCH[1:3]] + [(s * .176, .20), (s * .436, .20)], .034, .006)) for s in (1, -1)]
    def f(x, y, z, u): a = np.max([d(x, z) for d in A], 0); return gaussian_filter(h * ss(-.009, .010, P(x, z)) + lip * ss(-.024, 0, a), 4, mode='nearest')
    return f
def csl():
    p = Part(); rows = [(.448, .0012), (.415, .0002), (.335, -.0088), (.272, -.0215)]
    panel(p, 'carbon', rows, [.02, .10], [2, 1, 12, 2, 8], m3_out(.4345, (.6270, .306), .302, .283), [.030, .012, .001, .012, .036, .036, .012] + [.012, .036, .036, .012, .001, .012, .030], (-.655, .655), 150, csl_bump(), depth=lambda x, z: .034 if z < .395 and abs(x) < .45 else .006)
    for x in (.075, .150): p.both(DIF, 'steelbolt', *lathe([(.0072, -.004), (.0072, .0012), (.0058, .0026), (.0058, .0026), (.0036, .0030), (.0036, .0030), (.0032, .0006), (0, .0006)], (x, Y_(x) - .0125, .294), (0, .98, -.15), n=14))
    p.write('diffuser-csl', 'diffuser', 'CSL style diffuser, carbon', [], 'Replaces the painted middle of the M3 bumper; the original CSL part is real carbon', needs=['rear-m3']); return p
def m3_fins():
    p = Part(); rows = [(.448, .0012), (.415, .0002), (.345, -.0030), (.300, -.0205), (.284, -.045), (.238, -.150)]
    panel(p, SATIN, rows, [.02, .05, .02, .02], [2, 1, 6, 2, 5, 1, 2, 1, 6], m3_out(.4345, (.6270, .306), .302, .240), [.030, .012, .001, .012, .036, .036, .012] + [.012, .036, .036, .012, .001, .012, .030], (-.655, .655), 130, csl_bump(.0045, .007), depth=lambda x, z: .034 if z < .395 and abs(x) < .45 else .006)
    big = [(-.002, .392), (.026, .372), (.062, .318), (.074, .262), (.064, .225), (.040, .212), (-.130, .212), (-.130, .25)]; out = [(-.002, .388), (.020, .372), (.044, .328), (.050, .288), (.040, .268), (-.034, .268), (-.034, .305)]
    for x in (.150, .078, -.078, -.150): fin(p, SATIN, x, big, [.004, .02, .06, .014, .006, .008, .006, .004], .008)
    for x in (.585, .490, -.490, -.585): fin(p, SATIN, x, out, [.004, .02, .05, .012, .006, .006, .004], .007, yaw=6)
    f1_light(p, .056, .222, .352); p.write('diffuser-m3-fins', 'diffuser', 'Diffuser with fins and F1 light, M3', [], 'Hangs 4 cm lower than the M3 bumper; mind ramps', needs=['rear-m3']); return p
def stock():
    p = Part(); r = Rays(['bumper-rear__cover'], ('paint',)); xs = np.linspace(0, .38, 20); h = r.hit(np.c_[xs, np.full(20, 3.), np.full(20, .360)], [0, -1, 0])[:, 1] - np.array([Y_(v) for v in xs]); c = np.polyfit(xs ** 2, h, 2); g = lambda k: lambda x: np.polyval(c, x ** 2) + k
    panel(p, SATIN, [(.3635, g(-.0005)), (.352, g(.0050)), (.305, g(.0065)), (.280, g(-.022)), (.258, g(-.100))], [.004, .02, .016], [1, 1, 5, 2, 2, 2, 5], both([(.3650, .3625), (.3600, .259)]), [.012, .02, .02, .012], (-.40, .40), 64, depth=.010)
    for x in (.3625, .121, -.121, -.3625): fin(p, SATIN, x, [(k + float(g(0)(x)), z) for k, z in [(0, .348), (.030, .322), (.048, .286), (.044, .248), (.030, .238), (-.085, .238), (-.085, .268)]], [.004, .03, .03, .006, .006, .006, .004])
    p.write('diffuser-stock', 'diffuser', 'Diffuser with fins, original bumper', [], 'Screwed and glued under the original bumper, no cutting', needs=[None]); return p
def race():
    p = Part(); k = .10; z = lambda y: .2215 + (y - 2.13) * k; e = np.array([0, 1, k]); o = np.array([0, 2.13, .2215]); L = rounded(both([(.640, .0), (.640, .245), (.30, .272)]), [.02, .03, .3, .3, .03, .02], .03, 6); slab(p, DIF, SATIN, L, o, (1, 0, 0), e, .006)
    for x in (.405, .195, 0, -.195, -.405): fin(p, SATIN, x, [(y - Y_(x), h) for y, h in [(2.150, z(2.15) + .001), (2.392, z(2.392) + .001), (2.404, .292), (2.424, .304), (2.470, .292), (2.476, .212), (2.446, .168), (2.330, .166)]], [.004, .008, .012, .012, .012, .03, .02, .05], .006)
    for x in (.6405, -.6405): fin(p, SATIN, x, [(y - Y_(x), h) for y, h in [(2.105, .246), (2.330, .250), (2.352, .302), (2.476, .302), (2.484, .194), (2.452, .150), (2.105, .178)]], [.012, .02, .016, .016, .04, .02, .03], .006)
    for x in (.4055, .110):   # rods to the car, screws beside the fins
        p.both(DIF, 'steelbolt', *lathe([(0, .335), (.0045, .335), (.0045, .335), (.0045, z(2.2) + .012), (.0045, z(2.2) + .012), (.0095, z(2.2) + .012), (.0095, z(2.2) + .012), (.0095, z(2.2) + .003)][::-1], (x, 2.20, 0), (0, 0, 1), (0, 1, 0), 12))
    for x in (.420, .210, .015):
        for y in (2.27, 2.37): p.both(DIF, 'steelbolt', *lathe([(.0070, -.002), (.0070, .0012), (.0058, .0022), (.0058, .0022), (.0034, .0026), (.0034, .0026), (.003, .0006), (0, .0006)], (x, y, z(y) + .003), (0, -k, 1), (0, 1, 0), 12))
    p.write('diffuser-race', 'diffuser', 'Race diffuser, flat tray with tall fins', [], 'Track only: sharp edges behind the bumper do not pass an inspection', needs=['rear-m-tech', None, 'rear-facelift', 'rear-m3']); return p

# ---------- exhaust tips ----------
def tip(p, x, z, y0, y1, r, bands, slant=0., scale=(1, 1), wall=.0022, roll=True, dark=.07, welds=(), n=44):
    """tail pipe to the rear: bands = [(material, from y)...] along the outside, slash cut by slant, rolled or plain cut end, welds = [y...]"""
    q = Part(); th = np.linspace(0, np.pi, 7); e = [(r - wall + (wall + (.0008 if roll else 0)) * np.cos(a), y1 - wall + wall * np.sin(a) * (1.3 if roll else .7)) for a in th]; ys = [b[1] for b in bands[1:]] + [y1 - .004]
    for i, ((m, a), b) in enumerate(zip([(bands[0][0], y0)] + bands[1:], ys)): q.add(TIPS, m, *lathe([(r, v) for v in (a, b)] + (e + [(r - 2 * wall, y1 - .5 * dark)] if i == len(ys) - 1 else []), (x, 0, z), (0, 1, 0), n=n, scale=scale))
    ri = r - 2 * wall; q.add(TIPS, 'soot', *lathe([(ri, y1 - .5 * dark), (ri - .0004, y1 - dark), (ri - .0004, y1 - dark), (0, y1 - dark)], (x, 0, z), (0, 1, 0), n=n, scale=scale))
    for w in welds: q.add(TIPS, 'steelbolt', *lathe([(r - .001, w - .0045), (r + .0016, w - .0025), (r + .0022, w), (r + .0016, w + .0025), (r - .001, w + .0045)], (x, 0, z), (0, 1, 0), n=n, scale=scale))
    for (nd, m), L in q.m.items():
        for V, N, F, _ in L: f = ss(y0 + .06, y1 - .02, V[:, 1]); V = V.copy(); V[:, 1] += (V[:, 2] - z) * slant * f; N = N.copy(); N[:, 2] -= slant * f * N[:, 1]; p.add(nd, m, V, unit(N), F)
def tube(p, mat, path, z, r, node=TIPS, n=14):
    """pipe along a path (x, y) at height z"""
    c = np.c_[path, np.full(len(path), z)]; t = unit(np.gradient(c, axis=0)); s = np.stack([t[:, 1], -t[:, 0], 0 * t[:, 0]], 1); a = np.linspace(0, 2 * np.pi, n, endpoint=False)[:, None, None]; N = np.cos(a) * s + np.sin(a) * np.array([0, 0, 1.]); G = c + N * r; V, _, F = gridmesh(G, True); p.add(node, mat, V, N.reshape(-1, 3), F)
LEFT = ['rear-street', None, 'rear-m-tech', 'rear-facelift', 'rear-gt']   # bumpers with room for pipes on the left
def big():
    p = Part(); tip(p, .512, .3075, 2.075, 2.335, .0505, [('chrome', 0), ('burnt', 2.262)], .42, (1.18, .84), .0030, welds=(2.150,), n=52); p.write('exhaust-big', 'exhaust', 'One big slanted tip, burnt titanium', [TIPS], 'About 120 x 85 mm, slash cut; goes on the original silencer', needs=LEFT); return p
def quad():
    p = Part()
    for s in (1, -1):
        for x in (.2535, .3465): tip(p, s * x, .3255, 2.180, 2.3370 - (x - .25) * .10, .0408, [(SATIN, 0)], .0, wall=.0042, dark=.050)
    p.write('exhaust-quad-black', 'exhaust', 'Four black tips', [], 'Sleeves over the four pipes of the M3 or CSL style bumper', needs=['rear-m3', 'rear-csl']); return p
def dual():
    p = Part()
    # One outlet runs straight back from the silencer. Branch off it for the far side.
    for s, start in ((1, 2.085), (-1, 2.200)):
        tip(p, s * .512, .3120, start, 2.335, .0440, [('chrome', 0)], .22, (1.06, 1), .0034, welds=(2.212,), n=48)
    path = rounded([(.512, 2.164), (-.512, 2.164), (-.512, 2.235)], [0, .05, 0], .02, 8, closed=False)
    tube(p, 'steelbolt', path, .312, .0235)
    p.write('exhaust-dual', 'exhaust', 'One tip on each side', [TIPS], 'Needs a cross pipe behind the bumper and a bumper with room on both sides', needs=['rear-gt']); return p
def side():
    p = Part()
    for x, y in ((.4690, 2.348), (.5580, 2.372)): tip(p, x, .3095, 2.075, y, .0415, [('steelbolt', 0), ('chrome', 2.135), ('burnt', y - .070)], .0, wall=.0011, roll=False, dark=.12, welds=(2.135, y - .070), n=40)
    p.write('exhaust-race', 'exhaust', 'Two straight race pipes', [TIPS], 'Open titanium pipes, 83 mm each; far too loud for the road', needs=LEFT); return p
ALL = {'diffuser-fins-tech': fins_tech, 'diffuser-f1': f1, 'diffuser-csl': csl, 'diffuser-m3-fins': m3_fins, 'diffuser-stock': stock, 'diffuser-race': race, 'exhaust-big': big, 'exhaust-quad-black': quad, 'exhaust-dual': dual, 'exhaust-race': side}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
