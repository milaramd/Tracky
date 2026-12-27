# Run by mech.py in its namespace: floor, axles, brakes, driveline, exhaust, fuel, lines.
# Plan positions of floor, exhaust, tank, shields and tub were measured from the owner's photos:
# a camera was fitted to each photo and the picture projected onto the floor plane.
MATS.update({
    'exhaust-steel':   ((.225, .165, .110), .75, .44),     # dull brownish stainless
    'silencer-steel':  ((.270, .232, .185), .75, .44),
    'rust-cast':       ((.082, .054, .040), .30, .74),    # bare cast iron and pressings gone brown
    'grey-cast':       ((.150, .146, .136), .50, .56),
    'shield-foil':     ((.400, .400, .388), .60, .50),       # embossed aluminium
    'strap-steel':     ((.420, .415, .395), .70, .40),
    'tank-plastic':    ((.024, .025, .028), 0, .40),
    'underseal-floor': ((.108, .099, .087), 0, .66),
    'tub-paint':       ((.165, .185, .188), .10, .46),
    'line-coated':     ((.190, .192, .180), .35, .45),
    'shock-paint':     ((.200, .190, .160), .15, .50),
    'gear-cast':       ((.230, .230, .222), .60, .52),
    'sill-worn':       ((.215, .205, .185), .10, .60),    # dimples rubbed bare by jacks
    'void':            ((.004, .004, .004), 0, .95),
})
ALIAS.update(ex='exhaust-steel', si='silencer-steel', rc='rust-cast', gc='grey-cast', fo='shield-foil', ss='strap-steel',
             tk='tank-plastic', uf='underseal-floor', tp='tub-paint', li='line-coated', sp='shock-paint', vo='void', gb='gear-cast', sw='sill-worn')
def bead(pts, w, h, mat, dn=(0, 0, -1), smooth=True, res=4, ends=True):
    """Pressed swage: a low cosine ridge that follows pts and stands h proud of the sheet, fading out at both ends."""
    P = spline(pts, res) if smooth and len(pts) > 2 else [lerp(a, b, k / 4) for a, b in zip(pts, pts[1:]) for k in range(4)] + [V(pts[-1])]
    n = len(P); dn = V(dn); S = []
    for i in range(n):
        q = min(1, .15 + min(i, n - 1 - i) / 1.6) if ends else 1
        S.append([(-w / 2, -.003), (-w / 2, 0), (-w * .22, h * .78 * q), (0, h * q), (w * .22, h * .78 * q), (w / 2, 0), (w / 2, -.003)])
    sweep(P, S, mat, up=dn)
def loop_bead(c, a, b, w, h, mat, rot=0, n=20, p=2):
    """Closed oval swage in a horizontal sheet, a x b half axes, exponent p squares it off."""
    c = V(c); bm = bmesh.new(); R0 = []; ro = math.radians(rot)
    for i in range(n):
        t = 2 * math.pi * i / n; cs, sn = math.cos(t), math.sin(t); f = lambda q: math.copysign(abs(q) ** (2 / p), q); g = []
        for d, z in ((-w / 2, .003), (-w / 2, 0), (-w * .2, -h), (w * .2, -h), (w / 2, 0), (w / 2, .003)):
            x, y = (a + d) * f(cs), (b + d) * f(sn); g.append(bm.verts.new(c + V((x * math.cos(ro) - y * math.sin(ro), x * math.sin(ro) + y * math.cos(ro), z))))
        R0.append(g)
    for i in range(n):
        for j in range(6): A, B_ = R0[i], R0[(i + 1) % n]; bm.faces.new((A[j], A[(j + 1) % 6], B_[(j + 1) % 6], B_[j]))
    emit(bm, mat)
def plug(x, y, z, r=.016, mat='bk'): lathe((x, y, z + .001), (0, 0, -1), [(0, r), (.002, r), (.0035, r * .8), (.0025, r * .55), (.0025, 0)], mat, 14)
def ss_(a, b, x): t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def crinkle(x, y, k=.0016):     # hand-bent foil: a few incommensurate waves
    return k * (math.sin(71 * x + 39 * y) + .8 * math.sin(53 * x - 97 * y + 1.3) + .7 * math.sin(141 * x + 17 * y + 2.1) * math.sin(113 * y)) / 1.6
def rng(a, b, n): return [a + (b - a) * i / n for i in range(n + 1)]

# =====================================================================  FLOOR
FZ, FC_Z = .203, .2125           # underside of the pans; the channels for the lines and the front pipes lie a little deeper
TUN_W = [(-.845, .205), (-.55, .197), (-.30, .190), (-.16, .155), (.64, .134), (1.02, .12)]
TUN_H = [(-.845, .57), (-.55, .485), (-.30, .462), (-.16, .462), (.64, .440), (1.02, .425)]
BASE = [(-.845, .64), (-.80, .60), (-.56, .215), (-.52, FZ), (.635, FZ), (.70, .425), (1.02, .425), (1.08, .50), (1.64, .50), (1.70, .445), (2.17, .445)]
SEAT = (.425, 1.355)             # axis of the rear spring; its seat is a dome in the floor
def floor_z(x, y):
    sx, x = x, abs(x); b = interp(y, BASE)
    if y < 1.02:
        w, h = interp(y, TUN_W), interp(y, TUN_H); t = min(1, max(0, (w - x) / .035))
        if h > b: b += (h - b) * t
    if y < .636 and b < .21:
        if (.192 < x < .306 and sx > 0 and -.54 < y < .64) or (.150 < x < .306 and sx < 0 and -.54 < y < .032): b = FC_Z
        if .405 < x < .632 and -.455 < y < .345: b -= .0055 * min(1, (x - .405) / .022, (.632 - x) / .012, (y + .455) / .03, (.345 - y) / .02)      # raised outer panel
        if .05 < y < .60 and .20 < x < .30 and sx < 0: b += .002
    d = math.hypot(x - SEAT[0], y - SEAT[1])
    if d < .100: b = max(b, .50 + .100 * min(1, (.100 - d) / .018))
    return b
def half_w(y): return interp(y, [(-.845, .70), (-.72, .70), (-.64, .745), (.985, .745), (.99, .513), (1.75, .513), (1.76, .70), (1.95, .69), (2.17, .60)])
with part('floor__pan'):
    us = sorted({round(s * x, 4) for s in (1, -1) for x in (0, .05, .085, .099, .12, .134, .155, .165, .19, .194, .22, .26, .304, .308, .325, .343, .375, .406, .428, .44, .475, .507, .52, .57, .62, .632, .645, .745)})
    ys = [-.845, -.80, -.72, -.64, -.59, -.56, -.541, -.539, -.52, -.456, -.425, -.30, -.16, .031, .033, .1, .24, .325, .345, .45, .55, .619, .621, .635, .66, .70, .72, .85, .985, .99, 1.02, 1.08, 1.255, 1.273, 1.30, 1.355, 1.41, 1.437, 1.455, 1.64, 1.70, 1.75, 1.76, 1.95, 2.11, 2.13, 2.17]
    sheet(lambda u, v: (max(-half_w(v), min(half_w(v), u)), v, floor_z(u, v)), us, ys, .0025, 'uf')
    for s in (1, -1):
        X = lambda x, y, z=FZ: (s * x, y, z)
        zp = FZ - .0055
        for y in (.285, .195, .105, .015, -.075, -.165, -.255, -.345): bead([X(.440, y, zp), X(.612, y + .006, zp)], .034, .0050, 'uf', smooth=False)                         # shallow cross swages of the outer panel
        bead([X(.420, -.40, zp), X(.418, -.05, zp), X(.420, .31, zp)], .024, .006, 'uf')                                                                                          # its long inner edge roll
        for p in ([(.600, .595), (.590, .52), (.560, .44), (.545, .375)], [(.545, .600), (.532, .52), (.500, .43), (.480, .375)], [(.400, .600), (.415, .52), (.450, .43), (.462, .385)] if s > 0 else [(.432, .600), (.437, .52), (.450, .43), (.462, .385)]): bead([X(x, y) for x, y in p], .026, .0095, 'uf', res=5)     # fan of diagonal swages before the rear seat
        loop_bead(X(.478, .592), .026, .020, .013, .008, 'uf'); plug(s * .478, .592, FZ, .013)
        x0 = .345
        if s < 0:           # the right pan is clear of lines: X swage with an oval in its middle, inside a square frame
            loop_bead(X(.318, .505), .098, .098, .014, .0065, 'uf', p=6, n=28)
            for a, b in ((-.072, -.072), (.072, -.072), (-.072, .072), (.072, .072)): bead([X(.318 + a * 1.1, .505 + b * 1.1), X(.318 + a * .3, .505 + b * .3)], .030, .009, 'uf', smooth=False)
            loop_bead(X(.318, .505), .032, .024, .014, .009, 'uf'); loop_bead(X(.250, .19), .034, .10, .012, .006, 'uf', p=4); plug(-.250, .33, FZ, .012)
        else: bead([X(.352, .600), X(.375, .50), X(.388, .40)], .024, .009, 'uf')
        for x, y in ((.60, -.43), (.52, -.44), (.455, .36), (.60, .33)): plug(s * x, y, FZ, .010)
        for a, b in (((.316, .629),) if s > 0 else ((.188, .629),)): box(X((a + b) / 2, .632, FZ - .003), (b - a, .050, .008), 'uf', bevel=.003); bead([X(a + .004, .632, FZ - .007), X(b - .004, .632, FZ - .007)], .020, .006, 'uf', smooth=False)      # seat cross member flange
        for x in (.35, .46, .58): lathe(X(x, .648, FZ - .007), (0, 0, -1), [(0, .006), (.001, .0055), (.001, 0)], 'uf', 8)                                                       # spot welds
        box(X(.512, .690, .372), (.370, .010, .060), 'uf', R(-16, 'X'), .003)                                                                                                       # heel plate stiffener
        box(X(.435, -.462, FZ + .003), (.050, .030, .012), 'vo', bevel=.002)                                                                                                         # open end of the outrigger
with part('floor__pan'): box((.2485, .070, FC_Z - .0028), (.104, 1.04, .0012), 'pl', bevel=0)          # dark sealed channel behind the line bundle
for s, n in ((1, 'l'), (-1, 'r')):
    with part('floor__sill-edge-' + n):         # inner sill flange with the row of pressed dimples and the jacking points
        sec = [(.640, .2075), (.640, .1975), (.648, .1935), (.700, .1870), (.742, .1850), (.750, .1720), (.757, .1650), (.760, .1720), (.756, .215)]
        yy = [-.655, -.640, -.40, 0, .40, .640, .655]; loft([[(s * (x if 0 < i < 6 else min(x, .744)), y, z + (.012 if i in (0, 6) else 0)) for x, z in sec] for i, y in enumerate(yy)], 'uf')
        box((s * .6425, 0, .1965), (.004, 1.24, .006), 'vo', bevel=.001)
        for y in (.43, .26, .09, -.08, -.26, -.42):
            with xf(T(s * .694, y, .1885) @ R(s * 5, 'Y') @ Matrix.Diagonal((1, 1.25, 1, 1))): lathe((0, 0, .002), (0, 0, -1), [(0, .042), (.002, .042), (.0060, .037), (.0155, .023), (.0195, .011), (.0190, 0)], 'sw', 20)
            lathe((s * .678, y + .026, .1800), (0, 0, -1), [(0, .0068), (.0040, .0068), (.0040, 0)], 'vo', 10)
        for y in (-.57, .565): box((s * .690, y, .1745), (.055, .105, .032), 'ru', bevel=.007); box((s * .690, y, .1570), (.034, .060, .006), 'ru', bevel=.002)
    with part('floor__side-cover-' + n):        # plastic cover between the front arch liner and the sill
        f = lambda u, v: (s * (interp(v, [(-.985, .540), (-.92, .520), (-.87, .418)]) * (1 - u) + u * interp(v, [(-.985, .748), (-.66, .748), (-.655, .640), (-.485, .640)])), v, interp(v, [(-.985, .262), (-.90, .218), (-.80, .200), (-.485, .1935)]) + (.022 if u < .01 else 0) + .006 * ss_(.86, 1, u) - (.004 if .30 < u < .44 or .62 < u < .76 else 0))
        sheet(f, [0, .012, .29, .31, .43, .45, .61, .63, .75, .77, .88, 1], [-.985, -.94, -.905, -.87, -.80, -.70, -.66, -.655, -.52, -.485], .0025, 'pl')
        for x, y in ((.46, -.505), (.60, -.505), (.58, -.90), (.66, -.72)): bolt((s * x, y, .1935 if y > -.8 else .215), (0, 0, -1), .006, 'bk', .004)

# ---- spare-wheel tub: round in front, squared off behind, hanging under the boot floor
TX, TY = -.025, 1.885
def tub_o(k, n=44, dy=0):
    o = []
    for i in range(n):
        t = 2 * math.pi * i / n; c, sn = math.cos(t), math.sin(t)
        if sn < 0: x, y = .312 * math.copysign(abs(c) ** .93, c), -.335 * abs(sn) ** .98
        else: f = lambda q: math.copysign(abs(q) ** .52, q); x, y = .312 * f(c), .272 * f(sn)
        o.append((TX + x * k, TY + dy + y * k))
    return o
TZ = .276
with part('floor__spare-wheel-well'):
    loft([[(x, y, z) for x, y in tub_o(k)] for z, k in ((.4435, 1.035), (.438, 1.030), (.430, 1.0), (.345, .985), (.305, .974), (.289, .954), (.2788, .918), (TZ, .870), (TZ - .0005, .5))], 'tp')
    B_ = lambda x, y, z=TZ: (TX + x, TY + y, z)
    for x in (-.115, .115): bead([B_(x, -.265), B_(x, -.1), B_(x, .1), B_(x, .225)], .046, .0065, 'tp')                      # two long stiffeners
    for x in (-.205, .205):
        loop_bead(B_(x, .045), .019, .120, .012, .005, 'tp', p=5, n=24); bead([B_(x, -.055), B_(x, .145)], .030, .0035, 'tp', smooth=False)
        bead([B_(x * .74, -.098), B_(x * 1.36, -.098)], .016, .005, 'tp', smooth=False)                                      # step across the side
    for x in (-.042, .042): bead([B_(x, .125), B_(x, .235)], .026, .0045, 'tp', smooth=False)
    loop_bead(B_(0, 0), .094, .120, .016, .0045, 'tp', n=32, p=2.4)                                                          # oval round the wheel bolt
    for a in (45, 135, 225, 315): c, sn = math.cos(math.radians(a)), math.sin(math.radians(a)); bead([B_(c * .062, sn * .062), B_(c * .092, sn * .112)], .018, .004, 'tp', smooth=False)
    lathe(B_(0, 0), (0, 0, -1), [(-.002, .070), (0, .070), (.007, .060), (.0095, .050), (.0085, .040), (.002, .031), (.002, 0)], 'tp', 32); lathe(B_(0, 0, TZ - .0015), (0, 0, -1), [(0, .021), (.0015, .021), (.0015, 0)], 'rc', 20)
    loop_bead(B_(0, -.180), .022, .034, .010, .005, 'tp', p=5); loop_bead(B_(0, -.268), .016, .016, .010, .004, 'tp'); plug(*B_(-.05, -.232), .009); plug(*B_(.23, .16), .008); plug(*B_(-.23, .16), .008)
    for k0, z in ((.985, .345),): loft([[(x, y, z + e) for x, y in tub_o(k)] for e, k in ((-.012, .981), (-.004, .990), (.004, .992), (.012, .986))], 'tp')     # roll round the side
