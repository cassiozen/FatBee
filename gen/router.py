"""Octilinear A* grid router (two copper layers, vias) used by build_pcb.py.

All copper is registered in a World (design coordinates, mm).  Each Grid rasterises the world
in its own rotated frame so that tracks come out parallel to the keys of that board section.
"""
import heapq
import math

import numpy as np

F, B = 0, 1
BOTH = (F, B)
CLR = 0.20          # nominal copper clearance
MARGIN = 0.03       # absorbs grid quantisation
W = 0.20            # default track width
VIA_D, VIA_DRILL = 0.60, 0.30
EDGE_CLR = 0.30     # copper to board edge
DIRS = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
STEP = tuple(math.hypot(dx, dy) for dx, dy in DIRS)
TURN = (0.0, 0.15, 1.2, 1e9, 1e9, 1e9, 1.2, 0.15)   # mm-equivalent penalty by |direction change|
VIA_COST = 6.0


def rot(p, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


class World:
    """Registry of every obstacle; fans each one out to all grids."""

    def __init__(self):
        self.grids = []
        self.shapes = []      # (kind, layers, net, geom...)
        self.tracks = []      # (layer, net, p0, p1, width)
        self.vias = []        # (net, p)

    def _add(self, shape):
        self.shapes.append(shape)
        for g in self.grids:
            g.raster(shape)

    def circle(self, layers, net, p, r):
        self._add(("seg", tuple(layers), net, p, p, r))

    def capsule(self, layers, net, p0, p1, r):
        self._add(("seg", tuple(layers), net, p0, p1, r))

    def rect(self, layers, net, c, hx, hy, deg):
        self._add(("rect", tuple(layers), net, c, hx, hy, deg))

    def poly(self, layers, net, pts):
        """Convex polygon."""
        a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
        self._add(("poly", tuple(layers), net, pts if a > 0 else pts[::-1]))

    def novia(self, pts):
        """Convex area where vias are forbidden (flexures)."""
        a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
        self._add(("poly", (), 0, pts if a > 0 else pts[::-1]))

    def track(self, layer, net, p0, p1, w=W):
        self.tracks.append((layer, net, p0, p1, w))
        self._add(("seg", (layer,), net, p0, p1, w / 2))

    def via(self, net, p):
        self.vias.append((net, p))
        self._add(("seg", BOTH, net, p, p, VIA_D / 2))

    def path(self, layer, net, pts, w=W):
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) > 1e-6:
                self.track(layer, net, a, b, w)


