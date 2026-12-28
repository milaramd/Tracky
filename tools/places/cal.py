"""Camera of a photo from lines of a box-shaped world. World = app-like axes: x right in the photo, y up, z towards the viewer."""
import numpy as np, cv2
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Ro
class Cam:
    def __init__(s, img, X, Y, Z, f0=1500, sf=150, yaws=(-40, -15, 15, 40), c=None, fixc=True):
        s.I = img; h, w = img.shape[:2]; c0 = np.array(c or (w / 2, h / 2), float); R0 = np.diag([1, -1, -1.])
        def parts(p): return p[0], Ro.from_rotvec(p[1:4]).as_matrix(), c0 + (0 if fixc else p[4:6] * 100)
        def res(p):
            f, R, cc = parts(p); K = np.array([[f, 0, cc[0]], [0, f, cc[1]], [0, 0, 1]]); r = []
            for L, d in ((X, [1, 0, 0]), (Y, [0, 1, 0]), (Z, [0, 0, 1])):
                v = K @ R @ np.array(d, float)
                for a, b in L: a = np.array([*a, 1.]); m = (a + np.array([*b, 1.])) / 2; l = np.cross(m, v); l /= np.hypot(l[0], l[1]); r.append(l @ a)
            return r + [(f - f0) / sf] + ([] if fixc else list(p[4:6]))
        best = min((least_squares(res, [f0, *Ro.from_matrix(R0 @ Ro.from_euler('y', y, degrees=True).as_matrix()).as_rotvec()] + ([] if fixc else [0, 0]), loss='soft_l1') for y in yaws), key=lambda q: q.cost)
        s.f, s.R, cc = parts(best.x); s.K = np.array([[s.f, 0, cc[0]], [0, s.f, cc[1]], [0, 0, 1]]); s.res = np.round(res(best.x), 1); s.h = 1.5; s.c = cc
    def ray(s, u, v): return s.R.T @ np.linalg.solve(s.K, [u, v, 1.])
    def at(s, u, v, ax, val): r = s.ray(u, v); o = np.array([0, s.h, 0]); return o + r * ((val - o[ax]) / r[ax])
    def px(s, p): q = s.K @ s.R @ (np.array(p, float) - [0, s.h, 0]); return q[:2] / q[2]
    def rect(s, o, u, v, w, h, ppm, img=None, border=(255, 0, 255)):
        """o top-left, u right, v down (unit vectors), size in m"""
        H = s.K @ s.R @ np.column_stack([np.array(u, float) / ppm, np.array(v, float) / ppm, np.array(o, float) - [0, s.h, 0]]); return cv2.warpPerspective(s.I if img is None else img, np.linalg.inv(H), (int(w * ppm), int(h * ppm)), flags=cv2.INTER_CUBIC, borderValue=border)
