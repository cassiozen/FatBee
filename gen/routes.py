"""Placement of the non-matrix parts and all routing recipes for build_pcb.py."""
import math

import board as geo
import design
import layout
from router import BOTH, B, F, Grid, rot

DIODE = (1.45, 4.6)      # diode centre in key-local coords (x right, y toward the rear)
KEY = {k.name: k for k in design.KEYS}
SERVICE = {"J3": (-123.55, 46.36), "SW70": (-122.8, 12.35)}
CHARGER = (61.0, 51.9)
BATTERY = (46.0, 51.9)
# C165948: pegs 5.79 from PCB edge and 6.28 behind the connector mouth.
USB_HALF_DEPTH = 7.35 / 2
USB_INSET = USB_HALF_DEPTH - (6.28 - 5.79)
# PCM12 rear tabs reach 1.43 + 0.40 mm from the footprint origin. Move
# inwards along the existing slot axis, leaving 0.42 mm copper-to-edge.
POWER_INSET = 2.25
POWER_X = 83.0 + (POWER_INSET - 1.8) * math.sin(math.radians(geo.REAR_ANGLE))
POWER = (POWER_X, geo.rear(POWER_X) - POWER_INSET / math.cos(math.radians(geo.REAR_ANGLE)))


def landing(x, y):
    return x + geo.SHIFT_X, y + geo.SHIFT_Y


def M(x, y):
    """module-relative (x east, y north in the left-half frame) -> design"""
    return geo.LD((geo.MOD[0] + x, geo.MOD[1] + y))


def rel(p):
    """design -> module-relative"""
    q = rot(p, -geo.ANG_L)
    return (q[0] - geo.MOD[0], q[1] - geo.MOD[1])


def placement():
    """ref -> (design position, orientation) for back-side parts."""
    a = geo.ANG_L
    cx, cv = CHARGER
    return {
        # RF, high-voltage rail and crystal stay tightly grouped around the module.
        "U1": (M(0, 0), -90 + a),
        "C4": (M(12.2, -4.82), 180 + a),
        "L1": (M(9.6, -2.2), 90 + a),
        "C1": (M(12.2, -2.60), a),
        "C2": (M(12.2, -1.1), a),
        "C3": (M(9.6, 0.39), a),
        "Y1": (M(9.5, 2.93), 90 + a),
        "C5": (M(11.6, 4.05), a),
        "C6": (M(11.6, 1.55), a),
        "R8": (M(9.3, 5.75), a),
        "D70": (M(11.8, 5.75), 180 + a),
        "J3": (SERVICE["J3"], 0),
        "SW70": (SERVICE["SW70"], 0),
        # Flat centre facet: put USB protection close to the receptacle.
        "J1": ((0.0, geo.REAR - USB_INSET), 0),
        "U3": ((-0.2, geo.REAR - 11.55), -90),
        "R1": ((-2.45, geo.REAR - 9.8), -90),
        "R2": ((2.35, geo.REAR - 9.8), -90),
        "F1": ((3.25, 41.25), -90),
        # Load-sharing path beside the flexure; battery hardware farther along the rear rail.
        "D72": (landing(16.2, 48.6), 0),
        "Q1": (landing(15.5, 52.0), 90),
        "R7": (landing(19.9, 48.6), 0),
        "U2": (CHARGER, -90),
        "R5": ((cx - 2.8, cv - 1.0), 180),
        "D71": ((cx - 3.7, cv + 1.3), 180),
        "R6": ((cx - 5.15, cv - 0.6), 90),
        "C7": ((cx + 3.4, cv - 2.4), 0),
        "C8": ((cx + 3.3, cv + 1.14), 0),
        "SW71": (POWER, geo.REAR_ANGLE),
        "J2": (BATTERY, -90),
    }


ROW_DY = 7.0             # row line above the key centre (key-local)
WD = 0.25                # diode / row tracks
CA, SA = math.cos(math.radians(layout.SPLAY)), math.sin(math.radians(layout.SPLAY))

# --- lanes across the rear band (design V): B.Cu rows / USB / power, F.Cu columns / return
PORT = geo.PORT
ROW_V = [41.95, 42.40, 42.85, 43.30, 43.75]
USB_V = {"USB_DP": 44.30, "USB_DN": 44.75}
GNDA_V, VBUS_V, VSYS_V, GNDB_V = 45.35, 45.95, 46.60, 47.37
COL_V = {k: 43.97 + 0.41 * (k - 7) for k in range(7, 15)}
GND_TIE_R = landing(18.3, 41.5)

# --- left hand-over (module-relative): where each row lane meets its F.Cu trunk
ROW_LANE = {1: -9.00, 2: -8.39, 3: -7.78, 4: -7.17}
ROW_TVIA = {1: 5.4, 2: 6.1, 3: 6.8, 4: 7.5}
# vias under the module for the inner pad row, staggered to keep 0.2 between neighbours
VIA_Y = {36: -2.9, 38: -2.1, 40: -2.9, 42: -2.1, 43: -2.75, 45: -3.05, 47: -2.75, 49: -2.1, 50: -2.9, 52: -2.1}
COMB_X = {29: 5.4, 27: 4.6, 25: 5.4, 23: 4.6, 21: 5.4, 19: 4.6}
# outermost column lane behind the top row
NB_TOP = {z: geo.row_y(z, 0) + geo.TOP_ROW_BAND - 0.45 for z in "LR"}