class Grid:
    def __init__(self, world, ang, box, res=0.1):
        """ang: frame rotation (local = design rotated by -ang). box: local (x0, y0, x1, y1)."""
        self.world, self.ang, self.res = world, ang, res
        self.x0, self.y0 = box[0], box[1]
        self.nx = int(round((box[2] - box[0]) / res)) + 1
        self.ny = int(round((box[3] - box[1]) / res)) + 1
        # 0 free, -1 blocked, n > 0 usable by net n only
        self.own = np.zeros((2, self.ny, self.nx), np.int32)
        self.vown = np.zeros((self.ny, self.nx), np.int32)
        world.grids.append(self)
        for s in world.shapes:
            self.raster(s)

    # frame helpers
    def L(self, p):
        return rot(p, -self.ang)

    def D(self, p):
        return rot(p, self.ang)

    def cell(self, p):
        return (int(round((p[0] - self.x0) / self.res)), int(round((p[1] - self.y0) / self.res)))

    def pos(self, ix, iy):
        return (self.x0 + ix * self.res, self.y0 + iy * self.res)

    def set_board(self, polys):
        """polys: board outline loops (outer and holes) in design coords; even-odd fill."""
        mark = np.zeros((self.ny, self.nx + 1), np.int32)
        for loop in polys:
            pts = [self.L(p) for p in loop]
            for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
                if ya == yb:
                    continue
                if ya > yb:
                    xa, ya, xb, yb = xb, yb, xa, ya
                i0 = max(0, int(math.ceil((ya - self.y0) / self.res)))
                i1 = min(self.ny - 1, int(math.ceil((yb - self.y0) / self.res)) - 1)
                if i1 < i0:
                    continue
                rows = np.arange(i0, i1 + 1)
                yc = self.y0 + rows * self.res
                xc = xa + (yc - ya) * (xb - xa) / (yb - ya)
                cols = np.clip(np.ceil((xc - self.x0) / self.res).astype(np.int64), 0, self.nx)
                np.add.at(mark, (rows, cols), 1)
        inside = (np.cumsum(mark, axis=1)[:, :self.nx] % 2) == 1
        self.own[:, ~inside] = -1
        self.vown[~inside] = -1
        for loop in polys:
            for a, b in zip(loop, loop[1:] + loop[:1]):
                self.raster(("seg", BOTH, 0, a, b, EDGE_CLR - CLR))

    def _dist(self, shape, pad):
        """Return (slice_y, slice_x, distance array) around the shape, or None if outside."""
        kind = shape[0]
        if kind == "seg":
            a, b, r = self.L(shape[3]), self.L(shape[4]), shape[5]
            lo = (min(a[0], b[0]) - r - pad, min(a[1], b[1]) - r - pad)
            hi = (max(a[0], b[0]) + r + pad, max(a[1], b[1]) + r + pad)
        elif kind == "poly":
            pts = [self.L(p) for p in shape[3]]
            lo = (min(p[0] for p in pts) - pad, min(p[1] for p in pts) - pad)
            hi = (max(p[0] for p in pts) + pad, max(p[1] for p in pts) + pad)
        else:
            c, hx, hy = self.L(shape[3]), shape[4], shape[5]
            ext = math.hypot(hx, hy) + pad
            lo, hi = (c[0] - ext, c[1] - ext), (c[0] + ext, c[1] + ext)
        ix0 = max(0, int(math.floor((lo[0] - self.x0) / self.res)))
        ix1 = min(self.nx - 1, int(math.ceil((hi[0] - self.x0) / self.res)))
        iy0 = max(0, int(math.floor((lo[1] - self.y0) / self.res)))
        iy1 = min(self.ny - 1, int(math.ceil((hi[1] - self.y0) / self.res)))
        if ix1 < ix0 or iy1 < iy0:
            return None
        xs = self.x0 + np.arange(ix0, ix1 + 1) * self.res
        ys = self.y0 + np.arange(iy0, iy1 + 1) * self.res
        X, Y = np.meshgrid(xs, ys)
        if kind == "seg":
            dx, dy = b[0] - a[0], b[1] - a[1]
            l2 = dx * dx + dy * dy
            t = np.zeros_like(X) if l2 < 1e-12 else np.clip(((X - a[0]) * dx + (Y - a[1]) * dy) / l2, 0, 1)
            d = np.hypot(X - (a[0] + t * dx), Y - (a[1] + t * dy)) - r
        elif kind == "poly":
            # max of edge half-plane distances: exact along edges, conservative at corners
            d = np.full(X.shape, -1e9)
            for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
                ln = math.hypot(xb - xa, yb - ya)
                if ln < 1e-9:
                    continue
                d = np.maximum(d, ((X - xa) * (yb - ya) - (Y - ya) * (xb - xa)) / ln)
        else:
            th = math.radians(shape[6] - self.ang)
            cs, sn = math.cos(th), math.sin(th)
            u = (X - c[0]) * cs + (Y - c[1]) * sn
            v = -(X - c[0]) * sn + (Y - c[1]) * cs
            qx, qy = np.abs(u) - hx, np.abs(v) - hy
            d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)
        return slice(iy0, iy1 + 1), slice(ix0, ix1 + 1), d

    @staticmethod
    def _merge(view, mask, net):
        if net <= 0:
            view[mask] = -1
        else:
            view[mask & (view == 0)] = net
            view[mask & (view != net)] = -1

    def raster(self, shape):
        layers, net = shape[1], shape[2]
        pad = CLR + VIA_D / 2 + MARGIN
        r = self._dist(shape, pad)
        if r is None:
            return
        sy, sx, d = r
        tmask = d <= CLR + W / 2 + MARGIN
        for l in layers:
            self._merge(self.own[l][sy, sx], tmask, net)
        self._merge(self.vown[sy, sx], d <= pad, net)

    # ------------------------------------------------------------------ search
    def route(self, net, start, goal, layers=BOTH, w=W, via_cost=VIA_COST, commit=True, box=None, bias=None):
        """A* from start to goal: (layer|None, (x, y)) in design coords. Returns list of
        (layer, [design pts]) runs and adds them to the world."""
        res, nx, ny = self.res, self.nx, self.ny
        sl, sp = start
        gl, gp = goal
        sc, gc = self.cell(self.L(sp)), self.cell(self.L(gp))
        extra = int(round((w - W) / 2 / res + 0.49)) if w > W else 0
        ok = []
        for l in (F, B):
            a = (self.own[l] == 0) | (self.own[l] == net)
            if extra:
                # wide track: every cell within the extra half width must be free as well
                m = a.copy()
                for dx in range(-extra, extra + 1):
                    for dy in range(-extra, extra + 1):
                        if dx * dx + dy * dy <= extra * extra and (dx or dy):
                            m &= np.roll(np.roll(a, dy, axis=0), dx, axis=1)
                a = m
            if l not in layers:
                a = np.zeros_like(a)
            ok.append(a)
        vok = (self.vown == 0) | (self.vown == net)
        if extra:
            vok &= ok[F] & ok[B]
        if box is not None:
            bx0, by0 = self.cell((box[0], box[1]))
            bx1, by1 = self.cell((box[2], box[3]))
            win = np.zeros((ny, nx), bool)
            win[max(0, by0):by1 + 1, max(0, bx0):bx1 + 1] = True
            ok = [a & win for a in ok]
        # pad centres are always enterable for their own net
        for c in (sc, gc):
            for l in (F, B):
                if l in layers and self.own[l][c[1], c[0]] in (0, net):
                    ok[l][c[1], c[0]] = True
        okb = [a.tobytes() for a in ok]
        vokb = vok.tobytes()
        cost = None
        if bias is not None:
            cost = bias
        gx, gy = gc
        D2 = 0.41421356

        def h(ix, iy):
            dx, dy = abs(ix - gx), abs(iy - gy)
            return (max(dx, dy) + D2 * min(dx, dy)) * res

        open_ = []
        best = {}
        came = {}
        starts = [sl] if sl is not None else [l for l in layers]
        goals = (gl,) if gl is not None else tuple(layers)
        for l in starts:
            if not okb[l][sc[1] * nx + sc[0]]:
                continue
            k = ((l * ny + sc[1]) * nx + sc[0]) * 9 + 8
            best[k] = 0.0
            heapq.heappush(open_, (h(*sc), 0.0, k))
        found = None
        n_exp = 0
        while open_:
            f, g, k = heapq.heappop(open_)
            if best.get(k, 1e18) < g - 1e-9:
                continue
            d = k % 9
            c = k // 9
            ix = c % nx
            iy = (c // nx) % ny
            l = c // (nx * ny)
            if ix == gx and iy == gy and l in goals:
                found = k
                break
            n_exp += 1
            if n_exp > 4_000_000:
                break
            okl = okb[l]
            for nd in range(8):
                if d == 8:
                    tp = 0.0
                else:
                    tp = TURN[(nd - d) % 8]
                    if tp > 1e8:
                        continue
                dx, dy = DIRS[nd]
                jx, jy = ix + dx, iy + dy
                if jx < 0 or jy < 0 or jx >= nx or jy >= ny:
                    continue
                if not okl[jy * nx + jx]:
                    continue
                ng = g + STEP[nd] * res + tp
                if cost is not None:
                    ng += cost(l, jx, jy)
                nk = ((l * ny + jy) * nx + jx) * 9 + nd
                if ng < best.get(nk, 1e18):
                    best[nk] = ng
                    came[nk] = k
                    heapq.heappush(open_, (ng + h(jx, jy), ng, nk))
            ol = 1 - l
            if ol in layers and vokb[iy * nx + ix] and okb[ol][iy * nx + ix]:
                ng = g + via_cost
                nk = ((ol * ny + iy) * nx + ix) * 9 + 8
                if ng < best.get(nk, 1e18):
                    best[nk] = ng
                    came[nk] = k
                    heapq.heappush(open_, (ng + h(ix, iy), ng, nk))
        if found is None:
            return None
        nodes = []
        k = found
        while True:
            c = k // 9
            nodes.append((c // (nx * ny), c % nx, (c // nx) % ny))
            if k not in came:
                break
            k = came[k]
        nodes.reverse()
        runs = []
        cur_l, pts = nodes[0][0], [self.pos(nodes[0][1], nodes[0][2])]
        for (l, ix, iy) in nodes[1:]:
            p = self.pos(ix, iy)
            if l != cur_l:
                runs.append((cur_l, pts))
                cur_l, pts = l, [p]
            elif p != pts[-1]:
                pts.append(p)
        runs.append((cur_l, pts))
        out = []
        for i, (l, pts) in enumerate(runs):
            simp = [pts[0]]
            for p in pts[1:]:
                if len(simp) >= 2:
                    a, b = simp[-2], simp[-1]
                    if abs((b[0] - a[0]) * (p[1] - b[1]) - (b[1] - a[1]) * (p[0] - b[0])) < 1e-9:
                        simp[-1] = p
                        continue
                simp.append(p)
            dpts = [self.D(p) for p in simp]
            # snap the grid ends onto the true end points
            if i == 0:
                dpts[0] = sp
            if i == len(runs) - 1:
                if len(dpts) == 1:
                    dpts.append(gp)
                else:
                    dpts[-1] = gp
            out.append((l, dpts))
        if commit:
            self.commit(net, out, w)
        return out

    def commit(self, net, runs, w=W):
        for i, (l, pts) in enumerate(runs):
            self.world.path(l, net, pts, w)
            if i:
                self.world.via(net, pts[0] if len(pts) == 1 else runs[i - 1][1][-1])
