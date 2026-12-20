"""Mechanical definition of the PCB: frames, outline cuts, flexures and part placement.

Design coordinates: X right, V toward the rear, origin on the tent ridge (see layout.py).
Two stopped seams flank the six-key centre. A short, independent horizontal
slot below 6 allows local movement toward the recessed T/Y seats.
"""
import math

import design
import layout
from router import rot

ANG_L, ANG_R = -layout.SPLAY, layout.SPLAY   # key-row direction of each half


def LD(p):
    """left-half local -> design"""
    return rot(p, ANG_L)


def RD(p):
    return rot(p, ANG_R)


# Board edge relative to the keys; the case cavity is this outline + 0.75 mm:
EDGE_BOTTOM = 12.25                   # in front of the bottom row of key centres
TOP_ROW_BAND = 9.69                   # top-row routing datum, not a board edge
HALF_WIDTH = 149.15                   # equal margins from X=0; clears Esc's outer socket pad
REAR = 55.25             # flat at the USB connector only
REAR_ANGLE = 3.5         # degrees from horizontal, mirrored about the ridge
REAR_RADIUS = 4.0
FLAT_X = 12.0            # short straight land for a centred USB opening
SLOT = 1.10              # routed width, with clearance for a Ø1.0 mm tool
SHIFT_X = layout.PITCH_X * math.cos(math.radians(layout.SPLAY))
SHIFT_Y = layout.PITCH_X * math.sin(math.radians(layout.SPLAY))
BUS_START, PORT = 7.4, 12.6 + SHIFT_X
BUS_SPAN = (8.4, 29.8)
BUS_BAND = (41.5, 47.9)        # V range before adding the rear bus sweep
SPINE_KEYS = frozenset(("6", "T", "Y", "G", "H", "B"))
STOP_DIAMETER = 2.0            # milled as part of the slot, never an overlapping drill
STOP_Y = REAR - 22.0 - STOP_DIAMETER/2
SPACE_ROOT = (38.0, -30.30)   # outer stop above the right spacebar; mirror for left
# Offset 0.5 mm left to clear COL7 and ROW3. The two Ø2 ends give 7 mm overall.
SIX_TY = ((-3.0, 20.35), (2.0, 20.35))
CENTRE_POST = (0, -42)
CENTRE_WINDOW = 8.60     # routed, for the existing Ø6 plate support

# nRF52840 module on the left half, left-local frame, antenna pointing west.
MOD = (-38.4 - layout.PITCH_X, 45.05)


def rear(x):
    span = max(0, abs(x) - FLAT_X)
    return REAR + span * math.tan(math.radians(REAR_ANGLE)) + min(span/18, 1)*1.35


def sweep(x):
    """Rise in plan of a rear bus lane (USB to the shifted wing landing)."""
    return (abs(x) - BUS_START)*SHIFT_Y/(PORT - BUS_START)


def stabilizer_cuts():
    """PCB pockets under the four Choc stems and rear wire clips, with tool radii."""
    for key in design.KEYS:
        if key.name not in ("LSPC", "RSPC"):
            continue
        for x in (-12, 12):
            for y, w, h, radius in ((0, 4.8, 4.9, 0.75), (7.05, 4.2, 3.7, 0.55)):
                pts = []
                for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
                    for j in range(9):
                        a = (i + j / 8) * math.pi / 2
                        pts.append(key.pt(x + sx * (w/2 - radius) + radius * math.cos(a),
                                          y + sy * (h/2 - radius) + radius * math.sin(a)))
                yield pts
                # Keep the webs beside the centre post symmetric despite
                # KLE rounding. Only the wire-clip pockets join the seam.
                if x * key.x < 0:
                    yield [(-px, v) for px, v in reversed(pts)]


def rounded_path(points):
    """Blend the slot centreline at each elbow with a tangent quadratic."""
    out = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        ab, bc = math.dist(a, b), math.dist(b, c)
        run = min(1.65, 0.43*ab, 0.43*bc)
        start = [y + (x-y)*run/ab for x, y in zip(a, b)]
        end = [y + (z-y)*run/bc for y, z in zip(b, c)]
        for i in range(7):
            t = i/6
            out.append(tuple((1-t)**2*x + 2*t*(1-t)*y + t*t*z for x, y, z in zip(start, b, end)))
    return out + [points[-1]]


