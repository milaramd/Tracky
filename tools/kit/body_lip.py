"""Splitter blades: front-lip (original bumper), front-lip-m3 (front-m3)"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_front as BF
PL = BF.PL
def blade(id, name, zb, db, needs, ue, reach=.047, th=.0065, inner=.12):
    p = Part(); n = 96; t = np.linspace(-1, 1, n * D + 1); u = ue * np.sign(t) * (1 - (1 - np.abs(t)) ** 1.15); a = np.abs(u); x, y = np.abs(PL(u)[:, 0]), PL(u)[:, 1]; e = np.clip((ue - a) / .070, .02, 1); k = np.sqrt(1 - (1 - e) ** 2); z = zb(u, x) - .0006; d = db(u, x); o = d + reach * (1 - .30 * ss(.70, .82, x)) * k; h = th * .5
    Q = np.stack([np.stack(np.broadcast_arrays(np.asarray(i, float), np.asarray(j, float), u)[:2], 1) for i, j in ((d - inner, z), (d + .004, z - .0002), (o, z + .0035 * k), (o + .0004, z - th + .0035 * k), (d + .004, z - th), (d - inner, z - th))], 1)
    S = sweep(PL, u, Q, [.03, h * .8, h * .8, .03], [3, 1, 4, 2, 1, 2, 4, 1, 3]); G = np.stack(np.meshgrid(np.arange(S.nu + 1.), np.arange(S.nv + 1.), indexing='ij'), -1); g = np.array([[S.nu / 2, 1.]]); S.sg *= np.sign(S.nrm(g)[0, 2]); V, N, F = gridmesh(S.at(G)); p.add('bumper-front__splitter', 'lip', V, S.nrm(G.reshape(-1, 2)), F)
    for i in (0, S.nu): c = S.at(np.stack([np.full(S.nv + 1, i), np.arange(S.nv + 1.)], 1)); nn = unit(c.mean(0) - S.at([[abs(i - 2), S.nv / 2]])[0]); T = Delaunay(np.c_[c @ unit(np.cross(nn, [0, 0, 1])), c[:, 2]] + np.random.default_rng(1).normal(0, 1e-8, (len(c), 2))).simplices; p.add('bumper-front__splitter', 'lip', c, np.tile(nn, (len(c), 1)), T)
    p.write(id, 'lip', name, [], 'Sits under the ' + ('original' if needs is None else 'M3 style') + ' bumper', needs=needs, facts='front-lip')
r = Rays(['bumper-front__cover'], ('paint',)); uu = np.linspace(-1.02, 1.02, 201); c, nn = PL(uu), PL.n(uu); hh = np.stack([r.hit(np.c_[c + nn * .3, np.full(len(uu), v)], np.c_[-nn, 0 * uu]) for v in (.212, .218)]); dd = np.nanmax(((hh[:, :, :2] - c) * nn).sum(2), 0); dd = np.where(np.isfinite(dd) & (dd > -.12), dd, np.nan); ok = np.isfinite(dd); dd = np.interp(uu, uu[ok], dd[ok]); dd = (dd + dd[::-1]) / 2; dd = np.convolve(np.pad(dd, 9, mode='edge'), np.hanning(19) / np.hanning(19).sum(), 'valid')
if __name__ == '__main__':
    print(np.round(dd[100::10] * 1e3, 1)); y_ = lambda y: float(np.interp(y, PL(np.linspace(.8, 1.05, 500))[:, 1], np.linspace(.8, 1.05, 500)))
    blade('front-lip', 'Splitter, original bumper', lambda u, x: .2062 - .0065 * ss(.66, .76, x), lambda u, x: np.interp(u, uu, dd), None, y_(-1.778))
    blade('front-lip-m3', 'Splitter, M3 style bumper', lambda u, x: .158 - .004 * (1 - ss(.36, .46, x)) + .012 * ss(.70, .84, x), lambda u, x: .017 - .004 * (1 - ss(.36, .46, x)) - .034 * ss(.70, .84, x), 'front-m3', y_(-1.768), reach=.042)