# --- right half (design): row vias, staggered so every B.Cu lane ends on its own
ROW_FAN_X = {r: geo.SHIFT_X + 12.65 + 0.2*r for r in range(4)}
ROW_RVIA = {r: landing(13.86 + 0.8 * (4 - r), 43.75 - 0.8 * (4 - r)) for r in (1, 2, 3, 4)}

# B.Cu vertical lanes in the rigid centre and the vias feeding T/Y, G/H
# and B. Column 6 branches at the module to feed T and G on F.Cu.
ROW_LEFT = (-7.31, -6.66, -5.92, -5.25, -4.55)
ROW_RIGHT = (7.35, 6.94, 6.30, 5.66, 4.90)
SPINE_TAPS = {1: (ROW_LEFT[1], 38.6), 2: (ROW_RIGHT[2], 38.7), 3: (ROW_RIGHT[3], 39.9)}
COL6_TAP = (18.7, -7.3)  # module-local breakout to key 5
COL6_SPINE = (-7.35, 34.3)


def loc(k, lx, ly, ang):
    """key-local point -> half-local coords"""
    return rot(k.pt(lx, ly), -ang)


LANE = 0.46              # pitch of the trunk lanes


# Row taps live on the straight wings, not in the cylindrical sections.
TRUNK_L = {r: -38.35 - (4 - r)*LANE for r in range(1, 5)}
TRUNK_R = {r: 36.30 + (4 - r)*LANE for r in range(1, 5)}  # clear I's plated contact
TAP = 0.2      # tap via offset from its lane, clears the neighbouring trunk track


def lport(v):
    """left end of a strap lane, module-relative"""
    return rel((-PORT, v + geo.SHIFT_Y))


def col_turns():
    """Right half: col -> (right-local polyline from the top-row key, design X where it joins its lane).

    The lanes leave the band behind the top row on parallel 45 deg (design) tracks, 0.5 apart.
    """
    ar = geo.ANG_R
    out = {}
    # Fan-out datum above key 8, independent of the pin position on key 7.
    y8 = geo.row_y("R", 0) + 6.08
    a8 = geo.RD((46.4, y8))
    for k in (q for q in design.KEYS if q.zone == "R" and q.row == 0):
        p = loc(k, -5, -3.75, ar)
        if k.col == 8:
            y, pts = y8, []
        else:
            y = NB_TOP["R"] - 0.45 * (14 - k.col)
            pts = [] if k.col == 9 else [p, (p[0] + 1.5, p[1] + 1.5), (p[0] + 1.5, y)]
        const = a8[0] + a8[1] + (k.col - 8) * 0.5 * math.sqrt(2)
        pts.append(((const - (CA - SA) * y) / (CA + SA), y))
        out[k.col] = (pts, const - COL_V[k.col] - geo.SHIFT_Y)
    return out


class Ctx:
    def __init__(self, b, loops):
        self.b, self.w = b, b.world
        for name, pts, novia in keepouts():
            if novia:
                self.w.novia(pts)
        # Keep column turns away from the round ends, not just off the cut.
        for tip in geo.stop_centres():
            self.w.circle(BOTH, 0, tip, geo.STOP_DIAMETER/2 + 0.50)
        self.w.poly(BOTH, 0, antenna())
        self.gl = Grid(self.w, geo.ANG_L, (-154.0, -58.0, 3.0, 63.0))
        self.gr = Grid(self.w, geo.ANG_R, (-15.0, -58.0, 154.0, 63.0))
        self.gc = Grid(self.w, 0.0, (-16.0, 19.0, 41.0, geo.REAR + 1.5))
        self.gi = Grid(self.w, 0.0, (-28.0, -40.0, 23.0, 46.0))
        self.gp = Grid(self.w, 0.0, (12.0, 39.0, 115.0, 64.0))
        for g in (self.gl, self.gr, self.gc, self.gi, self.gp):
            g.set_board(loops)
        self.fail = []

    def n(self, name):
        return self.b.code(name)

    def go(self, g, net, a, bb, layers=BOTH, w=0.2, **kw):
        """A* between (layer|None, design pt) endpoints; records failures instead of raising."""
        r = g.route(self.n(net), a, bb, layers=layers, w=w, **kw)
        if r is None:
            self.fail.append((net, a, bb))
            print("  FAILED", net, [round(x, 2) for x in a[1]], [round(x, 2) for x in bb[1]])
        return r

    def line(self, layer, net, pts, w=0.2):
        self.w.path(layer, self.n(net), pts, w)

    def via(self, net, p):
        self.w.via(self.n(net), p)


