"""Rear bumpers: rear-m-tech, rear-m3, rear-facelift. python3 -P tools/kit/body_rear.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_front as BF
def _plan():
    r = Rays(['bumper-rear__cover'], ('paint',)); a = np.radians(np.r_[np.linspace(0, 88, 120)]); d = np.stack([np.sin(a), np.cos(a), 0 * a], 1); o = np.array([0, 1.52, .602]); h = r.hit(o + d * 1.3, -d); k = np.isfinite(h[:, 0]) & (h[:, 1] > 1.6); q = h[k][:, :2]; q[0, 0] = 0; e = np.array([[.8765, 1.60], [.8810, 1.55]]); return Plan(np.concatenate([q[q[:, 1] > 1.64], e]), [.25, .50, .62, .70, .77, .84, .93, 1.08, 1.28], ext=.10)
PR = _plan(); SEAM = BF.seam(PR, 'bumper-rear__cover', .662, u_of_y(PR, 1.50))
_ay = CubicSpline([.18, .272, .305, .333, .386, .44, .4855, .5195, .551, .584, .6145, .6535, .672], [1.762, 1.7475, 1.741, 1.7345, 1.7195, 1.7025, 1.6845, 1.668, 1.649, 1.6235, 1.594, 1.541, 1.505])
KZ = .6475
def shell(Lc, rad, cells, U, bump=None):
    P = PR(U); x, y = np.abs(P[:, 0]), P[:, 1]; f = ss(2.12, 2.24, y); T = SEAM(U); K = np.stack([-.0045 * f + 0 * x, np.full(len(U), KZ)], 1); Q = np.stack([T, K] + [np.stack([np.broadcast_to(np.asarray(v, float), x.shape) for v in c], 1) for c in Lc(U, x, y)], 1); return sweep(PR, U, Q, rad, cells, bump), Q
def outline(S, U, bottom, zb):
    """seam, then one path: arch edge right -> bottom (list of (x, z) or (u, z) pieces) -> arch edge left. Returns domain, path in index space"""
    z = np.linspace(.672, zb, 34); u = []
    for v in z:
        a, b = PR.L * .6, U[-1]
        for _ in range(40): m = (a + b) / 2; p = S.at(uz(S, U, [(m, v)]))[0]; a, b = (m, b) if p[1] > _ay(v) else (a, m)
        u.append(a)
    A = np.stack([u, z], 1); path = np.concatenate([A[:-1], [A[-1]], bottom, (A[::-1] * [-1, 1])]); rad = np.concatenate([np.zeros(len(A) - 1), [.018], [b for b in RADII], [.018], np.zeros(len(A) - 1)]); q = rounded(path, rad, .010, 6, closed=False); j = uz(S, U, q); j[0, 1] = j[-1, 1] = 0; i0, i1 = np.ceil(j[-1, 0] + .2), np.floor(j[0, 0] - .2); top = np.stack([np.arange(i0, i1 + 1), np.zeros(int(i1 - i0 + 1))], 1); return np.concatenate([top, j]), j, len(top)
def lower_edge(part, S, B, ntop, r=.005, depth=.026):
    """rounded return along arches and lower edge"""
    b = B[ntop - 1:]; q = np.concatenate([b[1:]]); depth = .022 + (depth - .022) * ss(1.95, 2.15, S.at(q)[:, 1]); G, N, s = edge(S, q, r, depth, 1, closed=False); c = np.array([0, 2.1, .60]); m = len(q) // 2
    if s[m, 2] > 0: G, N, s = edge(S, q, r, depth, -1, closed=False)
    BF.put_edge(part, 'bumper-rear__cover', 'paint', G, N, closed=False)
def back(part, x0, x1, z0, z1, y, node='bumper-rear__inner'):
    """dark closing panel behind openings"""
    part.add(node, 'gap', [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 0)] * 4, [(0, 1, 2), (0, 2, 3)])
def split(part, node, xs, z0, z1, plan, Q, U, h):
    """joints in the rubbing strip"""
    for x in xs:
        u = float(u_of_x(plan, x)); k = [np.interp(u, U, Q[:, 1, 0]), np.interp(u, U, Q[:, 2, 0])]; z = np.linspace(z0, z1, 5); zk = [np.interp(u, U, Q[:, 1, 1]), np.interp(u, U, Q[:, 2, 1])]; d = np.interp(z, zk[::-1], k[::-1]) + h + .0004; c, n = plan(u), plan.n(u); t = np.array([-n[1], n[0]]); W = np.stack([np.stack([np.r_[c + n * e + t * w, v] for e, v in zip(d, z)]) for w in (-.0009, .0009)]); V, _, F = gridmesh(W); part.add(node, 'gap', V, np.tile(np.r_[n, 0], (len(V), 1)), F)
def insert_surface(prof, x0, x1, n, rad, cells, taper):
    """black lower insert: prof = [(d, z)...] at full depth, ends flattened by taper(x)"""
    u = np.linspace(u_of_x(PR, x0), u_of_x(PR, x1), n * D + 1); x = PR(u)[:, 0]; w = taper(x) * np.ones_like(x); Q = np.stack([np.stack([d0 + (d - d0) * w, np.full(len(u), z)], 1) for d, z, d0 in prof], 1); return sweep(PR, u, Q, rad, cells), u

def m_tech():
    global RADII
    p = Part(); U = spaced(-PR.L + .012, PR.L - .012, 132, lambda t: 1 + 1.5 * np.exp(-((np.abs(t) - .76) / .10) ** 2))
    def Lc(u, x, y):
        f = ss(1.95, 2.24, y)   # 1 on the rear face, 0 on the sides
        return [(-.004 * f - .001, .580), (-.013 * f - .004 * (1 - f), .485), (-.016 * f - .013 * (1 - f), .425), (-.0045 * f - .012 * (1 - f), .385), (-.006 * f - .024 * (1 - f), .330), (-.010 * f - .050 * (1 - f), .240)]
    S, Q = shell(Lc, [.011, .6, .35, .055, .040, .30], [4, 4, 4, 1, 3, 1, 1, 3, 1, 3, 2, 2, 5], U); zb = .262; ue = float(u_of_x(PR, .700)); ui = float(u_of_x(PR, .640)); ux = float(u_of_x(PR, .30))
    RADII = [.022, .045, .9, .9, .045, .022]; bot = [(ue, zb), (ui, .374), (ux, .384), (-ux, .384), (-ui, .374), (-ue, zb)]
    dom, path, nt = outline(S, U, bot, zb); tow = rounded([(-.40, .452), (-.35, .452), (-.35, .412), (-.40, .412)], .008, .006, 4)
    V, N, F, B = trimmed(S, dom, []); p.add('bumper-rear__cover', 'paint', V, N, F); lower_edge(p, S, B[0], nt)
    BF.ribbon(p, 'bumper-rear__cover', S, S.find(tow, (0, 2), rows=(6, S.nv), front=lambda P: P[..., 1] > 2.2))
    h = .0045; z0, z1 = .592, .642; BF.strip(p, 'bumper-rear__trim', Q, U, h=h, z0=z0, z1=z1, uend=float(u_of_y(PR, 1.655)), plan=PR); split(p, 'bumper-rear__trim', (-.36, .36), z0 + .001, z1 - .001, PR, Q, U, h)
    # insert, cut out around the pipes on the left
    t = lambda x: ss(-.625, -.50, x) * (1 - ss(.33, .43, x)); I, ui_ = insert_surface([(-.020, .412, -.020), (-.021, .350, -.020), (-.002, .331, -.020), (-.004, .306, -.022), (-.030, .288, -.036), (-.085, .290, -.085)], -.672, .672, 76, [.03, .007, .012, .012], [3, 2, 2, 2, 1, 2, 2, 2, 3], t)
    c = lambda q: I.find(q, (0, 2), rows=(0, I.nv - 3.2)); a = rounded([(.405, .3035), (.412, .348), (.438, .3665), (.586, .3665), (.612, .348), (.619, .3035)], [0, .025, .025, .025, .025, 0], .007, 6, closed=False); q = c(a); i0, i1 = q[0, 0], q[-1, 0]
    dn = lambda i, j: np.stack([np.full(int(np.ceil(I.nv - j)), i), np.linspace(j, I.nv, int(np.ceil(I.nv - j)) + 1)[1:]], 1); full = np.concatenate([np.stack([np.arange(I.nu + 1), np.zeros(I.nu + 1)], 1), np.stack([np.full(I.nv, I.nu), np.arange(1, I.nv + 1)], 1), np.stack([np.arange(I.nu - 1, np.ceil(i1 + .3) - 1, -1), np.full(int(I.nu - np.ceil(i1 + .3)), I.nv)], 1), dn(i1, q[-1, 1])[::-1], q[::-1], dn(i0, q[0, 1]), np.stack([np.arange(np.floor(i0 - .3), -1, -1), np.full(int(np.floor(i0 - .3) + 1), I.nv)], 1), np.stack([np.zeros(I.nv - 1), np.arange(I.nv - 1, 0, -1)], 1)]).astype(float)
    V, N, F, B = trimmed(I, full, []); p.add('bumper-rear__diffuser', 'trim', V, N, F); G, N, s = edge(I, q, .004, .030, 1, closed=False)
    if s[len(s) // 2, 2] > 0: G, N, s = edge(I, q, .004, .030, -1, closed=False)
    BF.put_edge(p, 'bumper-rear__diffuser', 'trim', G, N, closed=False)
    p.write('rear-m-tech', 'rear', 'M-Tech style rear bumper', ['bumper-rear'], 'Black insert with a cut-out for the pipes on the left'); return p
def pipe(p, x, y0, y1, z, r, node='exhaust-rear__tips', n=36, dark=.045, scale=(1, 1), depth=.08):
    """polished tail pipe with a rolled end, dark inside"""
    # Close off the dark bore before the silencer can show through the open end.
    end = max(y0 + .01, y1 - depth)
    th = np.linspace(0, np.pi, 7); w = .0022; roll = [(r - w + (w + .0004) * np.cos(a), y1 - w + w * np.sin(a) * 1.2) for a in th]; a = [(r, y0), (r, (y0 + y1) / 2)] + roll + [(r - 2 * w, y1 - dark)]; o = np.array([x, 0, z]); p.add(node, 'chrome', *lathe(a, o, (0, 1, 0), n=n, scale=scale)); p.add(node, 'soot', *lathe([(r - 2 * w, y1 - dark), (r - 2 * w - .0006, end), (r - 2 * w - .0006, end), (0, end - .002)], o, (0, 1, 0), n=n, scale=scale))
def m3():
    global RADII
    p = Part(); U = spaced(-PR.L + .012, PR.L - .012, 150, lambda t: 1 + 1.4 * np.exp(-((np.abs(t) - .76) / .10) ** 2) + .6 * np.exp(-((np.abs(t) - .30) / .16) ** 2))
    def Lc(u, x, y):
        f = ss(1.95, 2.24, y); s = 1 - f
        return [(-.002 * f - .0005, .634), (-.0125 * f - .0055 * s, .500), (-.0020 * f - .0015 * s, .474), (-.0035 * f - .008 * s, .415), (-.0125 * f - .026 * s, .335), (-.024 * f - .052 * s, .240)]
    S, Q = shell(Lc, [.010, .010, .022, .012, .20, .25], [4, 4, 1, 2, 4, 3, 1, 3, 2, 2, 3, 2, 5], U); zb = .258; X = lambda v: float(u_of_x(PR, v)); half = [(X(.712), zb), (X(.640), .312), (X(.440), .3165), (X(.424), .3790), (X(.180), .3815), (X(.166), .3200)]; rr = [.022, .035, .012, .034, .034, .012]
    RADII = rr + rr[::-1]; bot = half + [(-a, b) for a, b in half[::-1]]; dom, path, nt = outline(S, U, bot, zb)
    tw = np.linspace(0, 2 * np.pi, 28, endpoint=False); tow = np.stack([-.43 + .025 * np.cos(tw), .545 + .025 * np.sin(tw)], 1); V, N, F, B = trimmed(S, dom, []); p.add('bumper-rear__cover', 'paint', V, N, F); lower_edge(p, S, B[0], nt, r=.006, depth=.040)
    BF.ribbon(p, 'bumper-rear__cover', S, S.find(tow, (0, 2), rows=(5, S.nv), front=lambda P: P[..., 1] > 2.2)); v = rounded([(X(.622), .3150), (X(.640), .4315), (-X(.640), .4315), (-X(.622), .3150)], [0, .030, .030, 0], .012, 7, closed=False); BF.ribbon(p, 'bumper-rear__cover', S, uz(S, U, v), w=.0024, closed=False)
    # middle section between the cut-outs, dark, two slots
    I, _ = insert_surface([(-.030, .372, -.030), (-.024, .318, -.024), (-.034, .292, -.034), (-.09, .296, -.09)], -.182, .182, 16, [.02, .008], [3, 2, 2, 2, 3], lambda x: 1); V, N, F, _ = trimmed(I, None, [I.find(rounded([(a, .352), (b, .352), (b, .334), (a, .334)], .006, .008, 4), (0, 2)) for a, b in ((-.150, -.010), (.010, .150))]); p.add('bumper-rear__diffuser', 'trim', V, N, F); back(p, -.17, .17, .325, .365, 2.262)
    for sg in (1, -1):
        for x in (.2535, .3465): pipe(p, sg * x, 2.185, 2.3245 - (x - .25) * .10, .3255, .0385)
    e = [(0, -.462), (.030, -.462), (.043, -.455), (.047, -.440), (.047, .440), (.043, .455), (.030, .462), (0, .462)]; p.add('exhaust-rear__cross-silencer', 'steelbolt', *lathe(e, (0, 2.200, .348), (1, 0, 0), n=28, scale=(.75, .85)))
    p.add('exhaust-rear__cross-silencer', 'steelbolt', *lathe([(.027, 2.09), (.027, 2.19)], (.415, 0, .345), (0, 1, 0), n=20))
    p.write('rear-m3', 'rear', 'M3 style rear bumper', ['bumper-rear', 'exhaust-rear__tips'], 'With four pipes; needs a matching rear silencer'); return p
def facelift():
    global RADII
    p = Part(); U = spaced(-PR.L + .012, PR.L - .012, 128, lambda t: 1 + 1.5 * np.exp(-((np.abs(t) - .76) / .10) ** 2))
    def Lc(u, x, y): f = ss(1.95, 2.24, y); s = 1 - f; return [(-.004 * f - .001, .580), (-.012 * f - .004 * s, .470), (-.014 * f - .011 * s, .418), (-.0055 * f - .012 * s, .392), (-.009 * f - .030 * s, .330), (-.014 * f - .052 * s, .250)]
    S, Q = shell(Lc, [.011, .6, .30, .035, .030, .30], [4, 4, 4, 1, 3, 1, 1, 3, 1, 3, 2, 2, 5], U); X = lambda v: float(u_of_x(PR, v)); half = [(X(.735), .292), (X(.650), .3545), (X(.40), .3600)]; RADII = [.05, .10, .9, .9, .10, .05]; dom, path, nt = outline(S, U, half + [(-a, b) for a, b in half[::-1]], .286)
    V, N, F, B = trimmed(S, dom, []); p.add('bumper-rear__cover', 'paint', V, N, F); lower_edge(p, S, B[0], nt); BF.ribbon(p, 'bumper-rear__cover', S, S.find(rounded([(-.45, .465), (-.40, .465), (-.40, .425), (-.45, .425)], .008, .006, 4), (0, 2), rows=(6, S.nv), front=lambda P: P[..., 1] > 2.2))
    h = .0045; z0, z1 = .592, .642; BF.strip(p, 'bumper-rear__trim', Q, U, h=h, z0=z0, z1=z1, uend=float(u_of_y(PR, 1.655)), plan=PR); split(p, 'bumper-rear__trim', (-.36, .36), z0 + .001, z1 - .001, PR, Q, U, h)
    I, _ = insert_surface([(-.020, .385, -.020), (-.018, .345, -.024), (-.022, .325, -.030), (-.075, .330, -.075)], -.62, .400, 52, [.03, .010], [3, 2, 3, 3, 3], lambda x: ss(-.62, -.52, x) * (1 - ss(.32, .40, x))); V, N, F, _ = trimmed(I, None, []); p.add('bumper-rear__diffuser', 'trim', V, N, F)
    p.write('rear-facelift', 'rear', 'Facelift style rear bumper', ['bumper-rear'], ''); return p
if __name__ == '__main__':
    ALL = {'rear-m-tech': m_tech, 'rear-m3': m3, 'rear-facelift': facelift}
    for k in sys.argv[1:] or ALL: ALL[k]()
