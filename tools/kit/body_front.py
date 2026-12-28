"""Front bumpers: front-m-tech, front-m3, front-facelift. python3 -P tools/kit/body_front.py [id ...]"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/kit'); from body_lib import *
PL = Plan([(0,-2.1355),(.1,-2.133),(.2,-2.1255),(.3,-2.109),(.4,-2.085),(.5,-2.0495),(.55,-2.027),(.6,-2.0025),(.65,-1.973),(.7,-1.938),(.735,-1.905),(.755,-1.88),(.776,-1.85),(.794,-1.82),(.811,-1.79),(.824,-1.76),(.834,-1.73),(.841,-1.70)], 9)
_ay = CubicSpline([.10, .204, .28, .34, .371, .407, .4525, .498, .538], [-1.737, -1.7355, -1.7325, -1.7315, -1.7305, -1.726, -1.715, -1.6965, -1.6715])   # rear edge = the car's wheel arch
def seam():
    """top edge of the original cover as offset from the plan curve: the body starts exactly here"""
    E = boundary('bumper-front__cover'); E = E[(E[:, :, 2] > .515).all(1)]; u = np.linspace(0, 1.035, 420); c, n = PL(u), PL.n(u); o = np.full((len(u), 2), np.nan)
    for i in range(len(u)):
        t = np.array([-n[i, 1], n[i, 0]]); da = (E[:, 0, :2] - c[i]) @ t; db = (E[:, 1, :2] - c[i]) @ t; k = (da * db <= 0) & (abs(da - db) > 1e-9); w = (da / (da - db + 1e-15))[:, None]; q = (E[:, 0] + (E[:, 1] - E[:, 0]) * w)[k]; d = (q[:, :2] - c[i]) @ n[i]; m = (d > -.2) & (d < .05)
        if m.any(): b = np.argmax(np.where(m, d, -9)); o[i] = d[b], q[b, 2]
    k = np.isfinite(o[:, 0]); u, o = u[k], o[k]; g = lambda v: np.stack([np.interp(np.abs(v), u, o[:, 0]), np.interp(np.abs(v), u, o[:, 1])], -1); return g
SEAM = seam()
def shell(Lc, rows, rad, cells, U, bump=None):
    """Lc(u, x) -> corners after the seam and the shelf edge, each (offset, z)"""
    x = np.abs(PL(U)[:, 0]); T = SEAM(U); K = np.stack([np.interp(x, [0, .7, .80, .842], [0, 0, 0, .001]), np.full(len(U), .5135)], 1); Q = np.stack([T, K] + [np.stack(np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float), x)[:2], 1) for a, b in Lc(U, x)], 1); return sweep(PL, U, Q, rad, cells, bump), Q
def arch_domain(S):
    """index-space outline: seam, arch edge, bottom, arch edge"""
    out = []
    for sg in (1, -1):
        e = []
        for j in np.arange(0, S.nv + .01, .5):
            a, b = (S.nu / 2, S.nu) if sg > 0 else (0, S.nu / 2)
            for _ in range(40):
                m = (a + b) / 2; p = S.at([[m, j]])[0]; inside = p[1] < _ay(p[2])
                if (sg > 0) == bool(inside): a = m
                else: b = m
            e.append((a, j))
        out.append(np.array(e))
    r, l = out; i0, i1 = np.ceil(l[0, 0] + .2), np.floor(r[0, 0] - .2); k0, k1 = np.ceil(l[-1, 0] + .2), np.floor(r[-1, 0] - .2); top = np.stack([np.arange(i0, i1 + 1), np.zeros(int(i1 - i0 + 1))], 1); bot = np.stack([np.arange(k1, k0 - 1, -1), np.full(int(k1 - k0 + 1), S.nv)], 1); return np.concatenate([top, r, bot, l[::-1]]), r, l
def arch_return(part, node, S, r, l, depth=.022):
    for c, into in ((r, 1), (l, 1)):
        P = S.at(c); G, N, s = edge(S, c, .0035, depth, 1, closed=False)
        if (s[len(s) // 3] @ [0, 1, 0]) < 0: G, N, s = edge(S, c, .0035, depth, -1, closed=False)
        put_edge(part, node, 'paint', G, N, closed=False)
def opening(S, loop, rows, x_side):
    """(x, z) loop -> index space"""
    return S.find(loop, (0, 2), rows=rows, front=lambda P: (P[..., 1] < -1.72))
def hole(part, S, q, node='bumper-front__cover', r=.006, lip=.016, depth=.07, back=(0, 1, 0), sleeve='bumper-front__ducts', cap=True, taper=0., mat='trim'):
    P = S.at(q); c = P.mean(0); G, N, s = edge(S, q, r, lip, 1, back=back)
    if ((c - P) * s).sum(1).mean() < 0: G, N, s = edge(S, q, r, lip, -1, back=back)
    put_edge(part, node, 'paint', G, N); a = G[:, -1] + s * .0012; b = unit(np.asarray(back, float)); far = a + b * (depth - lip) + s * taper; far2 = a * [1, 0, 1] + np.array([0, 1, 0]) * (P[:, 1:2].max() + depth) + s * taper if cap == 'flat' else far
    n = unit(s - b * 0); W = np.stack([a, (a + far2) / 2, far2], 1); part.add(sleeve, mat, *(lambda V, n_, F: (V, np.repeat(n, 3, 0), F))(*gridmesh(W, True)))
    if cap: fill(part, sleeve, 'gap', far2, [0, -1, 0])
    return G
def strip(part, node, Q, U, h=.0042, z0=.4625, z1=.5085, uend=.93, mat='trim'):
    """rubbing strip: raised band that runs out in a rounded point"""
    n = 96; t = np.linspace(-1, 1, n * D + 1); u = np.sign(t) * uend * (1 - (1 - np.abs(t)) ** 1.0); e = np.clip((uend - np.abs(u)) / .055, .004, 1); k = np.sqrt(1 - (1 - e) ** 2); zc = z0 + (z1 - z0) * .58; a, b = zc + (z1 - zc) * k, zc + (z0 - zc) * k; hh = h * np.sqrt(np.clip(e * 3, 0, 1)); K = np.stack([np.interp(u, U, Q[:, i, c]) for i in (1, 2) for c in (0, 1)], 1); d = lambda z: K[:, 0] + (K[:, 2] - K[:, 0]) * (z - K[:, 1]) / (K[:, 3] - K[:, 1]); o = -.0006
    q = np.stack([np.stack([d(a) + o, a], 1), np.stack([d(a) + hh, a - .0015 * k], 1), np.stack([d(b) + hh, b + .0025 * k], 1), np.stack([d(b) + o, b], 1)], 1); S = sweep(PL, u, q, [.003, .003], [1, 3, 2, 3, 1]); V, N, F = gridmesh(S.P[::D, ::D]); g = np.stack(np.meshgrid(np.arange(S.nu + 1.), np.arange(S.nv + 1.), indexing='ij'), -1).reshape(-1, 2); g2 = np.clip(g, [.02, 0], [S.nu - .02, S.nv]); part.add(node, mat, S.at(g), S.nrm(g2), F); return S
def ribbon(part, node, S, q, w=.0016, lift=.0004, closed=True, mat='gap'):
    """shut line drawn on the surface"""
    P, N = S.at(q), S.nrm(q); t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else unit(np.gradient(P, axis=0)); s = np.cross(N, t); W = np.stack([P + s * w / 2, P - s * w / 2], 1) + N[:, None] * lift; V, _, F = gridmesh(W, closed); part.add(node, mat, V, np.repeat(N, 2, 0), F)
def plate_and_holder(part, y, z=.415, front=True, depth=.03, node='bumper-front__plate-holder', wx=.268, wz=.0605):
    plate(part, front, y, z); s = -1 if front else 1; L = rounded([(-wx, z - wz), (wx, z - wz), (wx, z + wz), (-wx, z + wz)], .006, .05, 5); f = np.stack([L[:, 0], np.full(len(L), y - s * .0015), L[:, 1]], 1); fill(part, node, 'trim', f, [0, s, 0]); b = f - np.array([0, s, 0]) * depth; W = np.stack([f, b], 1); V, _, F = gridmesh(W, True); c = f.mean(0); n = unit((f - c) * [wz / wx, 0, 1]); n = np.where(np.abs(np.abs(f[:, :1]) - wx) < 1e-4, [1, 0, 0] * np.sign(f), n); part.add(node, 'trim', V, np.repeat(unit(n), 2, 0), F)
def fog(part, c, axis, r=.040, side='l', recess=.0, bez=.007):
    """round lamp: ring, domed lens, reflector, bulb cap. c = centre of the ring's front plane"""
    a = unit(np.array(axis, float)); c = np.array(c, float); s = np.linspace(0, 1, 7); th = np.linspace(0, np.pi, 7)
    ring = [(r + bez + .001, -.045)] + [(r + bez / 2 + (bez / 2 + .001) * np.cos(t), .0045 * np.sin(t)) for t in th] + [(r - .0015, -.012)]; ring = ring[::-1]
    def go(node, mat, prof, n=36): part.both(node, mat, *lathe(prof[::-1], c, a, n=n))
    go(f'fog-l__bezel', 'trim', ring[::-1], 40); go('fog-l__lens', 'lens', [(r * v, -.004 - .0 + .0075 * (1 - v * v) - .003) for v in np.linspace(1, 0, 6)], 36)
    go('fog-l__inner', 'chrome', [((r - .001) * v, -.010 - .034 * (1 - v ** 2.2)) for v in np.linspace(1, .22, 7)], 36); go('fog-l__inner', 'chrome', [(.0095, -.043), (.0095, -.017), (.0095, -.017), (.0085, -.0145), (.0, -.0135)], 20); go('fog-l__bezel', 'gap', [(r + bez, -.044), (0, -.0445)], 24)