def matrix_rows(c):
    b = c.b
    for k in design.KEYS:
        # switch pad 2 -> diode anode, straight between the centre hole and the side hole
        c.line(B, f"K{k.ref}", [k.pt(DIODE[0] + 1.65, -5.95), b.pad(f"D{k.ref}", 2)], WD)
    c.row_end = {}
    for zone, ang in (("L", geo.ANG_L), ("R", geo.ANG_R)):
        for r in range(layout.NROWS):
            row = [k for k in design.KEYS if k.row == r and k.zone == zone and k.name not in geo.SPINE_KEYS]
            y = geo.row_y(zone, r) + ROW_DY
            if zone == "L" and r == 0:
                y = geo.row_y("L", 0) + 5.75
            feet = []
            for k in row:
                kp = b.pad(f"D{k.ref}", 1)
                foot = rot((rot(kp, -ang)[0], y), ang)
                c.line(B, f"ROW{r}", [kp, foot], WD)
                feet.append(rot(kp, -ang)[0])
            x0, x1 = min(feet), max(feet)
            path = [(x0, y)]
            if zone == "L" and r == 0:
                # Esc now feeds the row from above. Pass below J3 so SWD can
                # still reach both pins directly on B.Cu.
                jx, _ = rot(SERVICE["J3"], -ang)
                path += [(jx + dx, y + dy) for dx, dy in
                         ((-5.5, 0), (-4, -1.5), (-4, -5.5), (-2.5, -7),
                          (2.5, -7), (4, -5.5), (4, -1.5), (5.5, 0))]
            if r == 4:
                # Pass between the moving stem and the wire-clip relief under the outer stab.
                # Extend the flat run past the clip so the 45° return clears the fixed Ø2 stop.
                space = KEY[zone + "SPC"]
                sx = loc(space, -12 if zone == "L" else 12, 0, ang)[0]
                path += [(sx - 7, y), (sx - 4, y - 3), (sx + 4, y - 3), (sx + 7, y)]
            c.line(B, f"ROW{r}", [rot(p, ang) for p in path + [(x1, y)]], WD)
            c.row_end[(zone, r)] = (x0, x1, y)


def trunks(c):
    """F.Cu trunks from the four outer row taps to the rear bus."""
    al, ar = geo.ANG_L, geo.ANG_R
    mx, my = geo.MOD
    # Turn inboard below the sockets of 4 and 8.
    left_band, right_band = 20.32, 23.53
    fan = 31.1
    for zone, ang, lanes in (("L", al, TRUNK_L), ("R", ar, TRUNK_R)):
        s = -1 if zone == "L" else 1
        for r in (4, 3, 2, 1):
            x0, x1, y = c.row_end[(zone, r)]
            xl = lanes[r]
            if r == 4:
                # Leave room beside C's enlarged socket pad and outside the stabilizer window.
                tx = -39.4 if zone == "L" else 40.35
                yb = geo.row_y(zone, 3) + 2.6
                pts = [(tx, y), (tx, yb), (xl, yb + abs(xl - tx))]
            else:
                pts = [(xl + TAP * s, y), (xl, y + TAP)]
            if zone == "L":
                # R is farther out than F. Shift the bundle between rows so it
                # clears both R's plated contact and D's right locating hole.
                if r > 1:
                    jog = 2.0 + (r-2)*0.55
                    pts += [(xl, jog), (xl-1, jog+1)]
                else:
                    pts = [(x-1, v) for x, v in pts]
                xl -= 1
            c.via(f"ROW{r}", rot(pts[0], ang))
            if zone == "L":
                # Step below H2 before rising between keys 3 and 4.
                yb = left_band - 0.45 * (4 - r)
                xn = mx + ROW_TVIA[r]
                turn = -41 - 0.2*r
                pts += [(xl, yb), (turn, yb), (turn - 2.2, yb - 2.2),
                        (xn, yb - 2.2), (xn, my + ROW_LANE[r])]
                c.line(F, f"ROW{r}", [rot(p, ang) for p in pts])
            else:
                # Keep the entire fan on the straight wing.
                xv, vv = ROW_RVIA[r]
                yb = right_band - 0.45 * (r - 1)
                xn = 31.1 + (4-r)*LANE
                pts += [(xl, yb), (xn, yb)]
                a = rot((xn, fan + 0.2 * r), ang)
                assert 0 < xv - a[0] < vv - a[1], (r, a)
                c.line(F, f"ROW{r}", [rot(p, ang) for p in pts] + [a, (xv, a[1] + xv - a[0]), (xv, vv)])


def stairs(c):
    """Top-row keys reach their column through lanes in the band behind the row (F.Cu)."""
    al = geo.ANG_L
    mx, my = geo.MOD
    for k in (q for q in design.KEYS if q.zone == "L" and q.row == 0 and q.col < 5):
        y = NB_TOP["L"] - 1.40 - 0.45 * k.col
        pad = design.COL_PADS[k.col]
        px = mx + rel(c.b.pad("U1", pad))[0]
        p = loc(k, -5, -3.75, al)
        pts = [p, (p[0] + 1.5, p[1] + 1.5), (p[0] + 1.5, y)]
        pts += [(px, y), (px, my + VIA_Y[pad])]
        c.line(F, f"COL{k.col}", [geo.LD(q) for q in pts])
    for col, (pts, xe) in col_turns().items():
        c.line(F, f"COL{col}", [geo.RD(q) for q in pts] + [(xe, COL_V[col] + geo.SHIFT_Y)])


def matrix_cols(c):
    for col, name in ((8, "7"), (9, "8")):
        end = geo.RD(col_turns()[col][0][0])
        c.go(c.gr, f"COL{col}", (None, KEY[name].pt(-5, -3.75)), (F, end))
    for col in range(layout.NCOLS):
        ks = sorted((k for k in design.KEYS if k.col == col and k.name not in geo.SPINE_KEYS),
                    key=lambda k: k.row)
        for ka, kb in zip(ks, ks[1:]):
            g = c.gl if ka.zone == "L" else c.gr
            if ka.name in ("4", "7", "8"):
                c.go(g, f"COL{col}", (None, kb.pt(-5, -3.75)), (None, ka.pt(-5, -3.75)))
            else:
                c.go(g, f"COL{col}", (F, kb.pt(-5, -3.75)), (F, ka.pt(-5, -3.75)), layers=(F,))