with part('floor__rear-panel-r'):               # black plastic panel between tub and quarter
    pw = lambda v: interp(v, [(1.625, .330), (1.70, .345), (1.85, .362), (2.16, .362)])
    g = lambda u, v: (-(pw(v) + (.545 - pw(v)) * u), v, interp(v, [(1.625, .352), (1.66, .334), (2.02, .342), (2.16, .372)]) - (.011 if .20 < u < .30 or .47 < u < .57 and v < 1.93 or .73 < u < .83 else 0) + .008 * ss_(.92, 1, u))
    sheet(g, [0, .08, .18, .205, .295, .32, .45, .475, .565, .59, .71, .735, .825, .85, .92, 1], [1.625, 1.645, 1.66, 1.80, 1.925, 1.935, 2.02, 2.10, 2.16], .003, 'pl')
    for x, y in ((-.38, 1.645), (-.47, 1.645), (-.53, 1.86)): box((x, y, .345), (.022, .010, .016), 'vo', bevel=.002)
    for x, y in ((-.36, 1.69), (-.53, 1.69), (-.40, 2.08)): bolt((x, y, .336), (0, 0, -1), .006, 'bk', .004)
with part('floor__tail-panels'):                # boot floor outside the tub: pressed corner on the right, rear lip, arch lips
    sheet(lambda u, v: (-(.520 + (interp(v, [(1.76, .215), (1.95, .205), (2.16, .110)])) * u), v, .404 + .010 * u - .02 * (1 - u) * 0), rng(0, 1, 4), [1.76, 1.85, 1.95, 2.05, 2.16], .0025, 'uf')
    for a, b in (((.545, 1.98), (.625, 1.90)), ((.560, 1.84), (.650, 1.90)), ((.555, 2.05), (.63, 2.01))): bead([(-a[0], a[1], .4055), (-b[0], b[1], .4085)], .026, .006, 'uf', smooth=False)
    loop_bead((-.605, 1.925, .4065), .050, .075, .012, .005, 'uf', rot=20, p=5)
    s = -1; bar([(s * .335, 1.618, .380), (s * .42, 1.620, .364), (s * .52, 1.632, .364), (s * .600, 1.692, .390), (s * .660, 1.765, .420)], .030, .012, 'uf', r=.004, res=5)
    sheet(lambda u, v: (.664 + (interp(v, [(1.76, .735), (1.95, .725), (2.13, .64)]) - .664 if v < 2.0 else .0) * u + .02 * u * (v < 2.0), v, .410 - .012 * u), [0, .5, 1], [1.76, 1.85, 1.95, 1.99], .0025, 'uf')
    bar([(-.56, 2.165, .432), (0, 2.175, .428), (.56, 2.165, .432)], .035, .028, 'uf', r=.006)
with part('floor__tow-eye'):
    tube([(-.395, 1.600, .372), (-.395, 1.588, .325), (-.420, 1.586, .306), (-.445, 1.588, .325), (-.445, 1.600, .372)], .0068, 'bk', 10, bend=.02); box((-.420, 1.606, .372), (.085, .030, .010), 'bk', bevel=.003)
with part('floor__tunnel-braces'):              # two slotted black braces that tie the tunnel edges together ahead of the tank
    for yc in (.337, .500):
        zv = lambda v: interp(abs(v), [(.0, .1845), (.005, .1845), (.010, .1900), (.026, .1900), (.031, .1850), (.038, .1850), (.043, .1910)])
        def br(u, v): e = ss_(.128, .146, abs(u)); return (u, yc + v, zv(v) * (1 - e) + e * (.1905 if abs(v) < .040 else .1910))
        us = [s * x for s, L_ in ((-1, (.172, .165, .146, .137, .128, .110, .045, .032)), (1, (.032, .045, .110, .128, .137, .146, .165, .172))) for x in L_]
        sheet(br, us, [-.043, -.038, -.031, -.026, -.021, -.015, -.010, -.005, .005, .010, .015, .021, .026, .031, .038, .043], .0028, 'bk', keep=lambda u, v: not (.032 < abs(u) < .110 and .015 < abs(v) < .021))
        for s in (1, -1):
            for dy in (-.026, .026): bolt((s * .156, yc + dy, .1885), (0, 0, -1), .0068, 'gc')
for s, n in ((1, 'l'), (-1, 'r')):
    with xf(Matrix.Diagonal((s, 1, 1, 1))):
        with part('floor__rail-front-' + n):    # front frame rail, dips under the floor and runs back as a top hat
            bar([(.43, -1.90, .475), (.43, -1.5, .475), (.43, -1.14, .465), (.42, -.95, .39), (.39, -.76, .27), (.365, -.58, .1935), (.350, -.42, .1930), (.348, .305, .1930)], [.066, .066, .066, .07, .075, .072, .068, .066], [.11, .11, .11, .10, .07, .032, .026, .026], 'uf', r=.007, res=3)
            box((.43, -1.915, .475), (.10, .012, .14), 'un')
            box((.348, .312, .1985), (.070, .016, .012), 'vo', bevel=.001)          # open rear end
            for x in (.309, .387): box((x, -.06, .2005), (.014, .74, .005), 'uf', bevel=.001)         # weld flanges
            for y in (-.42, -.20, .02, .22): ring((.348, y, .1802), (.348, y, .1792), .013, .007, 'bk', 12, .0003)
        with part('floor__rail-rear-' + n):     # steps inboard round the spring seat
            bar([(.46, .72, .455), (.462, .95, .462), (.40, 1.12, .500), (.312, 1.24, .505), (.306, 1.36, .505), (.316, 1.48, .505), (.42, 1.66, .470), (.455, 1.80, .462), (.44, 2.15, .455)], .062, [.05, .05, .05, .05, .05, .05, .05, .05, .045], 'uf', r=.008, res=3)
        # the outer edge of each liner follows the measured arch lip and tucks in behind it (mech_probe6.py): angle -> radius at x .832
        with part('floor__liner-front-' + n):
            LF = [(-5, .366), (36, .367), (48, .383), (60, .390), (84, .393), (120, .394), (134, .386), (146, .374), (158, .372), (168, .367), (187, .366)]
            rf = lambda u, a: .382 + (.004 if .66 < u < .72 else 0) + (interp(math.degrees(a), LF) - .382) * max(0, (u - .712) / .120)
            sheet(lambda u, a: (u, F + rf(u, a) * math.cos(a), WZ + rf(u, a) * math.sin(a)), [.60, .658, .664, .706, .712, .832], [math.radians(-5 + 12 * i) for i in range(17)], .002, 'pl')
            for a0, a1 in ((108, 187), (-5, 60)):      # inner side walls, open round the strut and the steering arm
                N = 6; sheet(lambda r, a: (.600 - .010 * (.382 - r) / .16, F + r * math.cos(a), WZ + r * math.sin(a)), [.222, .30, .382], [math.radians(a0 + (a1 - a0) * i / N) for i in range(N + 1)], .002, 'pl')
            # apron closing the corner between liner, bumper and splash guard
            edge = lambda y: interp(y, [(-1.955, .47), (-1.93, .53), (-1.88, .615), (-1.80, .715), (-1.735, .775)])
            sheet(lambda u, y: (.415 + (edge(y) - .415) * u, y, .238 + .006 * math.sin(u * 3.14)), [0, .25, .5, .75, 1], [-1.955, -1.93, -1.88, -1.80, -1.735], .002, 'pl')
            sheet(lambda u, z: (u, -1.735 - .012 * (z - .238) / .062, z), [.60, .68, .775], [.238, .300], .002, 'pl')
        with part('floor__liner-rear-' + n):
            LR = [(8, .355), (14, .356), (26, .370), (40, .377), (60, .384), (84, .393), (110, .394), (122, .390), (134, .382), (146, .373), (158, .367), (172, .358)]
            rr = lambda u, a: .388 + (interp(math.degrees(a), LR) - .388) * max(0, (u - .60) / .232)
            ang = [math.radians(a) for a in range(8, 173, 12)]
            sheet(lambda u, a: (u, B + rr(u, a) * math.cos(a), WZ + rr(u, a) * math.sin(a)), [.515, .60, .832], ang, .002, 'pl')
            sheet(lambda u, t: (.515, B + .388 * math.cos(u), .50 + (max(.50, WZ + .388 * math.sin(u)) - .50) * t), [math.radians(a) for a in range(24, 157, 12)], [0, 1], .002, 'un')
with part('floor__front-crossbar'):
    bar([(-.44, -1.895, .245), (-.30, -1.905, .232), (.30, -1.905, .232), (.44, -1.895, .245)], .035, .036, 'bk', r=.006)
    for s in (1, -1): box((s * .435, -1.895, .335), (.03, .03, .19), 'bk')

# =====================================================================  FRONT AXLE
with part('subframe-front__crossmember'):
    bar([(-.415, F + .03, .385), (-.36, F + .03, .325), (-.27, F + .025, .225), (-.15, F + .02, .197), (.15, F + .02, .197), (.27, F + .025, .225), (.36, F + .03, .325), (.415, F + .03, .385)], [.085, .10, .125, .12, .12, .12, .125, .10, .085], [.05, .055, .06, .052, .052, .052, .06, .055, .05], 'bk', r=.014, res=6)
    for s in (1, -1):
        bar([(s * .25, F - .0, .242), (s * .305, F - .052, .296), (s * .405, F - .175, .385)], [.06, .05, .05], [.045, .04, .035], 'bk', r=.012)      # forward leg
        bar([(s * .28, F + .06, .238), (s * .36, F + .11, .275), (s * .405, F + .165, .388)], [.07, .055, .055], [.042, .036, .034], 'bk', r=.012)     # rear leg
        for y in (F - .175, F + .165):
            cyl((s * .41, y, .37), (s * .41, y, .418), .027, 'bk'); bolt((s * .41, y, .37), (0, 0, -1), .0095)
        cyl((s * .25, F + .015, .215), (s * .25, F + .015, .283), .048, 'bk', .044)            # engine mount pedestal
        cyl((s * .295, F + .03, .205), (s * .295, F + .03, .262), .030, 'bk')                  # ball joint seat
        for x in (.06, .13): ring((s * x, F + .02, .1705), (s * x, F + .02, .1695), .017, .010, 'bk', 14, .0003)
    box((0, F + .02, .170), (.10, .05, .006), 'bk')

for n in sides():
    with part('control-arm-front__arm-' + n):   # forged sickle arm: transverse leg + swept rear leg
        P = [(.640, F, .205), (.60, F + .004, .211), (.52, F + .018, .217), (.455, F + .075, .223), (.410, F + .165, .231), (.378, F + .245, .238), (.372, F + .345, .240)]
        bar(P, [.040, .038, .052, .050, .044, .036, .026], [.022, .026, .030, .031, .029, .028, .026], 'al', r=.009, res=6)
        bar([(.545, F + .012, .215), (.44, F + .022, .220), (.36, F + .028, .223), (.295, F + .03, .224)], [.05, .040, .036, .036], [.028, .026, .025, .022], 'al', r=.009)
        cyl((.640, F, .189), (.640, F, .223), .024, 'al'); cyl((.295, F + .03, .206), (.295, F + .03, .240), .023, 'al')
        for a, b in (((.60, F + .004, .1965), (.49, F + .035, .204)), ((.45, F + .085, .2085), (.39, F + .22, .2215))):      # raised rib
            sweep([lerp(a, b, t) for t in (0, .5, 1)], rrect(.009, .006, .002, 1), 'al')
    with part('control-arm-front__ball-joint-outer-' + n):
        cyl((.640, F, .184), (.640, F, .190), .019, 'st'); bellows((.640, F, .223), (.641, F, .239), .019, .010, folds=2, depth=.002, seg=16); cyl((.641, F, .237), (.642, F, .277), .0085, 'st', .007)
    with part('control-arm-front__ball-joint-inner-' + n):
        cyl((.295, F + .03, .201), (.295, F + .03, .207), .018, 'st'); bellows((.295, F + .03, .240), (.295, F + .03, .255), .018, .011, folds=2, depth=.002, seg=16)
        cyl((.295, F + .03, .25), (.295, F + .03, .275), .008, 'st'); bolt((.295, F + .03, .262), (0, 0, 1), .011)
    with part('control-arm-front__bushing-rear-' + n):   # hydro bushing on the arm's hex end
        bushing((.372, F + .325, .240), (0, 1, 0), .048, .033, .016, 'bk'); lathe((.372, F + .353, .240), (0, 1, 0), [(0, .0135), (.006, .0135), (.006, 0)], 'st', 6)
    with part('control-arm-front__bracket-' + n):        # lollipop
        ring((.372, F + .301, .240), (.372, F + .349, .240), .042, .0332, 'al', 26)
        plate((.388, F + .325, .310), (1, 0, 0), (0, 0, 1), [(-.036, -.045), (.012, -.050), (.040, .012), (.048, .046), (-.046, .046), (-.044, .0)], .044, 'al', .004)
        box((.392, F + .325, .357), (.125, .075, .012), 'al', bevel=.004)
        for dx in (-.045, .047): bolt((.392 + dx, F + .325, .351), (0, 0, -1), .009)

    with part('tie-rod__inner-' + n):
        ball((.300, F - .092, .236), .0155, 'st'); cyl((.300, F - .092, .236), (.520, F - .108, .236), .0068, 'st')
        cyl((.498, F - .1064, .236), (.508, F - .1071, .236), .012, 'st', seg=6)
    with part('tie-rod__outer-' + n):
        cyl((.508, F - .107, .236), (.575, F - .112, .236), .0115, 'bk'); bar([(.575, F - .112, .236), (.61, F - .114, .236), (.640, F - .115, .236)], [.022, .024, .03], [.021, .020, .022], 'bk', r=.008)
        cyl((.640, F - .115, .224), (.640, F - .115, .250), .0175, 'bk'); bellows((.640, F - .115, .250), (.640, F - .115, .263), .0155, .009, folds=2, depth=.0018, seg=16)
        cyl((.640, F - .115, .26), (.640, F - .115, .295), .0065, 'st'); bolt((.640, F - .115, .283), (0, 0, 1), .0095)
    with part('tie-rod__boot-' + n): bellows((.235, F - .092, .234), (.375, F - .0975, .236), .027, .011, folds=8, depth=.006, seg=18)

    # strut axis: top (.49, F+.03, .80), leaning in by .2 and back by .06 per metre of height
    S = lambda z, dx=0: V((.49 + (.80 - z) * .2 + dx, F + .03 - (.80 - z) * .06, z))
    with part('strut-front__shock-' + n):
        a, b = S(.345), S(.575); cyl(a, b, .0255, 'bk', seg=22); cyl(S(.575), S(.782), .0110, 'st', seg=14)
        lathe(S(.560), S(.6) - S(.5), [(0, .027), (.004, .055), (.007, .066), (.013, .068), (.013, .064), (.010, .054), (.010, .026)], 'bk', 26)   # spring perch
        plate(S(.515) + V((-.0, .031, 0)), (1, 0, 0), (0, 0, 1), [(-.016, -.02), (.016, -.02), (.014, .02), (-.014, .02)], .012, 'bk')               # end link tab
        plate(S(.475) + V((-.030, 0, 0)), (0, 1, 0), (0, 0, 1), [(-.015, -.012), (.015, -.012), (.015, .012), (-.015, .012)], .010, 'bk')           # hose bracket
    with part('strut-front__bump-stop-' + n): bellows(S(.588), S(.745), .020, .024, folds=9, depth=.006, seg=18)
    with part('strut-front__spring-' + n): spring(S(.572, -.006), S(.758, -.002), .0585, .0058, 5.2, 'bk', r_end=.055)
    with part('strut-front__top-mount-' + n):
        a = S(.755); d = S(.9) - S(.8)
        lathe(a, d, [(0, .020), (0, .066), (.008, .068), (.012, .060), (.020, .054), (.030, .050), (.034, .030), (.034, 0)], 'ru', 28); lathe(a + d.normalized() * .024, d, [(0, .052), (.004, .070), (.008, .070), (.010, .05)], 'bk', 26)
        for k in range(3):
            q = S(.793) + V((.055 * math.cos(k * 2.094 + .5), .055 * math.sin(k * 2.094 + .5), 0)); cyl(q - V((0, 0, .012)), q + V((0, 0, .020)), .004, 'st', seg=10); bolt(q + V((0, 0, .008)), (0, 0, 1), .0065)
        bolt(S(.788), d, .0095)

    with part('hub-front__knuckle-' + n):
        ring((.630, F, WZ), (.676, F, WZ), .047, .030, 'ir', 28, .003)
        bar([(.640, F + .004, .392 + HD), (.625, F, .405 + HD), (.600, F, .420 + HD)], [.075, .070, .064], [.035, .055, .075], 'ir', up=(0, 0, 1), r=.012)     # neck to strut clamp
        a, b = S(.375 + HD), S(.458 + HD); ring(a, b, .0365, .0258, 'ir', 24, .003); box(S(.415 + HD) + V((-.040, 0, 0)), (.022, .026, .070), 'ir', bevel=.004)
        cyl(S(.415 + HD) + V((-.042, -.020, 0)), S(.415 + HD) + V((-.042, .020, 0)), .006, 'st'); bolt(S(.415 + HD) + V((-.042, .013, 0)), (0, 1, 0), .009)
        bar([(.640, F, .305 + HD), (.642, F, .285 + HD), (.642, F, .264 + HD)], [.055, .044, .040], [.036, .034, .034], 'ir', up=(0, 1, 0), r=.010)      # lower ball joint eye
        bar([(.648, F - .03, .318 + HD), (.644, F - .07, .305 + HD), (.640, F - .115, .296 + HD)], [.034, .028, .032], [.040, .024, .019], 'ir', r=.008)  # steering arm
        for a in (28, -28):       # caliper carrier ears, behind the axle
            y, z = polar((F, WZ), .092, a); bar([(.645, *polar((F, WZ), .040, a * .8)), (.642, y, z)], .024, .026, 'ir', r=.007, smooth=False); cyl((.630, y, z), (.653, y, z), .015, 'ir')
    with part('hub-front__bearing-' + n):
        ring((.636, F, WZ), (.700, F, WZ), .0365, .016, 'st', 28); lathe((.700, F, WZ), (1, 0, 0), [(0, .036), (.012, .040), (.018, .070), (.047, .070), (.049, .068), (.049, .036), (.060, .0355), (.060, 0)], 'st', 36); lathe((.758, F, WZ), (1, 0, 0), [(0, .030), (.004, .030), (.006, .026), (.008, .024), (.008, 0)], 'bk', 26)
        cyl((.610, F, WZ), (.640, F, WZ), .024, 'st'); bolt((.612, F, WZ), (-1, 0, 0), .017, washer=False)
    with part('hub-front__abs-sensor-' + n):
        cyl((.628, F + .040, WZ + .052), (.655, F + .030, WZ + .040), .0085, 'pl'); tube([(.628, F + .040, WZ + .052), (.60, F + .06, .405), (.565, F + .080, .47), (.50, F + .11, .505), (.462, F + .10, .50)], .0028, 'ru', 8, smooth=True)