def dens(*bumps):
    """cell density along u from (position, width, gain), symmetric"""
    return lambda t: 1 + sum(g * np.exp(-((np.abs(t) - p) / w) ** 2) for p, w, g in bumps)

def m_tech():
    p = Part(); U = spaced(-1.075, 1.075, 104, dens((.46, .05, 1.6), (.74, .16, .7)))
    def Lc(u, x):
        foot = ss(.405, .468, x); side = ss(.70, .84, x)
        zL = .200 - .032 * foot + .014 * side; dL = .013 + .009 * foot - .034 * side; dB = -.0035 - .004 * side; zB = .315
        return [(-.0010, .455), (dB, zB), (dB + (.004 + .003 * foot) * (1 - side) - .004 * side, .262 - .004 * foot), (dL, zL), (dL - .055, zL + .004)]
    S, Q = shell(Lc, None, [.007, .8, .35, .10, .009], [4, 4, 4, 1, 6, 1, 3, 3, 3, 3, 2], U); dom, r, l = arch_domain(S); rows = (6, S.nv - 3)
    duct = rounded([(.733, .388), (.733, .291), (.458, .287), (.497, .386)], [.044, .044, .026, .018], .0075); mesh = rounded([(-.385, .347), (.385, .347), (.330, .238), (-.330, .238)], [.020, .020, .034, .034], .011)
    qd, qe, qm = opening(S, duct, rows, 1), opening(S, mirror(duct), rows, -1), opening(S, mesh, rows, 0); V, N, F, B = trimmed(S, dom, [qd, qe, qm]); p.add('bumper-front__cover', 'paint', V, N, F); arch_return(p, 'bumper-front__cover', S, r, l)
    hole(p, S, B[1], cap='flat', depth=.075); hole(p, S, B[2], cap='flat', depth=.075); hole(p, S, B[3], cap='flat', depth=.06, r=.007, lip=.018)
    def place(q): i = opening(S, q, rows, 0); P, n = S.at(i), S.nrm(i); return P + np.array([0, .017, 0]), n
    bars(p, 'bumper-front__lower-grille', 'trim', place, Polygon(mesh).buffer(-.003), pitch=.0165, w=.0013)
    c = S.at(opening(S, [(.689, .3395)], rows, 1))[0]; n = S.nrm(opening(S, [(.689, .3395)], rows, 1))[0]; ax = unit(n * .45 + np.array([0, -1, 0]) * .75); fog(p, c + np.array([-.004, .010, 0]), ax, r=.0365)
    strip(p, 'bumper-front__moulding', Q, U); plate_and_holder(p, -2.1445, .4105)
    ribbon(p, 'bumper-front__cover', S, opening(S, rounded([(-.455, .440), (-.405, .440), (-.405, .398), (-.455, .398)], .005, .006, 4), rows, -1))
    p.write('front-m-tech', 'front', 'M-Tech style front bumper', ['bumper-front', 'fog-l', 'fog-r'], 'Round fog lamps; the originals do not fit'); return p
ALL = {'front-m-tech': m_tech}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