def tab(c):
    """Flexure lanes, USB, protection and the power hand-over on the rear tab (design frame)."""
    pad, via = c.b.pad, c.via
    def ln(layer, net, pts, w=0.2):
        """Insert one uninterrupted swept crossing wherever a lane leaves the centre."""
        path = []
        for i, (x, v) in enumerate(pts):
            if abs(x) < geo.BUS_START:
                path.append((x, v))
            else:
                sign = math.copysign(1, x)
                span = [(sign * geo.BUS_START, v), (sign * PORT, v + geo.SHIFT_Y),
                        (x, v + geo.SHIFT_Y)]
                path.extend(span[::-1] if i == 0 else span)
        c.line(layer, net, path, w)
    turns = col_turns()
    # Leave room for SPINE_TAPS on the rigid tab, outside both bend bands.
    for r, v in enumerate(ROW_V):
        left, right = ROW_LEFT[r], ROW_RIGHT[r]
        low = 36.25 + 0.43*r
        end = ROW_RVIA[4][0] if r == 4 else ROW_FAN_X[r]
        ln(B, f"ROW{r}", [(-PORT, v), (left, v), (left, low), (right, low), (right, v), (end, v)])
    for col, v in COL_V.items():
        if col == 7:
            # All four keys on COL7 now live on the spine.
            ln(F, "COL7", [(-PORT, v), (-5.98, v), (-5.98, 36.55), (-3, 36.55)])
            continue
        x = 5.98 - 0.41*(col-7)
        low = 36.55 + 0.41*(col-7)
        # Stagger the east turns between the row taps and R2 ground via.
        turn = 40.65 + 0.21*(col-8)
        ln(F, f"COL{col}", [(-PORT, v), (-x, v), (-x, low), (x-0.52, low),
                            (x-0.52, turn), (x, turn+0.52), (x, v), (turns[col][1], v)])
    ln(F, "COL6", [(-PORT, 43.3), (-6.95, 43.3), (-6.95, 42.85), (-7.35, 42.45), COL6_SPINE])
    c.go(c.gl, "COL6", (F, (-PORT, 43.3 + geo.SHIFT_Y)), (F, M(*COL6_TAP)), layers=(F,))
    u3 = {n: pad("U3", n) for n in range(1, 7)}
    e = geo.REAR
    # --- USB data: lanes -> TVS -> connector. D+ / D- pass straight through the SOT-23-6
    ln(B, "USB_DP", [(-PORT, USB_V["USB_DP"]), (-3.91, USB_V["USB_DP"]), (-3.91, 39.5), (-3.0, 38.59), (0.75, 38.59),
                     u3[4], u3[3]])
    ln(B, "USB_DN", [(-PORT, USB_V["USB_DN"]), (-3.48, USB_V["USB_DN"]), (-3.48, 39.8), (-2.87, 39.19),
                     (-1.15, 39.19), u3[6], u3[1]])
    a6, b6, a7, b7 = pad("J1", "A6"), pad("J1", "B6"), pad("J1", "A7"), pad("J1", "B7")
    ln(B, "USB_DP", [a6, (a6[0], e - 9.35), (1.0, e - 9.35), (1.0, e - 8.3), (b6[0], e - 8.05), b6])
    ln(B, "USB_DP", [(u3[3][0], e - 9.35), u3[3]])
    ln(B, "USB_DN", [a7, (a7[0], e - 8.25), (0.4, e - 8.4), (0.4, e - 8.7)])
    via("USB_DN", (0.4, e - 8.7))
    ln(F, "USB_DN", [(0.4, e - 8.7), (-0.75, e - 8.7), (u3[1][0], e - 9.1)])
    via("USB_DN", (u3[1][0], e - 9.1))
    ln(B, "USB_DN", [b7, (b7[0], e - 8.4), (u3[1][0], e - 8.8), u3[1]])
    # --- CC pull-downs
    a5, b5, r1, r2 = pad("J1", "A5"), pad("J1", "B5"), pad("R1", 1), pad("R2", 1)
    ln(B, "CC1", [a5, (a5[0], e - 8.2), (a5[0] - (e - 8.2 - r1[1]), r1[1]), r1])
    ln(B, "CC2", [b5, (b5[0], e - 8.1), (r2[0], e - 8.1 - (r2[0] - b5[0])), r2])
    # Join the two VBUS contacts under the connector body between its locating pins.
    a4, a9, f1, f2 = pad("J1", "A4"), pad("J1", "A9"), pad("F1", 1), pad("F1", 2)
    # Turn just beyond the ends of B8/B5, before the locating holes.
    turn = a4[1] + 0.60
    ln(B, "VBUS_C", [a4, (a4[0], turn), (a4[0]+0.68, turn+0.68), (a9[0]-0.68, turn+0.68),
                     (a9[0], turn), a9], 0.3)
    ln(B, "VBUS_C", [a9, (a9[0], e - 8.04), (f1[0], e - 8.04 - (f1[0] - a9[0])), f1], 0.3)
    # Carry the supply buses between the two pairs of through-hole shield stakes.
    d72k, d72a, r7 = pad("D72", 1), pad("D72", 2), pad("R7", 2)
    for net, v, nx, jv, xe in (("VBUS", VBUS_V, 5.23, 50.70, d72a[0]),
                               ("VSYS", VSYS_V, 5.87, 51.58, d72k[0])):
        vx = nx if net == "VBUS" else 6.25
        ln(F, net, [(-vx, jv), (vx, jv)], 0.4)
        for s, end in ((-1, -PORT), (1, xe)):
            ln(B, net, [(end, v), (s * nx, v), (s * nx, 49.15), (s * vx, 49.15 + vx - nx), (s * vx, jv)], 0.4)
            via(net, (s * vx, jv))
    vtap = (1.98, 40.32)
    ln(F, "VBUS", [(1.6, 50.70), (1.6, 42.25), vtap, (u3[5][0], vtap[1])], 0.4)
    via("VBUS", (u3[5][0], vtap[1]))
    via("VBUS", vtap)
    ln(B, "VBUS", [(u3[5][0], vtap[1]), u3[5]], 0.3)
    ln(B, "VBUS", [vtap, (f2[0], vtap[1]), f2], 0.4)
    # --- TVS straight-through links and ground
    ln(B, "GND", [u3[2], (u3[2][0], e - 11.4)], 0.3)
    via("GND", (u3[2][0], e - 11.4))
    via("GND", (pad("R2", 2)[0], e - 11.4))
    # Ground on both faces of the left flexure: the outer return parallels VSYS
    # and links the controller ground plane directly to the connector shell.
    a1, a12, r1g, r2g = pad("J1", "A1"), pad("J1", "A12"), pad("R1", 2), pad("R2", 2)
    ln(B, "GND", [(-PORT, GNDA_V), (a1[0], GNDA_V), a1], 0.3)
    ln(B, "GND", [r1g, (r1g[0], e - 11.4)], 0.3)
    via("GND", (r1g[0], e - 11.4))
    ln(B, "GND", [r2g, (r2g[0], e - 11.4)], 0.3)
    ln(B, "GND", [a12, (a12[0], 47.21), (4.20, 46.21), (4.20, GNDA_V), (r7[0], GNDA_V)], 0.3)
    c.line(B, "GND", [(r7[0], GNDA_V + geo.SHIFT_Y), r7], 0.3)
    legs = [c.b.pad("J1", "SH", i) for i in range(4)]
    for s, gp in ((-1, a1), (1, a12)):
        lo = min((p for p in legs if p[0] * s > 0), key=lambda p: p[1])
        hi = max((p for p in legs if p[0] * s > 0), key=lambda p: p[1])
        ln(B, "GND", [hi, lo], 0.4)
        ln(B, "GND", [(gp[0], e - 6.8), (lo[0], e - 6.8)], 0.3)
        if s < 0:
            tie = M(16.7, 0.7)
            via("GND", tie)
            c.line(F, "GND", [tie, (-PORT, GNDB_V + geo.SHIFT_Y)], 0.35)
            ln(F, "GND", [(-PORT, GNDB_V), (-5.65, GNDB_V), (-5.65, lo[1]), lo], 0.35)
    # the two sides only meet through the connector shell otherwise
    front = sorted(p for p in legs if p[1] > e - 4)
    ln(F, "GND", front, 0.4)
    # --- key 6
    d8 = pad(f"D{KEY['6'].ref}", 1)
    ln(B, "ROW0", [(d8[0], 36.25), d8], WD)
    c.go(c.gc, "COL7", (F, KEY["6"].pt(-5, -3.75)), (F, (-3.0, 36.55)), layers=(F,))