# ---- brakes, front 286x22 and rear 276x19, both vented
def disc(c, r, w, hat_r, x1, rin, vanes):
    """Vented disc: two friction rings joined by vanes, plus the hat reaching the wheel face."""
    x0 = x1 - OFF; t = w * .32
    for a in (x0 - w / 2, x0 + w / 2 - t): ring((a, *c), (a + t, *c), r, rin, 'ir', 64, .001)
    for i in range(vanes):
        a = 360 * i / vanes; y, z = polar(c, (r + rin) / 2, a); box((x0, y, z), (w - 2 * t + .001, r - rin - .008, .005), 'ir', R(a, 'X'), 0)
    lathe((x0 + w / 2 - t, *c), (1, 0, 0), [(0, rin + .003), (t, rin + .003), (t + .001, hat_r), (x1 - x0 - w / 2 + t - .003, hat_r), (x1 - x0 - w / 2 + t, hat_r - .003), (x1 - x0 - w / 2 + t, .037), (x1 - x0 - w / 2 + t - .007, .037), (x1 - x0 - w / 2 + t - .007, hat_r - .008), (0, hat_r - .008)], 'ir', 48, closed=True)
    for i in range(5): y, z = polar(c, .060, 90 + 72 * i); cyl((x1 - .003, y, z), (x1 + .0006, y, z), .0068, 'bk', seg=12, ch=.0002)       # wheel bolt holes
    y, z = polar(c, .050, 54); cyl((x1 - .002, y, z), (x1 + .0012, y, z), .0055, 'st', seg=12)
def caliper(c, mid, r, w, x1, piston):
    """Floating caliper: one solid C-section casting over the disc edge, outer radius r + .029 (inside the
    .180 wheel barrel), two fingers on the outboard side. mid = angle of the caliper centre."""
    x0 = x1 - OFF; g = w / 2 + .0125; h = 21; m = 'al'
    a, b = x0 - w / 2 - .0137, x0 + w / 2 + .0137; xi, xo = a - .030, b + .010
    def cs(t, lo): return [(xi, r - .060), (xi, r + t - .013), (xi + .013, r + t), (xo - .009, r + t), (xo, r + t - .010), (xo, lo), (b, lo), (b, r + .004), (a, r + .004), (a, r - .060)]
    lathe((0, c[0], c[1]), (1, 0, 0), cs(.029, r - .026), m, 10, closed=True, up=(0, 0, 1), a0=mid - 19, a1=mid + 19)
    for q in (-1, 1):
        lathe((0, c[0], c[1]), (1, 0, 0), cs(.021, r - .010), m, 3, closed=True, up=(0, 0, 1), a0=mid + q * 21.5 - 3, a1=mid + q * 21.5 + 3)        # lower shoulders at both ends
        arc(c, b, xo - .0004, r - .054, r - .020, mid + q * 11.5 - 6.5, mid + q * 11.5 + 6.5, m, 4, .003)                                      # fingers behind the outer pad
    arc(c, xi + .012, xo - .012, r + .026, r + .0325, mid - 3, mid + 3, m, 3, .002)                                                           # rib across the bridge
    y, z = polar(c, r - .024, mid); cyl((x0 - g - .046, y, z), (x0 - g - .004, y, z), piston + .006, 'al', seg=16, ch=.005)
    y, z = polar(c, r - .006, mid + h * .75); cyl((x0 - g - .030, y, z), (x0 - g - .048, y, z), .004, 'st', seg=10); bolt((x0 - g - .034, y, z), (-1, 0, 0), .006, washer=False)  # bleeder
    y, z = polar(c, r + .005, mid - h * .55); cyl((x0 - g - .052, y, z), (x0 - g - .030, y, z), .0075, 'st', seg=6)                         # hose port
def carrier(c, mid, r, w, x1):
    x0 = x1 - OFF; g = w / 2 + .0125; h = 21
    for q in (-1, 1):
        a = mid + q * (h + 5.5); arc(c, x0 - g - .016, x0 - w / 2 - .003, r - .046, r + .013, a - 3.5, a + 3.5, 'ir', 3, .004); arc(c, x0 - w / 2 - .004, x0 + g - .002, r + .003, r + .013, a - 3.5, a + 3.5, 'ir', 3, .003)
        y, z = polar(c, r - .012, mid + q * (h + 5)); cyl((x0 - g - .040, y, z), (x0 - g - .012, y, z), .0085, 'ru', seg=14); bolt((x0 - g - .040, y, z), (-1, 0, 0), .0065, washer=False)
    arc(c, x0 - g - .018, x0 - g - .006, r - .064, r - .046, mid - h - 9, mid + h + 9, 'ir', 12, .003)
def pads(c, mid, r, w, x1):
    x0 = x1 - OFF
    for q in (-1, 1):
        a = x0 + q * (w / 2 + .0008); arc(c, min(a, a + q * .0075), max(a, a + q * .0075), r - .046, r - .003, mid - 19, mid + 19, 'ru', 12, .001)
        a += q * .0076; arc(c, min(a, a + q * .0045), max(a, a + q * .0045), r - .048, r - .001, mid - 21, mid + 21, 'bk', 12, .001)
def dust_shield(c, r, x, mid, gap):
    arc(c, x, x + .0015, .052, r, mid + gap, mid + 360 - gap, 'bk', 36, .0003); arc(c, x, x + .008, r, r + .0015, mid + gap, mid + 360 - gap, 'bk', 36, .0003)

FC, FM = (F, WZ), 0         # front caliper centred behind the axle
RC, RM = (B, WZ), 172       # rear caliper ahead of the axle
for n in sides():
    with part('brake-front__disc-' + n): disc(FC, .143, .022, .078, FACE, .087, 23)
    with part('brake-front__caliper-' + n): caliper(FC, FM, .143, .022, FACE, .027)
    with part('brake-front__carrier-' + n):
        carrier(FC, FM, .143, .022, FACE)
        for a in (28, -28): y, z = polar(FC, .092, a); bolt((.630, y, z), (-1, 0, 0), .010)
    with part('brake-front__pads-' + n): pads(FC, FM, .143, .022, FACE)
    with part('brake-front__dust-shield-' + n): dust_shield(FC, .147, .667, FM, 38)
    with part('brake-rear__disc-' + n): disc(RC, .138, .019, .088, FACE, .093, 23)
    with part('brake-rear__caliper-' + n): caliper(RC, RM, .138, .019, FACE, .020)
    with part('brake-rear__carrier-' + n): carrier(RC, RM, .138, .019, FACE)
    with part('brake-rear__pads-' + n): pads(RC, RM, .138, .019, FACE)
    with part('brake-rear__dust-shield-' + n): dust_shield(RC, .142, .668, RM, 38)
    with part('handbrake__shoes-' + n):
        for m in (90, 270):
            arc(RC, .712, .738, .074, .0785, m - 62, m + 62, 'ru', 20, .001); arc(RC, .711, .739, .0705, .074, m - 66, m + 66, 'bk', 20, .001); arc(RC, .7235, .7265, .058, .0705, m - 66, m + 66, 'bk', 20, .0005)
        for s in (-1, 1): spring((.731, B + s * .016, WZ + .058), (.731, B + s * .016 + .0, WZ - .058), .0035, .0010, 9, 'st', n=5, sec=3) if s == 1 else None
        box((.725, B, WZ + .066), (.012, .030, .012), 'st'); box((.725, B, WZ - .066), (.014, .034, .014), 'st')
    with part('handbrake__cable-' + n):
        tube([(.012, .24, .405), (.018, .60, .404), (.05, 1.00, .410), (.10, 1.05, .440), (.16, 1.085, .466), (.36, 1.10, .470), (.52, 1.17, .425), (.60, 1.285, .392), (.665, 1.325, .358), (.705, 1.34, .334)], .0042, 'ru', 6, smooth=True, k=3)
        cyl((.62, 1.298, .383), (.655, 1.320, .3625), .007, 'st')
with xf(Matrix()):
    with part('brake-front__wear-sensor-l'):
        y, z = polar(FC, .112, 10); box((.655, y, z), (.008, .012, .010), 'pl'); tube([(.651, y, z), (.635, y + .02, z + .03), (.60, F + .10, .44), (.53, F + .09, .47), (.47, F + .11, .485)], .0022, 'ru', 6, smooth=True)
    with xf(Matrix.Diagonal((-1, 1, 1, 1))), part('brake-rear__wear-sensor-r'):
        y, z = polar(RC, .108, 162); box((.656, y, z), (.008, .012, .010), 'pl'); tube([(.652, y, z), (.630, y - .03, z + .04), (.59, 1.17, .44), (.53, 1.10, .465)], .0022, 'ru', 6, smooth=True)

# ---- steering
with part('steering-rack__housing'):
    y = F - .092; cyl((-.235, y, .234), (.235, y, .234), .0215, 'al', seg=24)
    for x in (-.232, -.12, -.02, .06, .232): ring((x - .008, y, .234), (x + .008, y, .234), .0265, .02, 'al', 24)
    cyl((.150, y - .012, .205), (.178, y + .010, .305), .029, 'al', .024); cyl((.158, y - .045, .232), (.160, y + .03, .236), .019, 'al'); bolt((.158, y - .045, .232), (0, -1, 0), .013, washer=False)
    for x in (-.165, .105):
        box((x, y + .035, .228), (.045, .06, .030), 'al', bevel=.006); cyl((x, y + .045, .208), (x, y + .045, .250), .016, 'ru'); bolt((x, y + .045, .208), (0, 0, -1), .0085)
    for dx, dz in ((-.10, .024), (.13, .026)): tube([(.165, y - .02, .285), (.13, y - .03, .272), (dx, y - .008, .234 + dz)], .004, 'st', 8, smooth=True)
with part('steering-rack__column-joint'):
    y = F - .092; a, b, c = (.180, y + .012, .312), (.325, -1.352, .385), (.315, -.875, .575)
    cyl(a, lerp(a, b, .18), .017, 'st'); ring(lerp(a, b, .20), lerp(a, b, .30), .030, .012, 'ru', 20); cyl(lerp(a, b, .32), b, .011, 'st'); ball(b, .021, 'bk')
    cyl(lerp(b, c, .03), lerp(b, c, .12), .017, 'bk'); cyl(b, c, .010, 'st'); bolt(lerp(b, c, .08), (1, 0, .4), .006)

with part('swaybar-front__bar'):
    L = [(.0, -1.655, .243), (.24, -1.655, .243), (.325, -1.625, .250), (.372, -1.555, .278), (.435, -1.46, .306), (.496, -1.36, .312), (.500, -1.300, .312)]
    tube([(-x, y, z) for x, y, z in L[:0:-1]] + L, .0112, 'bk', 14, bend=.05)
    for s in (1, -1): box((s * .500, -1.300, .312), (.012, .036, .026), 'bk', bevel=.005)
for n in sides():
    c = V((.350, -1.592, .264)); d = (V((.372, -1.555, .278)) - V((.325, -1.625, .250))).normalized()
    with part('swaybar-front__bushing-' + n): ring(c - d * .017, c + d * .017, .021, .0114, 'ru', 20)
    with part('swaybar-front__bracket-' + n):
        ring(c - d * .010, c + d * .010, .0245, .0212, 'bk', 20); bar([c + V((0, 0, .022)), (.372, -1.575, .33), (.395, F - .175, .392)], [.04, .038, .04], .010, 'bk', up=(0, 1, 0), r=.004)
        for s in (-1, 1): bolt(c + V((s * .012, -s * .008, .021)), (0, 0, 1), .0055)
    with part('swaybar-front__end-link-' + n):
        a, b = V((.520, -1.300, .312)), S(.515) + V((-.018, .055, 0))
        cyl(a, b, .0055, 'bk', seg=12)
        for q, e in ((a, V((-1, 0, 0))), (b, V((0, -1, 0)))): ball(q, .0135, 'bk', 14); cyl(q, q + e * .032, .0055, 'st', seg=10); bolt(q + e * .026, e, .0075)

