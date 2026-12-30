"""Skirts and small body parts. python3 -P tools/kit/body_misc.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_front as BF
def skirts():
    p = Part(); n = 84; t = np.linspace(0, 1, n * D + 1); y = -.985 + t * (.9915 + .985); xb = np.interp(y, [-.99, -.5, 0, .4, .7, .98], [.8365, .8385, .8425, .8460, .8468, .8455]); xb = np.convolve(np.pad(xb, 40, mode='reflect', reflect_type='odd'), np.hanning(81) / np.hanning(81).sum(), 'valid')
    w = ss(-.86, -.42, y) * (1 - ss(.50, .86, y)); zc = .243 + .021 * ss(-.90, -.15, y) - .026 * ss(.40, .90, y); zb = np.interp(y, [-.99, .98], [.1500, .1640])
    Q = np.stack([np.stack([xb + a, np.broadcast_to(z, y.shape)], 1) for a, z in ((.0042, .3145), (.0095 + .0035 * w, zc + .004), (.0090 - .0085 * w, zc - .021), (.0185, zb + .010), (.0170, zb), (-.075, zb + .004))], 1)
    q = fillets(Q, [.007 + .10 * (1 - w), .018 + .10 * (1 - w), .05, .007], [6, 3, 1, 3, 5, 2, 1, 3, 4]); Y = y[:, None] + t[:, None] ** 3 * np.interp(q[..., 1], [.15, .20, .3145], [-.002, 0, .0088]); S = Surface(np.stack([q[..., 0], Y, q[..., 1]], -1)); g = np.array([[40., 5.]]); S.sg = 1 if S.nrm(g)[0, 0] > 0 else -1
    G = np.stack(np.meshgrid(np.arange(S.nu + 1.), np.arange(S.nv + 1.), indexing='ij'), -1); V, N, F = gridmesh(S.at(G)); p.both('sill__skirt-l', 'paint', V, S.nrm(G.reshape(-1, 2)), F)
    def rim(c, back, r, d):
        A, N, s = edge(S, c, r, d, 1, closed=False, back=back); mid = S.at([[S.nu / 2, S.nv / 3]])[0]
        if ((A[len(A) // 3, 0] - mid) * s[len(s) // 3]).sum() < 0: A, N, s = edge(S, c, r, d, -1, closed=False, back=back)
        V, n, F = gridmesh(A); k = A.shape[1]; n = n.reshape(-1, k, 3); n *= np.sign((n[:, 0] * N).sum(1).mean()); n[:, 0] = N; p.both('sill__skirt-l', 'paint', V, n.reshape(-1, 3), F)
    j = np.arange(S.nv + 1.); i = np.arange(S.nu + 1.); rim(np.stack([0 * j, j], 1), (-1, 0, 0), .003, .030); rim(np.stack([0 * j + S.nu, j], 1), (-1, 0, 0), .003, .030); rim(np.stack([i, 0 * i], 1), (-1, 0, 0), .0022, .012)
    p.write('skirts-m', 'skirts', 'M-Tech style side skirts', [], 'Clips over the original sill'); return p
if __name__ == '__main__':
    ALL = {'skirts-m': skirts}
    for k in sys.argv[1:] or ALL: ALL[k]()