def controller(c):
    """Module fan-out, its passives and the strap hand-over (module-relative frame)."""
    b = c.b

    def R(ref, n):
        return rel(b.pad(ref, n))

    def U(n):
        return rel(b.pad("U1", n))

    def ln(layer, net, pts, w=0.2):
        c.line(layer, net, [M(*p) for p in pts], w)

    def via(net, p):
        c.via(net, M(*p))

    mx, my = geo.MOD
    # The inner rim of key 5 carries the bundle down from the flexure.
    def drop(v, y, turn):
        px, py = lport(v)
        return [(px, py), (turn, py), (turn - (py - y), y)]

    for r in (1, 2, 3, 4):
        y = ROW_LANE[r]
        p = U(design.ROW_PADS[r])
        ln(B, f"ROW{r}", drop(ROW_V[r], y, 18.95 - 0.18 * r) + [(p[0], y), p])
        via(f"ROW{r}", (ROW_TVIA[r], y))
    x0, x1, yl = c.row_end[("L", 0)]
    ex, ey = loc(KEY["4"], 0.6, 0, geo.ANG_L)[0] - mx, yl - my
    px, py = lport(ROW_V[0])
    ln(B, "ROW0", [(px, py), (px, ey + px - ex), (ex, ey)])
    p = U(design.ROW_PADS[0])
    ln(B, "ROW0", [(p[0], ey), p])
    # --- USB data
    for net, n, y, turn in (("USB_DP", 35, -6.56, 18.05), ("USB_DN", 34, -6.15, 17.88)):
        p = U(n)
        ln(B, net, drop(USB_V[net], y, turn) + [(p[0], y), p])
    # --- power: VBUS detect, VDDH supply, DC/DC inductor, decoupling
    c41, c42, c11, l11, l12 = R("C4", 1), R("C4", 2), R("C1", 1), R("L1", 1), R("L1", 2)
    ln(B, "GND", drop(GNDA_V, -5.69, 17.68) + [(c42[0], -5.69), c42, (U(33)[0], c42[1]), U(33)], 0.3)
    ln(B, "GND", [(8.25, c42[1]), (8.25, -5.32)], 0.3)
    via("GND", (8.25, -5.32))
    ln(B, "VBUS", drop(VBUS_V, c41[1], 17.4) + [c41], 0.4)
    p = U(32)
    ln(B, "VBUS", [p, (8.0, p[1]), (8.08, -4.08), (10.55, -4.08), (10.67, -3.96), (12.115, -3.96), c41], 0.2)
    p = U(30)
    ln(B, "VSYS", drop(VSYS_V, -3.64, 17.1) + [(12.65, -3.64), (12.17, -3.16), (11.985, -3.16), c11, (c11[0], p[1])], 0.35)
    ln(B, "VSYS", [(c11[0], p[1]), p], 0.3)
    p = U(31)
    ln(B, "DCCH", [p, (l11[0] - 0.3, p[1])], 0.25)
    p = U(28)
    ln(B, "VDD", [p, (l12[0] - 0.3, p[1])], 0.25)
    ln(B, "VDD", [l12, R("C2", 1)], 0.3)
    ln(B, "VDD", [(R("C3", 1)[0], l12[1]), R("C3", 1)], 0.25)
    # --- 32 kHz crystal, LED
    for n, ref, cap, dy in ((17, 1, "C5", 0.6), (18, 2, "C6", -0.6)):
        p, y1 = U(n), R("Y1", ref)
        ln(B, f"XL{ref}", [p, (7.95, p[1]), (8.55, p[1] + dy), (8.9, p[1] + dy)])
        ln(B, f"XL{ref}", [y1, R(cap, 1)])
    p, r8 = U(16), R("R8", 1)
    ln(B, "LED", [p, (7.9, p[1]), (7.9, 5.2), (7.9 + r8[1] - 5.2, r8[1]), r8])
    ln(B, "LED_A", [R("R8", 2), R("D70", 2)])
    # --- columns 9..14: east inner pads -> via comb -> F.Cu -> strap lane
    for n, vx in COMB_X.items():
        net = design.MODULE_NETS[n]
        p = U(n)
        ln(B, net, [p, (vx, p[1])])
        via(net, (vx, p[1]))
        col = int(net[3:])
        y = -4.15 + 0.45 * (col - 7)
        ln(F, net, drop(COL_V[col], y, 18.5 - 0.22 * (col - 7)) +
           [(9.5 + p[1] - y, y), (9.5, p[1]), (vx, p[1])])
    # --- south inner pads: via under the module
    for n, vy in VIA_Y.items():
        net = design.MODULE_NETS[n]
        p = U(n)
        ln(B, net, [p, (p[0], vy)])
        via(net, (p[0], vy))
    y7 = -4.15
    for col in (7, 8):
        y = y7 + 0.45 * (col - 7)
        p = U(design.COL_PADS[col])
        ln(F, f"COL{col}", drop(COL_V[col], y, 18.5 - 0.22 * (col - 7)) +
           [(p[0], y), (p[0], VIA_Y[design.COL_PADS[col]])])
    for col in (5, 6):
        p = rel(KEY[str(col-1)].pt(-5, -3.75))
        n = design.COL_PADS[col]
        y = -6.05 if col == 5 else -4.7
        x = U(n)[0]
        pts = [p, (p[0] + 1.5, p[1] + 1.5)]
        if col == 6:
            pts += [(p[0] + 1.5, COL6_TAP[1]), COL6_TAP, (16.1, y)]
        else:
            pts += [(p[0] + 1.5, y), (7.3, y), (6.6, y + 0.7)]
            y += 0.7
        ln(F, f"COL{col}", pts + [(x, y), (x, VIA_Y[n])])
    # --- ground
    p55, p15, p1, p2 = U(55), U(15), U(1), U(2)
    ln(B, "GND", [p55, (p55[0], 0.2), (-2.3, 0.2), (-2.3, 3.0), (p2[0], 3.0 + (-2.3 - p2[0])), p2])
    ln(B, "GND", [p15, (p15[0], 5.55), (p1[0], 5.55), p1], 0.3)
    ln(B, "GND", [(p2[0], 5.55), p2], 0.3)
    ln(B, "GND", [(p15[0], 5.55), (p15[0], 6.65), (18.3, 6.65), (18.3, 0.7)], 0.3)
    c12, c22, c32, c62, c52, d70 = R("C1", 2), R("C2", 2), R("C3", 2), R("C6", 2), R("C5", 2), R("D70", 1)
    ln(B, "GND", [c12, c22], 0.3)
    ln(B, "GND", [(c12[0], -2.1), (14.4, -2.1), (17.2, 0.7), (18.3, 0.7)], 0.3)
    ln(B, "GND", [(16.7, 0.7), (17.2, 0.7)], 0.3)
    ln(B, "GND", [c32, (c62[0], c32[1]), c62, c52, (c52[0], d70[1] - (d70[0] - c52[0])), d70, (d70[0], 6.65)], 0.3)