for s, n in ((1, 'l'), (-1, 'r')):
    with part('engine-mount__mount-' + n):
        x = s * .25; y = F + .015
        lathe((x, y, .283), (0, 0, 1), [(0, .040), (.004, .044), (.012, .044), (.016, .038), (.026, .036), (.036, .031), (.042, .026), (.046, .026), (.046, 0)], 'ru', 26); lathe((x, y, .283), (0, 0, 1), [(0, .046), (.010, .046), (.010, 0)], 'al', 26); cyl((x, y, .325), (x, y, .362), .0055, 'st')
        bolt((x, y, .213), (0, 0, -1), .009)
    with part('engine-mount__bracket-' + n):
        a = e2w(s * .128, y, .015); q = V((s * .25, y, .337))
        bar([a, lerp(a, q, .5) + V((0, 0, .012 if s < 0 else .02)), q + V((-s * .02, 0, .008)), q + V((s * .022, 0, .002))], [.085, .062, .052, .046], [.060, .030, .020, .014], 'al', up=(0, 0, 1), r=.006)
        bolt((q.x, q.y, .346), (0, 0, 1), .0095); 
        for dy in (-.034, .034): bar([a + V((0, dy, .02)), lerp(a, q, .75) + V((0, dy * .7, .012))], .007, .036, 'al', r=.003, smooth=False)

with part('underbody-shield__splash-guard'):   # moulded engine splash guard with louvres and the oil drain flap opening
    def sg(u, v):
        z = interp(v, [(-1.90, .205), (-1.72, .172), (-1.55, .158), (-1.355, .158)]); w = interp(v, [(-1.90, .42), (-1.70, .40), (-1.355, .345)])
        z += .012 * max(0, (abs(u) - .85) / .15) + (.005 if abs(abs(u) - .5) < .09 else 0); return (u * w, v, z)
    sheet(sg, [i / 10 * s for s, r in ((-1, (10, 9, 8.5, 6, 5.8, 4.2, 4, 2)), (1, (0, 2, 4, 4.2, 5.8, 6, 8.5, 9, 10))) for i in r], [-1.90, -1.84, -1.72, -1.68, -1.66, -1.62, -1.60, -1.56, -1.54, -1.50, -1.45, -1.40, -1.355], .003, 'pl', keep=lambda u, v: not (abs(u) < .4 and (-1.68 < v < -1.66 or -1.62 < v < -1.60 or -1.56 < v < -1.54)))
    for x in (-.33, 0, .33): bolt((x, -1.372, .1565), (0, 0, -1), .007, 'bk', .004)
    for x in (-.36, .36): bolt((x, -1.80, .186), (0, 0, -1), .007, 'bk', .004)

with xf(T(0, 0, -.0085)), part('subframe-front__reinforcement-plate'):       # bolted shear plate under the sump: subframe to body, with the drain opening
    Y0, Y1 = -1.330, -.885
    ex = lambda v: interp(v, [(Y0, .255), (-1.20, .275), (-1.13, .300), (-1.05, .305), (Y1, .310)])
    def rp(u, v):
        z = .1745 + .0045 * (ss_(.0, .012, abs(v + 1.02) - .006) - 1) + .0045 * (ss_(.0, .012, abs(v + .94) - .006) - 1) * (1 if abs(u) < .85 else 0) + .004 * ss_(.93, 1, abs(u)) + .005 * ss_(-1.315, Y0, v) * 0
        return (u * ex(v), v, z)
    us = sorted(set([-1, -.94, -.86, -.84, -.62, -.44, -.22, .22, .44, .62, .84, .86, .94, 1])); vs = [Y0, -1.315, -1.26, -1.205, -1.165, -1.085, -1.045, -1.034, -1.022, -1.018, -1.006, -.99, -.965, -.954, -.942, -.938, -.926, -.91, Y1]
    sheet(rp, us, vs, .003, 'gc', keep=lambda u, v: not (-.44 < u < -.0 and -1.205 < v < -1.085 or 0 < u < .22 and -1.205 < v < -1.165))
    for s in (1, -1):
        bar([(s * .285, -.950, .1755), (s * .355, -.955, .1765), (s * .470, -.965, .186), (s * .500, -.968, .190)], [.115, .100, .080, .060], .0045, 'gc', up=(0, 0, 1), r=.0015)
        for x, y in ((.375, -.955), (.462, -.962)): cyl((s * x, y, .180), (s * x, y, .262 if x < .4 else .30), .011, 'bk', seg=12); bolt((s * x, y, .1755 if x < .4 else .1815), (0, 0, -1), .0105)
        bar([(s * .270, -1.085, .180), (s * .345, -1.155, .186), (s * .375, -1.205, .190)], [.05, .036, .03], .005, 'gc', r=.0015) if 0 else None
        for x in (.225, .130): bolt((s * x, -1.312, .1725), (0, 0, -1), .0090)
        loop_bead((s * .19, -1.115, .1730), .034, .060, .012, .004, 'gc', p=4)
        cyl((s * .225, -1.312, .172), (s * .225, -1.312, .205), .010, 'bk', seg=12)

# =====================================================================  DRIVELINE
GX = lambda y: CX - (y + .91) * .0145          # gearbox axis drifts to the car centre and drops 3.5 deg
GZ = lambda y: CZ - (y + .91) * .055
with part('sump__pan'):
    with xf(ENG):
        yloft([(-1.512, -.005, -.062, .285, .012, .006), (-.918, -.005, -.062, .285, .012, .006)], 'al')
        for i in range(8):
            for s in (-.140, .130): bolt((s, -1.49 + i * .08, -.068), (0, 0, -1), .006, h=.005)
    def ring_at(z, x, y0, y1, w, r): return [(x + a, (y0 + y1) / 2 + b, z) for a, b in rrect(w, y1 - y0, r, 5)]
    tilt = lambda y0, y1, w, r: [tuple(e2w(-.005 + a, (y0 + y1) / 2 + b, -.066)) for a, b in rrect(w, y1 - y0, r, 5)]
    loft([tilt(-1.508, -.922, .268, .02), ring_at(.292, -.005, -1.495, -.925, .235, .04), ring_at(.284, -.005, -1.48, -.93, .20, .05)], 'al')     # shallow front half over the rack
    loft([ring_at(.300, -.005, -1.285, -.935, .245, .035), ring_at(.262, -.005, -1.275, -.945, .240, .035), ring_at(.196, -.005, -1.255, -.965, .220, .035), ring_at(.188, -.005, -1.247, -.973, .204, .035)], 'al')   # bowl behind the axle
    for x in (-.075, -.040, -.005, .030, .065): box((x, -1.11, .1875), (.005, .235, .008), 'al', bevel=.0015)
    for y in (-1.21, -1.15, -1.09, -1.03):
        for s in (1, -1): box((-.005 + s * .1175, y, .243), (.012, .005, .085), 'al', R(s * 7, 'Y'), .0015)
    for y in (-1.46, -1.40, -1.34): box((-.005, y, .2835), (.17, .005, .012), 'al', bevel=.0015)
with part('sump__drain-plug'): bolt((-.066, -1.150, .188), (0, 0, -1), .0125, 'st', .008)
with part('sump__dipstick'):
    tube([(.108, -1.24, .262), (.178, -1.255, .335), (.210, -1.265, .420), (.300, -1.302, .500), (.345, -1.335, .600), (.350, -1.365, .730)], .0055, 'bk', 10, smooth=True); ring((.350, -1.365, .730), (.350, -1.365, .748), .010, .004, 'pl', 14)
with part('sensors__oil-level'):
    lathe((.040, -1.13, .188), (0, 0, -1), [(0, .034), (.004, .034), (.005, .028), (.014, .026), (.016, .024), (.016, 0)], 'pl', 24); box((.072, -1.13, .182), (.022, .018, .012), 'pl')
    for k in range(3): bolt((.040 + .030 * math.cos(k * 2.1), -1.13 + .030 * math.sin(k * 2.1), .184), (0, 0, -1), .004, h=.004)

with part('gearbox__bellhousing'):
    y0 = -.912; p = (GX(y0), y0, GZ(y0))
    lathe(p, (0, 1, 0), [(0, .160), (0, .176), (.012, .176), (.014, .168), (.07, .160), (.13, .128), (.178, .108), (.178, .040), (.170, .040), (.170, .100), (.12, .120), (.062, .152), (.012, .160)], 'gb', 40, closed=True)
    for a in range(0, 360, 30):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); q = V((p[0] + .176 * c, y0, p[2] + .176 * s)); cyl(q, q + V((0, .022, 0)), .012, 'gb', seg=12); bolt(q + V((0, .022, 0)), (0, 1, 0), .0075)
        bar([(p[0] + .166 * c, y0 + .02, p[2] + .166 * s), (p[0] + .158 * c, y0 + .075, p[2] + .158 * s), (p[0] + .112 * c, y0 + .172, p[2] + .112 * s)], .005, .014, 'gb', up=(c, 0, s), r=.0015, res=3)
with part('gearbox__case'):
    S2 = [(-.736, .205, .222, .05), (-.60, .198, .215, .05), (-.52, .188, .205, .05), (-.44, .170, .190, .05)]
    yloft([(y, GX(y), GZ(y) - .006, w, h, r) for y, w, h, r in S2], 'gb', 5)
    yloft([(y, GX(y), GZ(y) - .002, w, h, r) for y, w, h, r in ((-.425, .168, .186, .05), (-.36, .150, .172, .05), (-.30, .110, .125, .045), (-.262, .092, .096, .044))], 'gb', 5)
    for y, w, h in ((-.734, .222, .240), (-.4325, .188, .208)):
        yloft([(y - .008, GX(y), GZ(y) - .004, w, h, .055), (y + .008, GX(y), GZ(y) - .004, w, h, .055)], 'gb', 5)
        for i in range(10):
            a = 2 * math.pi * i / 10 + .3; bolt((GX(y) + w * .46 * math.copysign(abs(math.cos(a)) ** .6, math.cos(a)), y + .008, GZ(y) - .004 + h * .46 * math.copysign(abs(math.sin(a)) ** .6, math.sin(a))), (0, 1, 0), .006, washer=False)
    for y in (-.69, -.645, -.60, -.555, -.51, -.47):     # casting ribs round the case
        w, h = interp(y, [(a, b) for a, b, *_ in S2]), interp(y, [(a, c) for a, _, c, _ in S2]); yloft([(y - .0025, GX(y), GZ(y) - .006, w + .012, h + .012, .055), (y + .0025, GX(y), GZ(y) - .006, w + .012, h + .012, .055)], 'gb', 5)
    for x in (-.06, -.02, .02, .06): bar([(GX(-.7) + x, -.725, GZ(-.7) - .118), (GX(-.45) + x * .85, -.445, GZ(-.45) - .102)], .005, .012, 'gb', r=.0015, smooth=False)
    for y in (-.395, -.355, -.315): w = interp(y, [(-.425, .168), (-.36, .150), (-.30, .110)]); yloft([(y - .0025, GX(y), GZ(y) - .002, w + .010, w * 1.13 + .010, .05), (y + .0025, GX(y), GZ(y) - .002, w + .010, w * 1.13 + .010, .05)], 'gb', 5)
    ring((GX(-.27), -.268, GZ(-.27)), (GX(-.25), -.246, GZ(-.25)), .040, .024, 'gb', 24)
with part('gearbox__drain-plug'): bolt((GX(-.56) + .0, -.56, GZ(-.56) - .117), (0, 0, -1), .013, 'st', .007)
with part('gearbox__fill-plug'): bolt((GX(-.58) - .102, -.58, GZ(-.58) - .02), (-1, 0, 0), .013, 'st', .007)
with part('gearbox__reverse-switch'): cyl((GX(-.47) + .088, -.47, .385), (GX(-.47) + .115, -.47, .388), .010, 'st'); cyl((GX(-.47) + .112, -.47, .388), (GX(-.47) + .135, -.47, .39), .008, 'pl')
with part('gearbox__output-flange'):
    p = V((GX(-.24), -.248, GZ(-.24))); cyl(p, p + V((0, .038, 0)), .021, 'st'); 
    for k in range(3): a = math.radians(90 + 120 * k); d = V((math.cos(a), 0, math.sin(a))); bar([p + V((0, .031, 0)), p + V((0, .031, 0)) + d * .048], [.040, .026], .012, 'st', up=(0, 1, 0), r=.004, smooth=False); cyl(p + d * .048 + V((0, .025, 0)), p + d * .048 + V((0, .037, 0)), .015, 'st')

YM = -.345
with part('gearbox-mount__crossmember'):
    y = YM; bar([(-.255, y, .1960), (-.200, y, .1960), (-.152, y, .2160), (-.10, y, .236), (.10, y, .236), (.152, y, .2160), (.195, y, .1960), (.2385, y, .1960)], [.090, .090, .080, .072, .072, .080, .090, .090], [.006, .008, .016, .020, .020, .016, .008, .006], 'gc', r=.003)
    for s in (1, -1):
        for dy in (-.028, .028): bolt((-.2325 if s < 0 else .2220, y + dy, .1930), (0, 0, -1), .0070)
        for dy in (-.030, .030): bar([(s * .165, y + dy, .206), (s * .10, y + dy, .2245), (0, y + dy, .2255)], .006, .012, 'gc', r=.002)
        loop_bead((s * .052, y, .2260), .024, .024, .008, .003, 'gc')
for s, n in ((1, 'l'), (-1, 'r')):
    with part('gearbox-mount__mount-' + n):
        x = s * .052; y = YM; lathe((x, y, .246), (0, 0, 1), [(0, .024), (.004, .026), (.010, .022), (.022, .022), (.028, .026), (.032, .024)], 'ru', 20); cyl((x, y, .226), (x, y, .290), .005, 'st'); bolt((x, y, .226), (0, 0, -1), .0085); lathe((x, y, .276), (0, 0, 1), [(0, .029), (.004, .029)], 'st', 20)

# clutch, inside the bellhousing (visible when the housing is hidden)
Yb = -.912; pc = lambda y: V((GX(y), y, GZ(-.90)))
with part('clutch__flywheel'):
    lathe(pc(-.908), (0, 1, 0), [(0, .035), (0, .128), (.004, .134), (.012, .134), (.012, .128), (.026, .126), (.026, .070), (.018, .064), (.018, .035)], 'ir', 48, closed=True); ring(pc(-.906), pc(-.895), .1375, .1335, 'st', 72)
    for i in range(8): a = i * math.pi / 4; bolt(pc(-.890) + V((.048 * math.cos(a), 0, .048 * math.sin(a))), (0, 1, 0), .007)
with part('clutch__disc'):
    ring(pc(-.8815), pc(-.8735), .114, .074, 'ru', 48); ring(pc(-.879), pc(-.876), .080, .020, 'st', 36); ring(pc(-.888), pc(-.860), .020, .012, 'st', 24)
    for i in range(6): a = i * math.pi / 3; q = pc(-.8775) + V((.048 * math.cos(a), 0, .048 * math.sin(a))); t = V((-math.sin(a), 0, math.cos(a))); spring(q - t * .014, q + t * .014, .007, .0018, 3.5, 'st', n=6, sec=4)
with part('clutch__pressure-plate'):
    lathe(pc(-.873), (0, 1, 0), [(0, .072), (0, .118), (.012, .118), (.012, .072)], 'ir', 40, closed=True); lathe(pc(-.880), (0, 1, 0), [(0, .134), (.004, .134), (.006, .124), (.030, .112), (.034, .088), (.031, .088), (.027, .110), (.003, .122), (0, .124)], 'bk', 40, closed=True)
    for i in range(14): a = i * math.pi / 7; c = V((math.cos(a), 0, math.sin(a))); bar([pc(-.848) + c * .098, pc(-.842) + c * .030], [.026, .007], .0022, 'st', up=(0, 1, 0), r=.0008, smooth=False)