def relief_paths():
    """Left and right seams to the spacebars, then the short 6–T/Y slot.

    Follow R/T and F/G on the left, Y/U and H/J on the right. The sockets
    all face the same way, so neither their pads nor the paths are mirrors.
    """
    # Turn between the T socket pad and H9 without opening the pin bore.
    left = [(-9.9, STOP_Y), (-9.9, 30), (-10.75, 29.2), (-10.75, 22),
            (-20.65, 22), (-20.65, 13.5), (-22.9, 11.2), (-22.9, 8.2),
            (-20.38, 6.36), (-20.05, -5.1), (-21.55, -7.7),
            (-21.55, -13.45), (-13.9, -14.85), (-10.65, -14.85),
            (-10.65, -31.6), (-10.34, -34.55)]
    # Follow U inward to clear its outer socket land.
    right = [(10, STOP_Y), (10, 30.9), (7.8, 28.7), (7.8, 22.14),
             (16.05, 22.14), (16.05, 13.2), (13.70, 10.66), (13.70, 5.2),
             (18.3, 1.1), (18.3, -5.8), (17.4, -8.3), (17.4, -14.25),
             (13.7, -14.85), (9.9, -14.85), (9.9, -31.5), (10.34, -34.55)]
    # Change direction inside the clip windows. Leave all four stem
    # windows independent and the entire front perimeter intact.
    seams = [rounded_path(path) + [(s*13.4, -32.7), (s*29, -30.85),
                                   (s*34.17, -31.65), (s*SPACE_ROOT[0], SPACE_ROOT[1])]
             for s, path in ((-1, left), (1, right))]
    return [*seams, SIX_TY]


def stop_centres():
    return [p for path in relief_paths() for p in (path[0], path[-1])]


def circle(centre, diameter):
    x, y = centre
    return [(x + diameter/2*math.cos(i*math.pi/48),
             y + diameter/2*math.sin(i*math.pi/48)) for i in range(96)]


def cuts():
    """Routed slots as centre lines (polyline, width SLOT) and plain polygons to remove."""
    polys = list(stabilizer_cuts())
    polys.extend(circle(p, STOP_DIAMETER) for p in stop_centres())
    polys.append(circle(CENTRE_POST, CENTRE_WINDOW))
    return relief_paths(), polys


def row_y(zone, row):
    """Half-local y of a key row."""
    ang = ANG_L if zone == "L" else ANG_R
    return next(rot((k.x, k.v), -ang)[1] for k in design.KEYS if k.zone == zone and k.row == row and k.rot == ang)


def half(zone):
    """One half: splayed rear and front with a tangent radius at the outer shoulder."""
    sg, ang = (-1, ANG_L) if zone == "L" else (1, ANG_R)
    side = sg * HALF_WIDTH
    bottom = min(row_y(z, layout.NROWS - 1) for z in "LR") - EDGE_BOTTOM
    t = math.tan(math.radians(ang))
    c = math.cos(math.radians(ang))
    radius = REAR_RADIUS
    angle = math.radians(REAR_ANGLE)
    xc = side - sg * radius
    vc = rear(xc) - radius / math.cos(angle)
    shoulder = [(xc + sg * radius * math.cos(a), vc + radius * math.sin(a))
                for a in (i * (math.pi / 2 + angle) / 24 for i in range(24, -1, -1))]
    return [(0, REAR), (sg * FLAT_X, REAR), (sg*30, rear(30)), *shoulder,
            (side, side * t + bottom / c), (0, bottom / c)]


def body():
    """Polygons whose union is the uncut board."""
    return [half("L"), half("R")]


# The six screw bosses pass through the PCB without clamping it. H3 alone
# follows the left Shift overhang; H8 stays in the gap by the arrow keys.
LEFT_SHIFT = next(k for k in design.KEYS if k.name == "LSFT")
BOSS_HOLES = {
    "H1": LD((-105.85, 21.10)), "H6": RD((105.85, 21.10)),
    "H3": LEFT_SHIFT.pt(-12.5, -0.5), "H8": RD((120.95, -33.03)),
    "H4": LD((-45.95, -33.03)), "H7": RD((45.95, -33.03)),
}
PIN_HOLES = {
    "H2": LD((-46.55, row_y("L", 0) - layout.PITCH_Y/2)),
    "H5": RD((49.15, 20.61)),
    # Clear R's socket while retaining the web at the left slot elbow.
    "H9": LD((-24.3, row_y("L", 1) - layout.PITCH_Y/2)),
    "H10": RD((20.6, row_y("R", 1) - layout.PITCH_Y/2)),
}
DRILLED_SUPPORTS = {**BOSS_HOLES, **PIN_HOLES}
BOSS_BORE, PIN_BORE = 4.1, 2.2