def service(c):
    """Service strip between the macro keys and the left end of the typing block."""
    pad = c.b.pad
    def S(x, y):
        return M(x + layout.PITCH_X - 2, y)
    # The antenna keep-out separates the service-side pour from the radio.
    # Carry its return alongside SWDCLK and rejoin both pours west of the antenna.
    tie = M(-20, -4.65)
    # U1 also has its own keep-out down to local y=-6.2, starting at x=-4.
    c.line(B, "GND", [pad("U1", 55), M(-3.75, -6.26), M(-3.95, -6.46),
                      M(-18.19, -6.46), tie], 0.25)
    c.via("GND", tie)
    # Keep both programming signals on the socket side around the antenna.
    for name, pin, y in (("SWDCLK", 53, -6.97), ("SWDIO", 51, -7.60)):
        x = rel(pad("U1", pin))[0]
        c.line(B, name, [pad("U1", pin), M(x, y + 1), M(x - 1, y), S(-58, y),
                         S(-60, y + 2), S(-79, y + 2), S(-81, y), S(-82, y)])
    # Reach the upper pin first; otherwise the clock blocks the data lane.
    c.go(c.gl, "SWDIO", (B, S(-82, -7.60)), (B, pad("J3", 2)), layers=(B,))
    c.go(c.gl, "SWDCLK", (B, S(-82, -6.97)), (B, pad("J3", 4)), layers=(B,))
    # VDD is only the probe's target voltage sense. Keep it and reset above COL0.
    x = rel(pad("U1", 40))[0]
    c.line(F, "RESET", [M(x, VIA_Y[40]), M(x, -1.96), M(2.77, -1.38), M(-2.42, -1.38),
                        M(-2.98, -1.94), M(-2.98, -6.25), M(-3.69, -6.96), S(-78, -6.96)])
    c.go(c.gl, "VDD", (B, pad("C2", 1)), (F, M(-3.47, -3)))
    c.line(F, "VDD", [M(-3.47, -3), M(-3.47, -5.87), M(-4.06, -6.46), S(-56, -6.46),
                      S(-57, -5.46), S(-78, -5.46)])
    c.go(c.gl, "VDD", (F, S(-78, -5.46)), (None, pad("J3", 1)))
    c.go(c.gl, "RESET", (F, S(-78, -6.96)), (B, pad("SW70", 1)))