with part('clutch__release-bearing'): ring(pc(-.840), pc(-.822), .034, .021, 'st', 28); ring(pc(-.826), pc(-.790), .027, .020, 'pl', 24)
with part('clutch__release-lever'): p = pc(-.812); bar([p + V((-.075, .018, .0)), p + V((-.03, .004, .0)), p + V((.03, .004, 0)), p + V((.108, -.002, -.020))], [.024, .05, .05, .022], [.010, .008, .008, .012], 'bk', up=(0, 0, 1), r=.003)
with part('clutch__slave-cylinder'):
    a = V((.122, -.795, .352)); b = V((.150, -.700, .345)); cyl(lerp(a, b, .25), b, .0165, 'al'); cyl(a, lerp(a, b, .25), .006, 'st'); bellows(lerp(a, b, .05), lerp(a, b, .27), .008, .014, folds=3, depth=.002, seg=14)
    plate(lerp(a, b, .35), (0, 0, 1), (1, 0, .0), [(-.036, -.014), (.036, -.014), (.036, .014), (-.036, .014)], .008, 'al'); bolt(lerp(a, b, .85), (.6, .2, .6), .005, washer=False)
with part('clutch__hydraulic-line'): tube([(.150, -.700, .345), (.152, -.672, .355), (.178, -.73, .42), (.192, -.80, .455), (.222, -.872, .510), (.262, -.874, .565), (.268, -.850, .585)], .0045, 'ru', 8, smooth=True)

with part('shifter-linkage__selector-rod'): tube([(GX(-.25), -.262, .390), (.004, -.238, .412), (.004, -.14, .414), (0, .02, .406)], .0065, 'st', 10, bend=.03); 
with part('shifter-linkage__joint'): cyl((GX(-.26), -.290, .386), (GX(-.26), -.245, .388), .012, 'st'); cyl((GX(-.26) - .016, -.252, .388), (GX(-.26) + .016, -.252, .388), .005, 'bk')
with part('shifter-linkage__carrier'):
    bar([(.030, -.275, .418), (.030, -.10, .425), (.024, .0, .425), (0, .045, .425), (0, .13, .425)], [.018, .018, .03, .05, .022], [.018, .014, .016, .018, .014], 'al', r=.004)
    ring((0, .025, .410), (0, .025, .440), .034, .020, 'al', 24)
with part('shifter-linkage__carrier-bushing'): bushing((0, .143, .425), (0, 1, 0), .030, .017, .007, 'ru'); bushing((.030, -.285, .418), (1, 0, 0), .024, .014, .006, 'ru')
with part('shifter-linkage__lever-ball'): ball((0, .025, .425), .019, 'pl', 18); cyl((0, .022, .398), (0, .030, .455), .006, 'st')

P0, P1, P2 = V((0, -.205, GZ(-.21))), V((0, .455, .322)), V((0, 1.098, .327))     # guibo, centre bearing, diff flange
with part('propshaft__guibo'):
    d = (P1 - P0).normalized(); c = P0 + d * .014; x, y, _ = frame(d); pts = []
    def lobes(k, r0, r1): return [(math.cos(a) * r, math.sin(a) * r) for a, r in ((2 * math.pi * i / 48, r0 + (r1 - r0) * (.5 + .5 * math.cos(6 * (2 * math.pi * i / 48 - math.pi / 2)))) for i in range(48))]
    out = lobes(0, .056, .066); inn = [(a * .42, b * .42) for a, b in lobes(0, .062, .062)]
    bm = bmesh.new(); q = lambda p, h: bm.verts.new(c + x * p[0] + y * p[1] + d * h); h = .015
    L = [[q(p, -h) for p in inn], [q((p[0] * .95, p[1] * .95), -h) for p in out], [q(p, -h * .7) for p in out], [q(p, h * .7) for p in out], [q((p[0] * .95, p[1] * .95), h) for p in out], [q(p, h) for p in inn]]
    for i in range(6):
        for j in range(48): bm.faces.new((L[i][j], L[i][(j + 1) % 48], L[(i + 1) % 6][(j + 1) % 48], L[(i + 1) % 6][j]))
    emit(bm, 'ru')
    for k in range(6): a = math.pi / 2 + k * math.pi / 3; q = c + (x * math.cos(a) + y * math.sin(a)) * .048; ring(q - d * .0165, q + d * .0165, .0115, .006, 'st', 16)
with part('propshaft__guibo-bolts'):
    for k in range(6):
        a = math.pi / 2 + k * math.pi / 3; q = c + (x * math.cos(a) + y * math.sin(a)) * .048; s = 1 if k % 2 else -1
        cyl(q - d * .030, q + d * .030, .0055, 'st', seg=10); bolt(q + d * s * .0285, d * s, .009); bolt(q - d * s * .0285, -d * s, .009)
with part('propshaft__shaft-front'):
    a = c + d * .024
    for k in range(3): w = math.pi / 2 + math.pi / 3 + k * 2 * math.pi / 3; r = (x * math.cos(w) + y * math.sin(w)); bar([a, a + r * .048], [.042, .026], .011, 'bk', up=d, r=.004, smooth=False); cyl(a + r * .048 - d * .006, a + r * .048 + d * .005, .015, 'bk')
    e = P1 - d * .045; lathe(a - d * .004, d, [(0, .020), (.012, .026), (.05, .0315), ((e - a).length - .06, .0315), ((e - a).length - .03, .022), ((e - a).length + .03, .017)], 'bk', 26)
with part('propshaft__centre-bearing'):
    ring(P1 - d * .012, P1 + d * .012, .031, .0175, 'st', 28); lathe(P1 - d * .010, d, [(0, .031), (0, .044), (.004, .050), (.016, .050), (.020, .044), (.020, .031)], 'ru', 28, closed=True); ring(P1 - d * .013, P1 + d * .013, .055, .049, 'al', 26)
    bar([(-.098, P1.y, .392), (-.072, P1.y, .385), (-.052, P1.y, .345)], .034, .009, 'al', up=(0, 1, 0), r=.003); bar([(.098, P1.y, .392), (.072, P1.y, .385), (.052, P1.y, .345)], .034, .009, 'al', up=(0, 1, 0), r=.003)
    for s in (1, -1): bolt((s * .086, P1.y, .383), (0, 0, -1), .0075)
with part('propshaft__clamping-sleeve'): d2 = (P2 - P1).normalized(); lathe(P1 + d2 * .020, d2, [(0, .024), (.004, .027), (.024, .027), (.028, .024)], 'st', 6)
with part('propshaft__shaft-rear'):
    L2 = (P2 - P1).length; lathe(P1 + d2 * .044, d2, [(0, .017), (.02, .017), (.022, .024), (.05, .024)], 'st', 24)
    uj = P1 + d2 * .115; box(P1 + d2 * .100, (.044, .030, .020), 'bk', bevel=.004); cyl(uj - V((.026, 0, 0)), uj + V((.026, 0, 0)), .010, 'st'); cyl(uj - V((0, 0, .026)), uj + V((0, 0, .026)), .010, 'st'); box(uj + d2 * .016, (.020, .030, .046), 'bk', bevel=.004)
    lathe(uj + d2 * .026, d2, [(0, .022), (.014, .0315), (L2 - .225, .0315), (L2 - .205, .020)], 'bk', 28); box(P1 + d2 * .30, (.024, .032, .003), 'st', T() @ R(0, 'X'))
    u2 = P2 - d2 * .040; cyl(u2 - V((.026, 0, 0)), u2 + V((.026, 0, 0)), .010, 'st'); cyl(u2 - V((0, 0, .026)), u2 + V((0, 0, .026)), .010, 'st'); box(u2 - d2 * .016, (.044, .030, .020), 'bk', bevel=.004); box(u2 + d2 * .016, (.020, .030, .046), 'bk', bevel=.004)
    lathe(P2 - d2 * .012, d2, [(0, .030), (.002, .047), (.010, .047), (.010, 0)], 'bk', 26)

# =====================================================================  EXHAUST
EP = {1: [CYL[0], CYL[1], CYL[2]], 2: [CYL[3], CYL[4], CYL[5]]}
CAT = {1: (V((-.316, -1.235, .425)), V((-.300, -1.165, .290))), 2: (V((-.325, -.985, .412)), V((-.310, -.945, .262)))}
for k, ys in EP.items():
    a, b = CAT[k]; dc = (b - a).normalized()
    with part('exhaust-front__manifold-' + ('front' if k == 1 else 'rear')):
        for y in ys:
            p = e2w(-.128, y, .275); q = p + V((-.052, 0, -.030)); m = V((-.322, (y + a.y) / 2, .485))
            sweep(fillet([p, q, m, a + V((0, (y - a.y) * .15, .028)), a + dc * .01], .05, 5), circ(.0205, 14), 'st')
            with xf(ENG): plate((-.130, y, .275), (0, 1, 0), (0, 0, 1), [(-.043, -.012), (-.020, -.030), (.020, -.030), (.043, -.012), (.043, .012), (.020, .030), (-.020, .030), (-.043, .012)], .009, 'ir')
            for s in (-1, 1): bolt(e2w(-.135, y + s * .035, .275), e2w(-1, 0, 0) - e2w(0, 0, 0), .0065, 'cu')
        lathe(a - dc * .012, dc, [(0, .030), (.022, .048), ((b - a).length - .012, .048), ((b - a).length + .012, .030), ((b - a).length + .03, .024)], 'st', 30)
        ring(a + dc * .030, a + dc * .034, .050, .046, 'st', 30); ring(b - dc * .036, b - dc * .032, .050, .046, 'st', 30)
    with part('exhaust-front__manifold-gasket-' + ('front' if k == 1 else 'rear')), xf(ENG):
        yy = ys[1]; plate((-.1245, yy, .275), (0, 1, 0), (0, 0, 1), [(-.136, -.034), (.136, -.034), (.136, .036), (-.136, .036)], .0016, 'hs', 0)
    for t, nm, side in ((0, 'pre', a + V((-.010, -.045, -.006))), (1, 'post', b + V((.028, .006, .012)))):
        with part(f'sensors__lambda-{nm}-{"front" if k == 1 else "rear"}'):
            o = V((-.35, -.9, .25)).normalized() if t == 0 else V((.8, .35, 0)).normalized(); cyl(side, side + o * .018, .009, 'st'); lathe(side + o * .018, o, [(0, .011), (.012, .011)], 'st', 6); cyl(side + o * .028, side + o * .068, .0078, 'st'); tube([side + o * .066, side + o * .10 + V((0, 0, .03)), side + V((-.02 if t == 0 else .04, .02, .16))], .0025, 'ru', 6, smooth=True)
FL = [V((-.265, -.530, .1675)), V((-.200, -.530, .1675))]
for i, k in enumerate((1, 2)):
    b = CAT[k][1]; dc = (b - CAT[k][0]).normalized(); q = FL[1 - i]      # the front cat feeds the inner pipe, the rear cat the outer one, so they never cross
    path = [b + dc * .012, b + dc * .045, (-.232, -1.040, .214), (q.x, -.930, .212), (q.x, -.800, .180), q] if k == 1 else [b + dc * .012, b + dc * .035, (q.x - .010, -.868, .205), (q.x, -.760, .176), q]
    with part('exhaust-front__downpipe-' + ('front' if k == 1 else 'rear')):
        tube(path, .0225, 'ex', 16, bend=.06); lathe(q - V((0, .012, 0)), (0, 1, 0), [(0, .0226), (.004, .0285), (.012, .0285), (.012, .0226)], 'ex', 20, closed=True)
        plate(q - V((0, .005, 0)), (1, 0, 0), (0, 0, 1), [(.0315 * math.cos(t * math.pi / 8), .0305 * math.sin(t * math.pi / 8)) for t in range(16)], .008, 'rc')
    with part('exhaust-mid__flange-gasket-' + ('front' if k == 1 else 'rear')): ring(q + V((0, -.001, 0)), q + V((0, .001, 0)), .029, .0225, 'cu', 20, .0003)
CANS = {.047: FL[1], -.055: FL[0]}      # inner pipe -> left can, outer pipe -> right can
with part('exhaust-mid__pipes'):
    for x, q in CANS.items():
        plate(q + V((0, .005, 0)), (1, 0, 0), (0, 0, 1), [(.0315 * math.cos(t * math.pi / 8), .0305 * math.sin(t * math.pi / 8)) for t in range(16)], .008, 'rc')
        lathe(q + V((0, .009, 0)), (0, 1, 0), [(0, .0226), (0, .0275), (.012, .0275), (.018, .0226)], 'ex', 20, closed=True)
        for s in (-1, 1): bolt(q + V((0, .009, s * .024)), (0, 1, 0), .0055, 'cu')
    tube([FL[1], (-.200, -.350, .168), (-.190, -.285, .170), (-.110, -.222, .184), (-.010, -.165, .197), (.040, -.128, .203), (.047, -.090, .204)], .0225, 'ex', 16, bend=.05, k=5)
    tube([FL[0], (-.265, -.300, .168), (-.250, -.215, .171), (-.190, -.155, .177), (-.095, -.118, .200), (-.058, -.100, .204), (-.055, -.080, .204)], .0225, 'ex', 16, bend=.05, k=5)
    bar([(-.284, -.500, .1675), (-.181, -.500, .1675)], .012, .006, 'ex', r=.002, smooth=False)       # tie between the pipes
    # rear of the cans: over the braces, then the S-bend into the resonator
    tube([(.047, .225, .206), (.047, .270, .215), (.036, .335, .224), (.032, .505, .224), (.028, .585, .214), (.050, .640, .206), (.098, .672, .204), (.108, .720, .204)], .0220, 'ex', 16, bend=.045, k=5)
    tube([(-.055, .225, .206), (-.055, .270, .215), (-.045, .335, .224), (-.040, .505, .224), (-.042, .595, .214), (-.020, .655, .206), (.030, .690, .204), (.045, .730, .204)], .0220, 'ex', 16, bend=.045, k=5)
def osec(c, w, h, k, ax=(1, 0, 0), n=9, p=2.6):
    c, ax = V(c), V(ax); o = []
    for i in range(4 * n): t = 2 * math.pi * i / (4 * n); f = lambda q: math.copysign(abs(q) ** (2 / p), q); o.append(c + ax * (w / 2 * k * f(math.cos(t))) + V((0, 0, h / 2 * k * f(math.sin(t)))))
    return o
with part('exhaust-mid__front-silencers'):      # two slim cans side by side behind the gearbox
    for x in CANS:
        pr = [(-.108, .50), (-.092, .60), (-.070, .93), (-.062, 1), (-.052, 1.035), (-.044, 1)] + [q for y in (.02, .085, .15) for q in ((y - .012, 1), (y, 1.035), (y + .012, 1))] + [(.194, 1), (.200, 1.03), (.208, 1), (.216, .93), (.240, .56), (.252, .50)]
        loft([osec((x, y, .205), .092, .086, k, n=6) for y, k in pr], 'si')
RA, RB = V((.075, .712, .205)), V((.108, .892, .205))       # resonator axis
RD = (RB - RA).normalized(); RX = V((RD.y, -RD.x, 0)).normalized()
with part('exhaust-mid__resonator'):
    L = (RB - RA).length; loft([osec(RA + RD * d, .172, .094, k, RX) for d, k in ((-.004, .86), (-.002, .97), (.000, 1.025), (.008, 1.025), (.010, .99), (.016, 1), (L - .016, 1), (L - .010, .99), (L - .008, 1.025), (L, 1.025), (L + .002, .97), (L + .004, .86))], 'ex')
    bead([RA + RD * .02 + V((0, 0, .0465)), RB - RD * .02 + V((0, 0, .0465))], .012, .002, 'ex', dn=(0, 0, 1), smooth=False)