def right_hand_over(c):
    """Matrix hand-over and USB/battery supply selection near the right flexure."""
    pad, ln, via = c.b.pad, c.line, c.via
    # --- rows: strap lane -> via; row 0 runs on behind key 7 to its row line
    for r in (1, 2, 3):
        xv, vv = ROW_RVIA[r]
        y = ROW_V[r] + geo.SHIFT_Y
        ln(B, f"ROW{r}", [(ROW_FAN_X[r], y), (ROW_FAN_X[r] + y - vv, vv), (xv, vv)])
    for r in (1, 2, 3, 4):
        via(f"ROW{r}", ROW_RVIA[r])
    _, _, y = c.row_end[("R", 0)]
    xa = ((ROW_FAN_X[0] + ROW_V[0] + geo.SHIFT_Y) - (CA - SA) * y) / (CA + SA)
    ln(B, "ROW0", [(ROW_FAN_X[0], ROW_V[0] + geo.SHIFT_Y), geo.RD((xa, y))])
    # --- power lanes end on the load-sharing parts
    d72k, d72a = pad("D72", 1), pad("D72", 2)
    ln(B, "VSYS", [(d72k[0], VSYS_V + geo.SHIFT_Y), d72k, pad("Q1", 2)], 0.4)
    ln(B, "VBUS", [(d72a[0], VBUS_V + geo.SHIFT_Y), d72a], 0.4)
    ln(B, "VBUS", [d72a, pad("R7", 1)], 0.3)
    g = pad("Q1", 1)
    ln(B, "VBUS", [d72a, (d72a[0], 49.7 + geo.SHIFT_Y), (g[0] + 0.15, 49.7 + geo.SHIFT_Y + d72a[0] - g[0] - 0.15)])
    via("GND", GND_TIE_R)
    ln(B, "GND", [(GND_TIE_R[0], GNDA_V + geo.SHIFT_Y), GND_TIE_R], 0.3)
    r72 = pad("R7", 2)
    ln(B, "GND", [r72, (r72[0] + 0.79, r72[1])], 0.3)
    via("GND", (r72[0] + 0.79, r72[1]))


def battery(c):
    """Local charger traces, then the wider supply runs along the rear rail."""
    pad = c.b.pad

    def connect(net, a, b, w=0.2, layers=(B,)):
        c.go(c.gp, net, (B, pad(*a)), (B, pad(*b)), layers=layers, w=w)

    for net, a, b in (("PROG", ("R5", 1), ("U2", 5)), ("STAT", ("D71", 1), ("U2", 1)),
                      ("CHG_A", ("R6", 2), ("D71", 2))):
        connect(net, a, b)
    connect("VBUS", ("R6", 1), ("C7", 1), 0.4)
    connect("VBUS", ("U2", 4), ("C7", 1), 0.4)
    connect("VBAT", ("U2", 3), ("C8", 1), 0.4)
    for ref, dx, dv in (("C8", 1.1, 0), ("C7", 0, 1.05), ("R5", -0.9, 0), ("U2", 0, -1.16)):
        x, v = pad(ref, 2)
        drop = (x + dx, v + dv)
        c.line(B, "GND", [(x, v), drop], 0.3)
        c.via("GND", drop)
    connect("VBAT", ("SW71", 1), ("C8", 1), 0.5)
    connect("BAT+", ("SW71", 2), ("J2", 1), 0.5)
    connect("VBAT", ("Q1", 3), ("C8", 1), 0.5, BOTH)
    connect("VBUS", ("D72", 2), ("C7", 1), 0.5, BOTH)