# two rear pipes: under the axle, then out to the left into the rear silencer
RPI = [RB - RD * .01 - RX * .033, (.092, 1.000, .197), (.136, 1.120, .180), (.1450, 1.205, .172), (.1235, 1.335, .171), (.152, 1.425, .173), (.226, 1.518, .182), (.310, 1.590, .205), (.360, 1.650, .238), (.380, 1.715, .258)]
RPO = [RB - RD * .01 + RX * .033, (.168, 1.000, .197), (.199, 1.120, .180), (.2070, 1.205, .172), (.1855, 1.325, .171), (.210, 1.392, .173), (.272, 1.468, .182), (.362, 1.545, .205), (.418, 1.612, .238), (.440, 1.705, .258)]
RP = RPO
with part('exhaust-mid__rear-pipe'):
    for P in (RPI, RPO):
        tube(P, .0222, 'ex', 18, smooth=True, k=5); a = V(P[0]); d = (V(P[1]) - a).normalized(); ring(a + d * .012, a + d * .019, .0262, .0220, 'ex', 20)
with part('exhaust-mid__clamp'):
    for P in (RPI, RPO):
        a, b = V(P[-3]), V(P[-2]); dd = (b - a).normalized(); c = lerp(a, b, .55); ring(c - dd * .016, c + dd * .016, .0256, .0220, 'ex', 24); e = V((-dd.y, dd.x, 0)).normalized(); u = dd.cross(e) * (1 if dd.cross(e).z < 0 else -1)
        q = c + u * .0290; box(q, (.018, .020, .011), 'ex'); cyl(q - e * .016, q + e * .016, .004, 'st', seg=8); bolt(q + e * .014, e, .0055)
def hanger(p, h=.034, ax=(1, 0, 0)):        # rubber loop with its thick lower lobe
    p, ax = V(p), V(ax); sweep([p + ax * (math.cos(a) * .015) + V((0, 0, h / 2 + math.sin(a) * h * .62)) for a in (2 * math.pi * i / 20 for i in range(21))], circ(.0065, 10), 'ru')
with part('exhaust-mid__hanger-bracket'):       # hook between the two pipes, hung from the rear tube of the axle carrier; and the gearbox-side support
    bar([(.250, 1.520, .1985), (.268, 1.500, .2005), (.290, 1.478, .1985)], .026, .005, 'bk', r=.002); tube([(.268, 1.502, .200), (.268, 1.520, .235), (.268, 1.548, .243)], .005, 'bk', 10, bend=.012)
    tube([(.268, 1.548, .286), (.268, 1.520, .292), (.268, 1.516, .348)], .005, 'bk', 10, bend=.012)
    bar([(-.105, -.268, .232), (-.030, -.262, .222), (.075, -.262, .222), (.140, -.268, .232)], .030, .010, 'gc', r=.003); bar([(.012, -.250, .222), (.012, -.175, .214)], .055, .005, 'gc', r=.002, smooth=False)
with part('exhaust-mid__rubber-mounts'):
    hanger((.268, 1.538, .247)); lathe((-.02, -.262, .218), (0, 0, -1), [(0, .016), (.004, .018), (.010, .018), (.014, .014), (.014, 0)], 'ru', 16)
# ---- rear silencer: two pressed half shells with a welded seam all round, cut away for the tyre
SO = [(1.688, 0.359, 0.490, 0.60), (1.696, 0.343, 0.512, 0.80), (1.712, 0.331, 0.519, 0.94), (1.740, 0.324, 0.531, 1.00), (1.790, 0.319, 0.544, 1.00), (1.835, 0.316, 0.568, 1.00), (1.880, 0.314, 0.590, 1.00), (1.925, 0.313, 0.612, 1.00), (1.965, 0.313, 0.626, 1.00), (2.010, 0.314, 0.631, 1.00), (2.050, 0.317, 0.630, 1.00), (2.074, 0.324, 0.624, 0.95), (2.090, 0.337, 0.612, 0.82), (2.100, 0.359, 0.592, 0.58)]
def so(y, j): return interp(y, [(r[0], r[j]) for r in SO])
SZ, SH = .306, .184
with part('exhaust-rear__silencer'):
    ys = [r[0] for r in SO[:3]]; r0, rib = 1.745, .0385; secs = []
    for i in range(9):
        c = r0 + rib * i
        for d, e in ((-.0145, 0), (-.006, .0045), (.002, .0058), (.010, .0045)): ys.append(c + d); secs.append((c + d, e))
    ys = sorted(set([y for y in ys if y < 2.062] + [r[0] for r in SO[-3:]])); E = dict(secs); QS = []
    for y in ys:
        a, b, k, e = so(y, 1), so(y, 2), so(y, 3), E.get(y, 0); w = b - a; h = SH * k + 2 * e; o = []
        for i in range(36):
            t = 2 * math.pi * i / 36; f = lambda q, p: math.copysign(abs(q) ** p, q); o.append(((a + b) / 2 + (w / 2 - .004 + e * .5) * f(math.cos(t), .62), y, SZ + h / 2 * f(math.sin(t), .74)))
        QS.append(o)
    loft(QS, 'si')
    L = [(a, y) for y, a, b, k in SO] + [(b, y) for y, a, b, k in SO[::-1]]; n = len(L); bm = bmesh.new(); R0 = []        # seam flange
    for i in range(n):
        t = (V(L[(i + 1) % n]) - V(L[i - 1])).normalized(); q = V((-t.y, t.x)); q = q if (V(L[i]) + q - V(((so(L[i][1], 1) + so(L[i][1], 2)) / 2, 1.9))).length > (V(L[i]) - V(((so(L[i][1], 1) + so(L[i][1], 2)) / 2, 1.9))).length else -q
        R0.append([bm.verts.new((L[i][0] + q.x * d, L[i][1] + q.y * d, SZ + z)) for d, z in ((-.012, -.0032), (.0085, -.0032), (.0105, 0), (.0085, .0032), (-.012, .0032))])
    for i in range(n):
        for j in range(5): bm.faces.new((R0[i][j], R0[i][(j + 1) % 5], R0[(i + 1) % n][(j + 1) % 5], R0[(i + 1) % n][j]))
    emit(bm, 'si')
    for x in (.380, .440): ring((x, 1.684, .260), (x, 1.703, .266), .0270, .0220, 'si', 20)
    for x in (.470, .553): cyl((x, 2.070, .317), (x, 2.112, .317), .0265, 'ex', seg=24); ring((x, 2.084, .317), (x, 2.094, .317), .0310, .0262, 'ex', 24)     # stubs into the shell's chrome tips
    for x, d in ((.392, -1), (.622, 1)): tube([(x - d * .012, 2.055, .366), (x, 2.095, .372), (x, 2.138, .372)], .005, 'bk', 10, bend=.012)
for n, x in (('l', .622), ('r', .392)):
    with part('exhaust-rear__rubber-mount-' + n): hanger((x, 2.124, .378), .034)
with part('exhaust-rear__hanger-bracket'):
    for x in (.622, .392): box((x, 2.120, .4365), (.032, .05, .010), 'bk'); tube([(x, 2.108, .436), (x, 2.108, .419), (x, 2.140, .419)], .005, 'bk', 10, bend=.008)

# ---- heat shields: embossed aluminium sheet with hand-bent edges
with part('heatshield__tunnel'):
    def hs(u, v):       # follows the tunnel 10 mm below the sheet metal and folds out flat under the floor on both sides
        w, h = interp(v, TUN_W), interp(v, TUN_H) - .010; k = u if u < 5 else 9 - u; e = .003 * math.sin(v * 41 + u)
        x, z = [(w + .034 + e, FZ - .0060), (w + .012, FZ - .0070), (w - .007, FZ - .004), (w - .043, h), (.045, h)][k]
        return ((-x if u < 5 else x), v, z + (crinkle(x, v, .0018) if k > 2 else 0))
    sheet(hs, range(10), rng(-.10, .54, 26), .0009, 'fo', keep=lambda u, v: not (4 < u < 5 and v < .19))   # opening for the shift linkage
    XL = [(.530, .172), (.575, .166), (.592, .140), (.612, .142), (.628, .176), (.68, .190), (.74, .205), (.85, .228), (.98, .262), (1.08, .284), (1.13, .292), (1.165, .280)]
    XR = [(.530, .176), (.575, .172), (.592, .146), (.612, .148), (.628, .178), (.66, .172), (.70, .135), (.74, .098), (.85, .084), (.98, .092), (1.04, .106), (1.07, .098), (1.085, .086), (1.165, .080)]
    NC = 16             # cells across the ceiling of the trough
    def rs(u, v):       # open trough round the resonator, under the propshaft and between the tank halves
        l, r = interp(v, XL), -interp(v, XR); zc = interp(v, [(.53, .280), (.60, .275), (.68, .272), (1.02, .276), (1.10, .286), (1.165, .30)]); ze = interp(v, [(.53, FZ - .0085), (.64, FZ - .0095), (.72, .186), (1.05, .190), (1.165, .215)])
        A_ = [(l, ze), (l - .012, ze - .003), (l - .020, ze + .004), (l - .025, ze + .018), (l - .029, ze + .034), (l - .033, ze + .052), (l - .040, zc - .012), (l - .058, zc)]; B__ = [(r + .056, zc), (r + .040, zc - .012), (r + .034, ze + .052), (r + .031, ze + .034), (r + .028, ze + .018), (r + .024, ze + .004), (r + .012, ze - .003), (r, ze)]
        if v < .69:         # inside the tunnel mouth the walls stay clear of the floor pressing
            q = 1 - ss_(.655, .690, v); g = lambda x, z: x if z < ze + .001 else math.copysign(abs(x) + (min(abs(x), .123 - .148 * max(0, z - FZ)) - abs(x)) * q, x)
            A_ = [(g(x, z), z) for x, z in A_]; B__ = [(g(x, z), z) for x, z in B__]
        x, z = A_[u] if u < 8 else B__[u - NC - 7] if u > NC + 6 else (A_[7][0] + (B__[0][0] - A_[7][0]) * (u - 7) / NC, zc)
        if 7 < u < NC + 7 and v < 1.02: z += .010 * math.exp(-((x + .02) / .05) ** 2) * ss_(.70, .80, v)
        e = u in (0, 1, NC + 13, NC + 14); c = crinkle(x, v, .0034); f = 0 if e else .0011 * math.sin(290 * x + 4 * math.sin(19 * v)) * math.sin(260 * v + 3 * math.sin(23 * x))      # embossing on top of the creases
        return (x + (0 if e or 7 <= u <= NC + 7 else c * .8), v, z + c * (.5 if e else 1) + f)
    vs = sorted(set(rng(.530, 1.165, 50) + [.575, .592, .612, .628]))
    sheet(rs, range(NC + 15), vs, .0009, 'fo', keep=lambda u, v: not (v > 1.085 and u > NC + 3 or v > 1.070 and u > NC + 13 or v > .99 and 10.6 < u < NC + 6 or v > 1.145 and u < 2))
    for x, y in ((.186, .665), (-.158, .655), (.163, .36), (-.166, .36), (.171, .06), (-.170, .06), (.262, 1.03), (-.094, .93)): lathe((x, y, FZ - .003 if y < .7 else .189), (0, 0, -1), [(-.004, .013), (.0015, .013), (.002, .007), (.006, .007), (.006, 0)], 'gc', 12)
with part('heatshield__front-floor'):           # lobe that shields the right footwell from the front pipes
    def ff(u, v):
        r = .068; ya = -.045; xc = -.236; hw = .068 * math.sqrt(max(0, 1 - ((v - ya) / .068) ** 2)) if v > ya else .068 + .004 * math.sin(v * 9)
        lo, hi = xc - hw, xc + max(hw, .02) if v > ya else xc + (.045 if v > -.27 else .026); x = lo + (hi - lo) * u; q = min(u, 1 - u) * (hi - lo)
        return (x, v, .2085 - .0125 * (1 - ss_(.004, .022, q)) * (1 if v > ya or u < .5 else 0) - .010 * (1 - ss_(.0, .02, .023 - v)) * 0 + crinkle(x, v, .0012))
    sheet(ff, [0, .06, .14, .24, .4, .6, .76, .86, .94, 1], [-.70, -.68, -.62, -.56, -.50, -.44, -.38, -.32, -.26, -.20, -.14, -.09, -.045, -.020, .000, .012, .0195, .0225], .0009, 'fo')
    bead([(-.302, -.70, .1975), (-.304, -.50, .1975), (-.304, -.20, .1975), (-.303, -.05, .1975), (-.292, -.008, .1975), (-.268, .016, .1975), (-.236, .024, .1975), (-.204, .014, .1975), (-.182, -.008, .1975), (-.174, -.040, .1975)], .013, .005, 'fo', ends=False, res=3)
with part('heatshield__rear-silencer'):
    US = [(.2945, .306), (.2955, .335), (.300, .380), (.314, .412), (.345, .424)] + [(.345 + .031 * i, .426) for i in range(1, 10)] + [(.648, .418), (.660, .395)]
    sheet(lambda u, v: ((lambda x, z: (x + crinkle(v, z, .0015), v, (z if v < 2.03 else min(z + .0, .426)) - (.022 * max(0, (1.74 - v) / .05) if US[u][0] > .33 else -.05 * max(0, (1.74 - v) / .05) * (US[u][1] < .36)) + crinkle(x, v, .0028)))(*US[u])), range(len(US)), rng(1.690, 2.095, 20), .0009, 'fo')

# =====================================================================  FUEL
def blob(pts, res=4):       # smooth closed outline
    P = [V(p) for p in pts]; n = len(P); o = []
    for i in range(n):
        a, b, c, d = P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n]
        for k in range(res): t = k / res; o.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return o
def inset(o, d):
    n = len(o); c = sum(o, V((0, 0))) / n; r = []
    for i in range(n):
        t = (o[(i + 1) % n] - o[i - 1]).normalized(); q = V((t.y, -t.x)); q = q if q.dot(c - o[i]) > 0 else -q; r.append(o[i] + q * d)
    return r
TL = blob([(.219, .762), (.234, .845), (.266, .970), (.300, 1.085), (.313, 1.150), (.332, 1.189), (.368, 1.201), (.404, 1.170), (.442, 1.080), (.458, .995), (.474, .930), (.512, .872), (.550, .805), (.538, .745), (.492, .706), (.430, .694), (.350, .694), (.290, .712), (.242, .727)])
TR = blob([(-.102, .760), (-.098, .860), (-.102, .960), (-.112, 1.035), (-.160, 1.078), (-.232, 1.112), (-.285, 1.178), (-.355, 1.198), (-.410, 1.165), (-.444, 1.080), (-.460, .995), (-.476, .930), (-.516, .872), (-.556, .805), (-.542, .745), (-.496, .706), (-.420, .692), (-.300, .690), (-.190, .696), (-.128, .715)])
KZ = .178            # lowest face
with part('fuel-tank__tank'):
    LV = [(KZ, .036), (KZ + .0016, .026), (KZ + .007, .015), (KZ + .017, .007), (KZ + .031, .002), (KZ + .050, 0), (.285, 0), (.287, -.007), (.295, -.007), (.297, 0), (.345, .003), (.366, .010), (.385, .018), (.400, .028), (.406, .036)]
    for o in (TL, TR):
        loft([[(p.x, min(p.y, 1.045 - 1.5 * max(0, z - .37)) if z > .355 else p.y, z) for p in inset(o, d)] for z, d in LV], 'tk')
    # the right half carries the pump: a deeper round-edged pocket and the square boss; the left one a long flute
    PK = blob([(-.122, .765), (-.118, .88), (-.124, .99), (-.150, 1.035), (-.205, 1.05), (-.255, 1.02), (-.278, .93), (-.280, .82), (-.262, .745), (-.20, .725), (-.145, .735)])
    loft([[(p.x, p.y, z) for p in inset(PK, d)] for z, d in ((KZ + .012, -.004), (KZ + .002, .003), (KZ - .005, .011), (KZ - .0105, .019), (KZ - .012, .028))], 'tk')
    zloft([(KZ + .004, -.335, .955, .096, .110, .018), (KZ - .003, -.335, .955, .092, .106, .018), (KZ - .006, -.335, .955, .080, .094, .015)], 'tk')
    loft([[(.452 + a, .800 + b, KZ + z) for a, b in rrect(w, h, .03, 4)] for z, w, h in ((.006, .110, .130), (-.002, .100, .120), (-.005, .078, .098))], 'tk')
    loft([[(-.452 + a, .800 + b, KZ + z) for a, b in rrect(w, h, .03, 4)] for z, w, h in ((.006, .110, .130), (-.002, .100, .120), (-.005, .078, .098))], 'tk')
    bead([(.300, .775, KZ), (.312, .90, KZ), (.330, 1.05, KZ)], .034, .006, 'tk')
    for i in range(6): box((-.300 - .010 * i, 1.060, KZ - .0005), (.003, .050, .004), 'tk', bevel=.001)          # moulded date grid
    loop_bead((-.325, 1.012, KZ), .012, .012, .004, .0015, 'tk', n=16)
    box((0, .868, .387), (.24, .20, .018), 'tk', bevel=.006)              # bridge over the propshaft
STRAP = lambda s: [(s * .368, .652, .1915), (s * .368, .672, .1905), (s * .368, .694, .1790), (s * .367, .716, KZ - .0025), (s * .364, .93, KZ - .0025), (s * .358, 1.160, KZ - .0025), (s * .357, 1.194, .186), (s * .356, 1.2075, .212), (s * .355, 1.2085, .300), (s * .355, 1.2085, .400), (s * .355, 1.2085, .474)]
with part('fuel-tank__straps'):
    for s in (1, -1):
        P = STRAP(s); sweep(fillet(P, .015, 3), [(-.0013, -.0145), (.0013, -.0145), (.0013, .0145), (-.0013, .0145)], 'ss', up=(1, 0, 0))
        for d in (-.0115, .0115): sweep([V(p) + V((s * d, 0, -.0015)) for p in P[3:6]], rrect(.003, .003, .001, 1), 'ss', up=(1, 0, 0))        # rolled edges
        box((s * .368, .658, .1905), (.044, .034, .006), 'bk', bevel=.002); bolt((s * .368, .656, .1875), (0, 0, -1), .0080, 'st')
        for dx in (-.018, .018): bar([(s * .368 + dx, .676, .185), (s * .368 + dx, .640, .187)], .005, .014, 'bk', r=.001, smooth=False)
        box((s * .355, 1.2085, .472), (.050, .034, .010), 'bk', bevel=.002)
        for y in (.80, 1.03): box((s * .3655, y, KZ - .0012), (.036, .020, .0022), 'ru', bevel=.0005)
for s, n in ((1, 'l'), (-1, 'r')):
    with part('fuel-tank__' + ('sender-l' if s > 0 else 'pump-r')):
        lathe((s * .325, .86, .402), (0, 0, 1), [(0, .062), (.010, .062), (.012, .055), (.014, .05), (.014, 0)], 'pl', 28); cyl((s * .345, .87, .414), (s * .345, .87, .4205), .012, 'pl')
with part('fuel-tank__filler-neck'): tube([(-.430, .930, .375), (-.462, 1.02, .455), (-.505, 1.12, .60), (-.585, 1.27, .725), (-.67, 1.48, .728), (-.72, 1.60, .735), (-.748, 1.668, .752)], .0165, 'bk', 14, smooth=True); lathe((-.748, 1.668, .752), (-.55, .45, .3), [(0, .020), (.012, .030), (.024, .030), (.024, 0)], 'pl', 22)
FX = .266; FZ_ = .1795
with part('fuel-tank__filter'):
    a, b = V((FX, -.335, FZ_)), V((FX, -.165, FZ_)); lathe(a, b - a, [(0, .012), (.006, .023), (.010, .0265), (.160, .0265), (.164, .023), (.170, .012)], 'gc', 28)
    for q, d3 in ((a, -1), (b, 1)):
        for dx in ((-.010, .010) if d3 > 0 else (0,)): cyl(q + V((dx, 0, 0)), q + V((dx, d3 * .022, 0)), .0045, 'st', seg=10)
    for t in (.28, .66): ring(lerp(a, b, t - .05), lerp(a, b, t + .05), .0288, .0263, 'bk', 24)
    bar([(FX + .0275, -.262, .180), (FX + .0325, -.262, .196), (FX + .0325, -.262, .213)], .040, .003, 'bk', up=(0, 1, 0), r=.001)
LZ = FC_Z - .0075         # the bundle hangs in its channel, held by clip strips
with part('fuel-tank__lines'):
    for i, (dx, r) in enumerate(((.010, .0042), (-.006, .0042), (-.021, .0035), (.024, .0030))):
        x = FX + dx; back = [(x, -.02, LZ), (x, .644, LZ), (x, .681, .300), (x, .700, .368), (x, .712, .390), (x, .752, .392)]
        tube(([(FX + (.010 if i == 0 else -.010), -.147, FZ_), (FX + (.010 if i == 0 else -.010), -.120, .190)] if i < 2 else [(x, -.46, LZ - .003), (x, -.40, LZ)]) + back, r, 'li', 8, bend=.03)
    tube([(FX, -.353, FZ_), (FX, -.40, .195), (.271, -.555, .192), (.30, -.64, .25), (.325, -.80, .50), (.30, -.875, .60), (.19, -.90, .705), (.03, -.93, .735)], .004, 'li', 8, bend=.03)
    for x, z in ((FX - .021, LZ - .003), (FX + .024, LZ - .003)): tube([(x, -.44, z), (x + .01, -.555, .192), (x + .034, -.64, .25), (x + .06, -.80, .50), (x + .06, -.838, .56)], .0033, 'li', 7, bend=.03)
    for y in (.50, .29, .085):                      # clip strips over all six lines
        box((.247, y, LZ - .0052), (.100, .013, .0035), 'gc', bevel=.001)
        for dx, r in ((.010, .0042), (-.006, .0042), (-.021, .0035), (.024, .0030)): box((FX + dx, y, LZ), (r * 2 + .005, .011, .013), 'pl', bevel=.001)
    lathe((.250, .085, LZ - .006), (0, 0, -1), [(0, .007), (.004, .006), (.004, 0)], 'st', 6)

LI, LO, UI, UO = (.212, 1.276, .240), (.600, 1.306, .213), (.262, B - .012, .424), (.600, B - .012, .411)      # inner and outer eyes of the rear arms
# =====================================================================  REAR AXLE
with part('subframe-rear__carrier'):
    y1, y2 = B - .205, B + .135
    bar([(-.500, B - .272, .418), (-.40, B - .262, .418), (-.26, B - .215, .412), (-.12, y1, .428), (.12, y1, .428), (.26, B - .215, .412), (.40, B - .262, .418), (.500, B - .272, .418)], [.05, .055, .062, .060, .060, .060, .062, .055, .05], [.044, .046, .050, .046, .046, .046, .050, .046, .044], 'bk', r=.016, res=6)
    bar([(-.455, B + .222, .418), (-.36, B + .205, .410), (-.25, y2 + .008, .372), (-.10, y2, .372), (.10, y2, .372), (.25, y2 + .008, .372), (.36, B + .205, .410), (.455, B + .222, .418)], [.05, .055, .058, .056, .056, .056, .058, .055, .05], [.042, .046, .055, .060, .060, .060, .055, .046, .042], 'bk', r=.016, res=6)
    for s in (1, -1):
        bar([(s * .245, y1 - .005, .405), (s * .235, B - .06, .395), (s * .240, y2, .378)], .046, [.046, .050, .050], 'bk', r=.014)       # side members
        ring((s * .500, B - .272, .392), (s * .500, B - .272, .452), .0385, .0305, 'bk', 28); ring((s * .455, B + .222, .392), (s * .455, B + .222, .452), .0385, .0305, 'bk', 26)
        for dy in (-.024, .024): plate((s * .212, LI[1] + dy, .285), (1, 0, 0), (0, 0, 1), [(-.026, -.055), (.022, -.055), (.050, .09), (-.004, .09)] if s > 0 else [(.026, -.055), (-.022, -.055), (-.050, .09), (.004, .09)], .005, 'bk')   # lower arm brackets
        for dy in (-.022, .022): plate((s * .262, B - .012 + dy, .418), (1, 0, 0), (0, 0, 1), [(-.03, -.026), (.028, -.022), (.028, .018), (-.03, .024)], .005, 'bk')   # upper arm brackets
        box((s * .095, y1 + .012, .412), (.046, .055, .034), 'bk', bevel=.008)
    ring((0, y2 - .030, .385), (0, y2 + .030, .385), .040, .0315, 'bk', 26)
    # lower front cross member: the curved pressing that swings under the nose of the differential, with its push plates
    LP = [(.190, 1.250, .268), (.150, 1.222, .247), (.095, 1.192, .230), (.040, 1.180, .226), (-.040, 1.180, .226), (-.095, 1.192, .230), (-.150, 1.222, .247), (-.190, 1.250, .268)]
    bar(LP, [.050, .066, .084, .090, .090, .084, .066, .050], .007, 'rc', up=(0, 0, 1), r=.002, res=5)
    for d in (-1, 1): bar([(x, y + d * k, z + .008) for (x, y, z), k in zip(LP, (.022, .030, .039, .042, .042, .039, .030, .022))], .006, .020, 'rc', up=(0, 0, 1), r=.0015, res=5)      # folded edges
    lathe((0, 1.180, .2230), (0, 0, -1), [(0, .0065), (.0012, .0065), (.0012, 0)], 'vo', 12)
    for s in (1, -1):
        bar([(s * .176, 1.248, .262), (s * .205, 1.275, .315), (s * .232, 1.290, .372)], [.040, .036, .040], [.026, .024, .024], 'rc', up=(0, 1, 0), r=.005)
        plate((s * .176, 1.243, .2560), (1, 0, .35 * s), (0, 1, 0), [(-.024, -.022), (.018, -.026), (.028, .010), (.012, .028), (-.022, .022)], .006, 'rc'); bolt((s * .176, 1.243, .2535), (0, 0, -1), .008, 'rc')
        tube([(s * .196, 1.262, .262), (s * .235, 1.272, .258), (s * .275, 1.262, .262)], .006, 'gc', 8, bend=.02) if s < 0 else None
        q = [(-.075, -.040), (.030, -.052), (.062, -.020), (.050, .034), (.010, .050), (-.050, .024)]        # push plate that ties the tube to the floor
        plate((s * .245, 1.135, .3845), (s, 0, 0), (0, 1, 0), q if s > 0 else [(a, -b) for a, b in q] if 0 else q, .005, 'bk'); loop_bead((s * .245, 1.135, .3820), .046, .034, .008, .004, 'bk', p=3); bolt((s * .245, 1.133, .382), (0, 0, -1), .010)
for n in sides():
    for nm, x, y in (('front', .500, B - .272), ('rear', .455, B + .222)):
        with part(f'subframe-rear__bushing-{nm}-{n}'):
            bushing((x, y, .422), (0, 0, 1), .064, .0302, .011, 'al'); lathe((x, y, .386), (0, 0, -1), [(0, .034), (.004, .034), (.006, .012)], 'bk', 24)
    with part('subframe-rear__bolts-' + n):
        for x, y in ((.500, B - .272), (.455, B + .222)): bolt((x, y, .381), (0, 0, -1), .012); cyl((x, y, .39), (x, y, .480), .006, 'st')
    with part('subframe-rear__push-rod-' + n): bar([(.487, B - .272, .379), (.43, 1.068, .380), (.36, 1.058, .400), (.31, 1.054, .428)], .024, .004, 'bk', r=.0015); bolt((.318, 1.055, .424), (0, 0, -1), .007)

with part('diff__housing'):
    yloft([(1.118, 0, .330, .070, .070, .034), (1.150, 0, .331, .082, .084, .040), (1.195, 0, .332, .110, .118, .045), (1.235, 0, .330, .165, .165, .050), (1.290, 0, .329, .186, .186, .055), (1.392, 0, .329, .186, .186, .055)], 'rc', 6)
    for s in (1, -1):
        cyl((s * .070, B - .022, DO), (s * .118, B - .022, DO), .052, 'rc', .046, seg=28); bar([(s * .05, 1.215, .385), (s * .095, 1.180, .392)], [.05, .046], [.05, .040], 'rc', r=.012, smooth=False)
        for z in (.285, .33, .375): bar([(s * .055, 1.165, .332 + (z - .33) * .5), (s * .092, 1.28, z), (s * .0945, 1.385, z)], .008, .007, 'rc', r=.002)
    for x in (-.05, -.017, .017, .05): bar([(x * .5, 1.170, .280), (x, 1.24, .2455), (x, 1.385, .2345)], .006, .010, 'rc', r=.002)
    ring((0, 1.106, .330), (0, 1.128, .330), .041, .026, 'rc', 26)
with part('diff__rear-cover'):
    yloft([(1.393, 0, .329, .204, .204, .060), (1.403, 0, .329, .204, .204, .060), (1.405, 0, .329, .176, .176, .055), (1.438, 0, .329, .160, .160, .055), (1.446, 0, .329, .130, .130, .050)], 'gc', 6)
    for i in range(9): x = -.068 + .017 * i; plate((x, 1.430, .322), (0, 1, 0), (0, 0, 1), [(-.026, -.080), (.012, -.080), (.026, -.060), (.026, .050), (.012, .062), (-.026, .070)], .0045, 'gc', .001)
    for i in range(10): a = 2 * math.pi * i / 10 + .314; bolt((.096 * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), 1.403, .329 + .096 * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))), (0, 1, 0), .0068)
    bar([(0, 1.425, .385), (0, 1.452, .386), (0, 1.470, .385)], .052, [.05, .044, .040], 'gc', r=.012)
with part('diff__input-flange'): lathe((0, 1.100, .328), (0, 1, 0), [(0, 0), (0, .047), (.008, .047), (.010, .024), (.030, .022), (.030, 0)], 'st', 30); [bolt((.036 * math.cos(a), 1.108, .328 + .036 * math.sin(a)), (0, 1, 0), .0075) for a in (.785, 2.356, 3.927, 5.498)]
with part('diff__drain-plug'): lathe((.045, 1.31, .2365), (0, 0, -1), [(0, .013), (.004, .013), (.004, 0)], 'st', 20); lathe((.045, 1.31, .2330), (0, 0, -1), [(0, .0065), (.0008, .0065), (.0008, 0)], 'bk', 6)
with part('diff__fill-plug'): lathe((-.0925, 1.335 + .03, .285), (-1, 0, 0), [(0, .013), (.004, .013), (.004, 0)], 'st', 20); lathe((-.0962, 1.365, .285), (-1, 0, 0), [(0, .0065), (.0008, .0065), (.0008, 0)], 'bk', 6)
for n in sides():
    with part('diff__output-seal-' + n): ring((.116, B - .022, DO), (.1245, B - .022, DO), .040, .024, 'ru', 26)
    with part('diff__bushing-front-' + n): bushing((.095, 1.180, .402), (0, 0, 1), .046, .023, .008, 'al'); bolt((.095, 1.180, .374), (0, 0, -1), .010)
with part('diff__bushing-rear'): bushing((0, B + .135, .385), (0, 1, 0), .056, .0312, .009, 'al'); cyl((0, 1.45, .385), (0, 1.545, .385), .006, 'st'); bolt((0, 1.532, .385), (0, 1, 0), .010)