def spine_links(c):
    """Feed the centre from the rear, leaving the front edge free of traces."""
    def go(net, start, end, layers=BOTH):
        c.go(c.gi, net, start, end, layers=layers, box=(-26, -33, 22, 41))

    def contact(name):
        return F, KEY[name].pt(-5, -3.75)

    def cathode(name):
        return B, c.b.pad(f"D{KEY[name].ref}", 1)

    for row, point in SPINE_TAPS.items():
        c.via(f"ROW{row}", point)
    for a, b in (("B", "H"), ("H", "Y"), ("Y", "6"), ("G", "T")):
        go(f"COL{KEY[a].col}", contact(a), contact(b), (F,))
    go("COL6", (F, COL6_SPINE), contact("T"), (F,))
    go("ROW1", cathode("T"), cathode("Y"))
    go("ROW2", cathode("G"), cathode("H"))
    for row, name in enumerate(("T", "H", "B"), 1):
        go(f"ROW{row}", (F, SPINE_TAPS[row]), cathode(name))


def antenna():
    """Copper-free region under the antenna and extending 10 mm past its west end."""
    # Bevel only outside the module body so the service traces can pass its grounded end.
    return [M(-17.75, -5.95), M(-4.55, -5.95), M(-3.95, -5.3), M(-3.95, 9.0), M(-17.75, 9.0)]


def keepouts():
    """(name, design polygon, vias forbidden) areas the ground pours must stay out of."""
    out = []
    for s in (-1, 1):
        out.append(("transition", [(s * 8, -57), (s * 30.3, -57), (s * 30.3, 58), (s * 8, 58)], True))
        # Keep pours and stitching vias away from the spacebar stops
        # and the two bends as they extend beyond the transition.
        for extent, low, high in ((geo.SPACE_ROOT[0] + 2.5, -56, -26.8),
                                  (35.2, -15, 9), (33, 19, 27)):
            out.append(("relief", [(s*30, low), (s*extent, low), (s*extent, high), (s*30, high)], True))
    out.append(("antenna", antenna(), True))
    return out


def _inside(p, poly):
    sgn = 0
    for a, b in zip(poly, poly[1:] + poly[:1]):
        cr = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        if cr and sgn and (cr > 0) != (sgn > 0):
            return False
        sgn = cr or sgn
    return True


def stitch(c, blocked):
    """GND vias tying the two pours together wherever both layers are free. blocked(p): under a part."""
    keep = [k[1] for k in keepouts()] + [[M(-8.4, -5.9), M(8.4, -5.9), M(8.4, 5.9), M(-8.4, 5.9)]]
    ex, ey = layout.PITCH_X / 2, layout.PITCH_Y / 2
    cands = []
    for k in design.KEYS:
        if k.zone in "LR":
            g = c.gl if k.zone == "L" else c.gr
            cands += [(g, k.pt(x, y)) for x in (-ex, 0, ex) for y in (-ey, 0, ey) if x or y]
    cands += [(c.gl, M(-3.0 + 2.5 * i, -9.5 + 2.5 * j)) for i in range(9) for j in range(8)]
    cands += [(c.gl, (x, v)) for x in range(-138, -27, 4) for v in (51.5, 55.0, 58.5, 61.5)]
    cands += [(c.gr, (x, v)) for x in range(14, 139, 4) for v in (48.5, 52.0, 55.5, 59.0, 61.5)]
    cands += [(c.gc, (-7.5 + 3.0 * i, v)) for i in range(6) for v in (37.5, 40.0, geo.REAR - 5.0, geo.REAR - 1.5)]
    pts = []
    for g, p in cands:
        cx, cy = g.cell(g.L(p))
        if not (3 <= cx < g.nx - 3 and 3 <= cy < g.ny - 3):
            continue
        win = (slice(cy - 2, cy + 3), slice(cx - 2, cx + 3))
        if g.vown[win].any() or g.own[F][win].any() or g.own[B][win].any():
            continue
        if any(math.dist(p, q) < 3.0 for q in pts) or any(_inside(p, poly) for poly in keep) or blocked(p):
            continue
        c.via("GND", p)
        pts.append(p)
    c.stitch = pts
    print("stitching vias:", len(pts))


def route_all(b, loops, stage, blocked=None):
    c = Ctx(b, loops)
    b.ctx = c
    matrix_rows(c)
    trunks(c)
    stairs(c)
    if stage != "matrix":
        tab(c)
        controller(c)
        right_hand_over(c)
        spine_links(c)
    matrix_cols(c)
    if stage != "matrix":
        service(c)
        battery(c)
    c.stitch = []
    if stage == "all":
        stitch(c, blocked)
    print("failed:", len(c.fail))