for n in sides():
    a, b = V((.1245, B - .022, DO)), V((.690, B, WZ)); d = (b - a).normalized(); L = (b - a).length
    with part('halfshaft__shaft-' + n):
        cyl(a + d * .06, b - d * .08, .0140, 'bk', seg=18)
        lathe(a, d, [(0, .020), (.002, .040), (.012, .046), (.052, .046), (.056, .042), (.056, 0)], 'gc', 30)                 # inner joint
        lathe(b - d * .092, d, [(0, .036), (.004, .0425), (.034, .0425), (.044, .034), (.050, .016), (.092, .0145), (.092, 0)], 'gc', 30)   # outer joint and stub
        cyl(lerp(a, b, .50), lerp(a, b, .56), .0185, 'ru')
    with part('halfshaft__boot-inner-' + n): bellows(a + d * .050, a + d * .145, .043, .0155, folds=5, depth=.006, seg=24)
    with part('halfshaft__boot-outer-' + n): bellows(b - d * .086, b - d * .175, .040, .0155, folds=5, depth=.006, seg=24)
    with part('halfshaft__collar-nut-' + n): bolt((.752, B, WZ), (1, 0, 0), .017, 'st', .014)
    with part('hub-rear__bearing-' + n): ring((.628, B, WZ), (.672, B, WZ), .0375, .0185, 'st', 30)
    with part('hub-rear__hub-' + n): lathe((.660, B, WZ), (1, 0, 0), [(0, .0148), (0, .026), (.050, .026), (.052, .040), (.076, .064), (.087, .066), (.089, .064), (.089, .036), (.100, .036), (.102, .034), (.102, .020), (.092, .0148)], 'st', 36, closed=True)
    with part('hub-rear__abs-sensor-' + n): cyl((.618, B - .035, WZ + .060), (.645, B - .025, WZ + .040), .0085, 'pl'); tube([(.618, B - .035, WZ + .060), (.59, B - .08, .412), (.545, B - .20, .435), (.52, 1.11, .468)], .0026, 'ru', 6, smooth=True)

    with part('trailing-arm__arm-' + n):    # big pressed/welded arm carrying the wheel bearing
        bar([(.552, B - .420, .290), (.545, B - .33, .284), (.555, B - .22, .284), (.590, B - .10, .303), (.622, B - .02, WZ)], [.036, .042, .046, .050, .052], [.060, .074, .092, .108, .112], 'bk', r=.016, res=6)
        ring((.592, B, WZ), (.664, B, WZ), .053, .0378, 'bk', 32, .004)
        ring((.552 - .036, B - .420, .290), (.552 + .036, B - .420, .290), .034, .0275, 'bk', 28, .002)
        bar([(.622, B + .010, .360), (.612, B - .0, .385), (.600, B - .012, .405)], [.070, .055, .046], [.040, .034, .030], 'bk', up=(0, 1, 0), r=.008)     # ear for the upper arm
        bar([(.614, 1.306, .280), (.604, 1.306, .245), LO], [.070, .052, .044], [.040, .034, .032], 'bk', up=(0, 1, 0), r=.008)   # ear for the lower arm
        bar([(.622, B + .040, .302), (.612, B + .095, .278), (.606, B + .140, .260)], [.034, .032, .030], [.070, .048, .036], 'bk', r=.010)                 # shock ear
        for q in (.35, .60): p = lerp((.545, B - .33, .284), (.590, B - .10, .303), q); ring(p - V((.026, 0, 0)), p + V((.026, 0, 0)), .016, .010, 'bk', 18)
        for a in (145, 199): y, z = polar(RC, .096, a); bar([(.640, *polar(RC, .045, a)), (.642, y, z)], .024, .024, 'bk', r=.006, smooth=False); cyl((.630, y, z), (.654, y, z), .015, 'bk')
    with part('trailing-arm__rtab-bushing-' + n): bushing((.552, B - .420, .290), (1, 0, 0), .064, .0272, .009, 'bk', over=.006)
    with part('trailing-arm__rtab-bracket-' + n):
        for s in (-1, 1): plate((.552 + s * .0445, B - .420, .345), (0, 1, 0), (0, 0, 1), [(-.026, -.080), (.026, -.080), (.040, .010), (.052, .070), (-.052, .070), (-.040, .010)], .005, 'bk')
        box((.552, B - .420, .4165), (.150, .120, .006), 'bk'); box((.552, B - .472, .365), (.085, .005, .10), 'bk')
        cyl((.495, B - .420, .290), (.610, B - .420, .290), .006, 'st'); bolt((.499, B - .420, .290), (-1, 0, 0), .010); bolt((.605, B - .420, .290), (1, 0, 0), .010)
        for x, y in ((.488, -.045), (.616, -.045), (.488, .045)): bolt((x, B - .42 + y, .4135), (0, 0, -1), .009)
    # lower arm: straight pressed box ahead of the halfshaft. Upper arm: wide pressing above it that carries the spring.
    with part('control-arm-rear__lower-' + n):
        bar([LI, (.300, 1.278, .233), (.420, 1.286, .222), (.520, 1.298, .2155), LO], [.030, .034, .036, .034, .032], [.030, .036, .036, .034, .028], 'gc', r=.006, res=5)
        for y0 in (-.0155, .0155): bar([(.245, 1.277 + y0, .2215), (.42, 1.286 + y0 * 1.1, .2055), (.565, 1.302 + y0, .199)], .004, .008, 'gc', r=.001)      # folded lips of the channel
        for x in (.275, .335, .485, .545): z = interp(x, [(.300, .215), (.420, .204), (.520, .1985)]); bead([(x - .014, 1.279 + (x - .3) * .085, z), (x + .014, 1.279 + (x - .3) * .085, z)], .014, -.0012 + .003, 'gc', smooth=False)
        for q in (LI, LO): q = V(q); ring(q - V((0, .019, 0)), q + V((0, .019, 0)), .0225, .0185, 'gc', 22)
    with part('control-arm-rear__upper-' + n):
        PX, PY, PZ = SEAT[0], SEAT[1], .398
        up = [(.244, 1.334), (.306, 1.296), (.352, 1.262), (.425, 1.252), (.500, 1.276), (.548, 1.318), (.614, 1.330), (.614, 1.372), (.545, 1.392), (.500, 1.424), (.425, 1.448), (.350, 1.428), (.306, 1.384), (.244, 1.368)]
        o = blob(up, 3); c = V((PX, PY, 0))
        loft([[(p.x, p.y, z) for p in inset(o, d)] for z, d in ((.4115, .006), (.4125, 0), (.4040, 0), (.4030, .006))], 'gc')
        rim = [V((p.x, p.y, .396)) for p in inset(o, .0035)]; m = len(rim); bm = bmesh.new()          # downturned rim, stiffened with ribs like a grille round the spring pan
        RR = [[bm.verts.new((q.x, q.y, z)) for q, z in ((a_, .404), (a_, .383), (b_, .383), (b_, .404))] for a_, b_ in zip(inset(o, .001), inset(o, .0055))]
        for i in range(m):
            for j in range(4): bm.faces.new((RR[i][j], RR[i][(j + 1) % 4], RR[(i + 1) % m][(j + 1) % 4], RR[(i + 1) % m][j]))
        emit(bm, 'gc')
        ring((PX, PY, .384), (PX, PY, .404), .0650, .0605, 'gc', 36)
        for a in range(0, 360, 20):
            cs, sn = math.cos(math.radians(a)), math.sin(math.radians(a)); r1 = .086 if abs(sn) > .45 else .080; box((PX + cs * (r1 + .063) / 2, PY + sn * (r1 + .063) / 2, .3945), (r1 - .063, .0045, .018), 'gc', R(a, 'Z'), .001)
        lathe((PX, PY, .404), (0, 0, -1), [(0, .061), (.004, .052), (.006, .036), (.006, .018), (.002, .014), (.002, 0)], 'gc', 28)                                                           # spring pan
        loop_bead((.305, 1.345, .403), .024, .016, .008, .004, 'gc'); lathe((.305, 1.345, .4035), (0, 0, -1), [(0, .0135), (.0012, .0135), (.0012, 0)], 'vo', 14)
        for x in (.275, .560): bead([(x, 1.332, .403), (x, 1.370, .403)], .012, .004, 'gc', smooth=False)
        box((.340, 1.312, .392), (.030, .022, .024), 'gc', bevel=.003)                 # end link lug
    with part('control-arm-rear__bushings-' + n):
        for q in (LI, UI): bushing(q, (0, 1, 0), .040, .0185, .007, 'bk', over=.002)
    with part('control-arm-rear__bolts-' + n):
        for q in (LI, UI, LO, UO):
            q = V(q); e = V((0, .034, 0)); cyl(q - e, q + e, .006, 'st', seg=10); bolt(q + e * .92, (0, 1, 0), .0095); bolt(q - e * .92, (0, -1, 0), .0095)
        ring((LI[0], LI[1] + .0315, LI[2]), (LI[0], LI[1] + .0345, LI[2]), .019, .006, 'st', 20, .0004)       # camber eccentric
    with part('spring-rear__spring-' + n): spring((SEAT[0], SEAT[1], .416), (SEAT[0], SEAT[1], .574), .0480, .0064, 4.6, 'bk', r_end=.043)
    with part('spring-rear__pad-lower-' + n): ring((SEAT[0], SEAT[1], .4130), (SEAT[0], SEAT[1], .4180), .053, .030, 'ru', 26)
    with part('spring-rear__pad-upper-' + n): lathe((SEAT[0], SEAT[1], .572), (0, 0, 1), [(0, .030), (0, .054), (.009, .054), (.013, .036), (.013, 0)], 'ru', 26)
    a, b = V((.588, B + .140, .260)), V((.552, B + .162, .640)); d = (b - a).normalized()
    with part('shock-rear__shock-' + n):
        cyl(a + d * .018, a + d * .195, .0225, 'sp', seg=24); cyl(a + d * .185, b + d * .010, .0060, 'st', seg=12); bushing(a, (1, 0, 0), .030, .019, .007, 'bk'); cyl(a + d * .190, a + d * .300, .0265, 'sp', seg=22); bolt(a + V((-.019, 0, 0)), (-1, 0, 0), .010); cyl(a, a + V((.03, 0, 0)), .006, 'st')
    with part('shock-rear__top-mount-' + n):
        lathe(b - d * .022, d, [(0, .012), (0, .026), (.006, .030), (.016, .030), (.020, .024), (.026, .022), (.026, 0)], 'ru', 24); plate(b - d * .006, (1, 0, -.1), (0, 1, 0), [(-.022, -.046), (.022, -.046), (.030, 0), (.022, .046), (-.022, .046), (-.030, 0)], .005, 'al')
        for s in (-1, 1): bolt(b + V((0, s * .037, -.006)), (0, 0, -1), .0065)
    c = V((.206, 1.509, .3165)); d = V((.060, .015, .007)).normalized()
    with part('swaybar-rear__bushing-' + n): ring(c - d * .016, c + d * .016, .020, .0103, 'ru', 20)
    with part('swaybar-rear__bracket-' + n):
        ring(c - d * .010, c + d * .010, .0232, .0201, 'rc', 20); bar([c + V((0, .004, .021)), c + V((0, -.002, .034)), c + V((.002, -.010, .052))], .026, .006, 'rc', up=(0, 1, 0), r=.002); bolt(c + V((0, .024, .010)), (0, .8, .6), .006)
    with part('swaybar-rear__end-link-' + n): cyl((.335, 1.302, .305), (.340, 1.308, .386), .0055, 'bk'); ball((.335, 1.302, .305), .0130, 'ru', 14); cyl((.318, 1.302, .305), (.353, 1.302, .305), .0055, 'st', seg=10); bolt((.349, 1.302, .305), (1, 0, 0), .007); ball((.340, 1.308, .388), .012, 'ru', 12)
with part('swaybar-rear__bar'):
    L = [(0, 1.480, .303), (.105, 1.480, .303), (.150, 1.495, .310), (.240, 1.5175, .3205), (.278, 1.475, .315), (.302, 1.395, .296), (.312, 1.335, .296), (.318, 1.302, .305)]; tube([(-x, y, z) for x, y, z in L[:0:-1]] + L, .0102, 'gc', 14, bend=.030)
    for s in (1, -1): box((s * .3195, 1.302, .305), (.012, .030, .024), 'gc', bevel=.005)

# =====================================================================  BRAKE LINES
with part('brake-lines__abs-unit'): box((.515, -1.640, .445), (.080, .105, .080), 'al', bevel=.005); box((.515, -1.640, .508), (.088, .110, .045), 'pl', bevel=.005); cyl((.515, -1.695, .445), (.515, -1.750, .445), .032, 'bk'); [cyl((.49 + .02 * i, -1.60, .52), (.49 + .02 * i, -1.60, .575), .0045, 'st', seg=6) for i in range(0)]
def pipe(name, pts):
    with part(name):
        tube(pts, .0028, 'li', 6, bend=.02, k=2)
        for q, w in ((pts[0], pts[1]), (pts[-1], pts[-2])): dv = (V(w) - V(q)).normalized(); cyl(V(q) - dv * .002, V(q) + dv * .014, .0055, 'st', seg=6)
AB = lambda i: (.4775, -1.672 + .016 * i, .462)
K = .4685       # the pipes run stacked along the outer face of the front rail
def rear(s, x, z, dz, x0):
    """Front to rear along the left footwell; the right-hand one crosses ahead of the tank."""
    head = [(K, -1.235, z), (K, -1.19, .536 + dz), (.41, -1.00, .50 + dz), (.250 - x0, -.72, .350), (.218 - x0, -.56, .190), (x, -.44, LZ - .003), (x, -.34, LZ), (x, .644, LZ), (x, .681, .300), (x, .702, .385), (x, .712, .414 + dz)]
    return head + [(s * .30, .722, .4175), (s * .455, .80, .418), (s * .466, 1.01, .424), (s * .545, 1.045, .468), (s * .552, 1.10, .450)]
pipe('brake-lines__pipe-front-l', [AB(0), (K, -1.672, .490), (K, F + .055, .490), (.480, F + .055, .478)])
pipe('brake-lines__pipe-front-r', [AB(1), (K, -1.656, .499), (K, -1.24, .499), (.40, -1.05, .56), (.36, -.856, .60), (-.36, -.856, .60), (-.40, -1.05, .55), (-.455, -1.20, .537), (-.468, F + .055, .500), (-.480, F + .055, .478)])
pipe('brake-lines__pipe-rear-l', [AB(2), (K, -1.640, .508)] + rear(1, .2145, .508, 0, 0))
pipe('brake-lines__pipe-rear-r', [AB(3), (K, -1.624, .517)] + rear(-1, .2030, .517, .0055, .012))
def hose(name, pts):
    with part(name):
        tube(pts, .0052, 'ru', 10, smooth=True, k=7)
        for q, w in ((pts[0], pts[1]), (pts[-1], pts[-2])): dv = (V(w) - V(q)).normalized(); cyl(q, V(q) + dv * .020, .0075, 'st', seg=10)
for n in sides():
    y, z = polar(FC, .148, FM - 11.5); hose('brake-lines__hose-front-' + n, [(.480, F + .055, .478), (.500, F + .075, .455), (.545, F + .115, .370), (.600, F + .150, .300), (.606, y + .012, z), (.622, y, z)])
    y, z = polar(RC, .143, RM - 11.5); hose('brake-lines__hose-rear-' + n, [(.552, 1.10, .450), (.558, 1.115, .420), (.580, 1.150, .390), (.596, y - .012, z + .02), (.622, y, z)])
with part('brake-lines__pipe-master'):
    for dy in (0, .035): tube([(.425, -1.095 + dy, .598), (.410 + dy * .2, -1.20, .572), (.404 + dy * .2, -1.45, .538), (.47 + dy * .3, -1.60, .539), (.50 + dy * .3, -1.625, .529)], .0026, 'cu', 7, smooth=True, k=4)

