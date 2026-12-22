"""B2 exterior: split-aligned palm rest, flat base and plate-matched rear lift.

Each surface is a clamped cubic B-spline. Adjacent patches share their
boundary control points, so the shell sews without a mesh-to-STEP conversion.
"""
import math

import cadquery as cq
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.Geom import Geom_BSplineSurface
from OCP.TColgp import TColgp_Array2OfPnt
from OCP.TColStd import TColStd_Array1OfInteger, TColStd_Array1OfReal
from OCP.gp import gp_Pnt, gp_Vec

import build_plate as plate
import layout

# Rise is above the tray lip at the keys; nose height is measured from the desk.
PALM = dict(nose_y=-140, rear_y=-65.2, edge=2.2, rise=7.6, nose_height=10.1, nose_tent=0.40,
            side_inset=2.4, corner_radius=24, centre_radius=90)
SPLAY = math.radians(layout.SPLAY)
REAR_OFFSET = 2.2  # independent of the wider side margins
ARCH = dict(start_y=20, end_y=56, rise=8.0, landing=20.0, floor_extra=0.65,
            base_bevel=0.8, floor_radius=1.6)


def _knots(count):
    n = count - 2
    values = TColStd_Array1OfReal(1, n)
    mults = TColStd_Array1OfInteger(1, n)
    for i in range(1, n+1):
        values.SetValue(i, (i-1)/(n-1))
        mults.SetValue(i, 4 if i in (1, n) else 1)
    return values, mults


def _face(net):
    rows, cols, _ = net.shape
    poles = TColgp_Array2OfPnt(1, rows, 1, cols)
    for i, row in enumerate(net, 1):
        for j, point in enumerate(row, 1):
            poles.SetValue(i, j, gp_Pnt(*point))
    u, um = _knots(rows)
    v, vm = _knots(cols)
    surface = Geom_BSplineSurface(poles, u, v, um, vm, 3, 3)
    return cq.Face(BRepBuilderAPI_MakeFace(surface, 1e-7).Face())


def _ease(x):
    x = np.clip(x, 0, 1)
    return x*x*(3-2*x)


def lift(x, y, inner=False):
    """Offset the faceplate vertically, blending each straight wing into the desk."""
    a = ARCH
    height = _tent(x) - plate.RISE + a["rise"]
    # A quadratic joins the wing and desk tangentially over the landing width.
    h = a["landing"] * math.tan(plate.ANGLE) / 2
    height = np.where(height >= h, height, np.maximum(height+h, 0)**2 / (4*h))
    if inner:
        height *= 1 + a["floor_extra"]/a["rise"]
    # The battery rail ends at Y=17.4; the floor stays flat until past it.
    return height * _ease((y-a["start_y"])/(a["end_y"]-a["start_y"]))


def _tent(x):
    start, _ = plate.arc(plate.ANGLE)
    run = np.clip(abs(x)-plate.FLAT, 0, start-plate.FLAT)
    return (plate.RISE - plate.RADIUS + np.sqrt(plate.RADIUS**2-run**2)
            - np.maximum(abs(x)-start, 0)*math.tan(plate.ANGLE))


def _palm_line(x):
    return PALM["rear_y"] + math.tan(SPLAY)*(np.hypot(x, 4)-4)


def _lip(x, y):
    # Raise the rear rim over J1 to retain the roof above the plug.
    return _tent(x) - 0.7 + 0.7*np.exp(-(x/15)**4)*_ease((y-40)/16)


def _front_v(x, inset=0):
    """Two split-parallel lines with a small tangent blend at the centre."""
    r = PALM["centre_radius"] - inset
    u = abs(x)
    tangent = r*math.sin(SPLAY)
    arc = r - np.sqrt(r*r - np.minimum(u, tangent)**2)
    return PALM["nose_y"] + inset + arc + np.maximum(0, u-tangent)*math.tan(SPLAY)


def _front_contour(half_width, inset):
    """Round the front V into the narrower ends of the palm sides."""
    x, _ = _contours(half_width, inset, palm=True)
    w = half_width-inset
    c, s = math.cos(SPLAY), math.sin(SPLAY)
    r = PALM["corner_radius"]-inset
    # Fix the side endpoint independently of the V. The corner meets the
    # side at (cx+r*c, cy-r*s) and the straight front at (cx+r*s, cy-r*c).
    end = w - PALM["side_inset"]
    cx = end - r*c
    tangent = cx + r*s
    cy = _front_v(tangent, inset) + r*c
    x = x * (end/w)
    arc = cy - np.sqrt(np.maximum(0, r*r-(abs(x)-cx)**2))
    return x, np.where(abs(x) > tangent, arc, _front_v(x, inset))


def palm_surface(x, y, bottom):
    """Straight sections from the plate to the V, continuing over the corners."""
    rear = _palm_line(x)
    fraction = (rear-y)/(rear-_front_v(x))
    support = _lip(x, y) + PALM["rise"]
    # Keep a scaled copy of the plate's flat spine, bends and wings at the V.
    nose = bottom + PALM["nose_height"] + PALM["nose_tent"]*_tent(x)
    return support + fraction*(nose - support)


def _grid(x, y0, y1, count, height):
    y = y0 + (y1-y0)*np.linspace(0, 1, count)[:, None]
    x, y = np.broadcast_arrays(x, y)
    return np.stack((x, y, height(x, y)), axis=-1)


def _edges(grid):
    return grid[0], grid[:, -1], grid[-1], grid[:, 0]


def _contours(half_width, inset, palm=False):
    """Splayed palm join or rear rim at a given offset."""
    w = half_width-inset
    theta = np.linspace(-math.pi/2, math.pi/2, 129)
    x = w*np.sin(theta)
    if palm:
        radius = 6
        rear = _palm_line(x)-inset
    else:
        # Grow the rear corner with the side margin so its blend still
        # starts at the faceplate's 5 mm corner, not farther up the slope.
        radius = max(2, 5 + (half_width - plate.HALF_WIDTH) - 0.75*inset)
        rear = (plate.REAR + REAR_OFFSET - inset
                + np.maximum(0, abs(x)-12)*math.tan(math.radians(plate.EDGE_ANGLE)))
    dx = np.maximum(0, abs(x)-w+radius)
    rear = rear-radius+np.sqrt(np.maximum(radius**2-dx**2, 0))
    return x, rear


def _walls(rings):
    return [_face(np.stack(edges)) for edges in zip(*rings)]


def blank(half_width, bottom):
    """One closed exterior before machining the plate pocket and internals."""
    def underside(x, y):
        return bottom + lift(x, y)

    # The base bevel fades out along the tapered sides. The entire V rests
    # on the desk. Four control rows give straight sections at the palms.
    nose = _front_contour(half_width, 0)
    v = np.linspace(0, 1, 4)[:, None]
    blend = _ease(v)

    def palm_grid(inset, edge_rise=None):
        x, rear = _contours(half_width, inset, palm=True)
        fx, front = nose if edge_rise is None else _front_contour(half_width, inset)
        # Keep the inner palm sections straight. At each side, the two
        # interior cubic poles match the corner tangent and the straight
        # deck edge respectively, so there is no kink at the palm join.
        outer = _ease(1 - (x[-1]-abs(x))/PALM["corner_radius"])
        x = fx + (x-fx)*v
        y = front + (rear-front)*v
        handle = (rear[-1]-front[-1])*math.tan(SPLAY)/3
        x[1] += outer*(fx + np.sign(fx)*handle - x[1])
        x[2] += outer*(x[3]-x[2])
        top = palm_surface(x, y, bottom)
        wall = (top-PALM["edge"])*(1-blend) + _lip(x, y)*blend
        z = wall if edge_rise is None else wall + (top-wall)*edge_rise
        return np.stack((x, y, z), axis=-1)

    # Split the bottom into a plane and a rising patch. Repeating the first
    # two Z values gives the rear lift a tangent start at the flat floor.
    bevel = ARCH["base_bevel"]
    x, rear = _contours(half_width, bevel)
    _, join = _contours(half_width, bevel, palm=True)
    palm_base = palm_grid(bevel)
    palm_base[:, :, 2] = bottom
    flat = _grid(x, join, ARCH["start_y"], 6, underside)
    ramp = _grid(x, ARCH["start_y"], rear, 22, underside)
    ramp[1, :, 2] = bottom
    faces = [_face(palm_base), _face(flat), _face(ramp)]

    def perimeter(inset, depth=0, above_base=None):
        def height(x, y):
            if above_base is not None:
                return underside(x, y) + above_base
            return _lip(x, y)-depth

        x, rear = _contours(half_width, inset)
        _, join = _contours(half_width, inset, palm=True)
        b = _grid(x, join, ARCH["start_y"], 6, height)
        c = _grid(x, ARCH["start_y"], rear, 22, height)
        if above_base is not None:
            a = palm_grid(inset)
            a[:, :, 2] = bottom + above_base
        else:
            a = palm_grid(0)
            a[:, :, 2] -= depth
        # Fade the side detail into the plain palm wall at their shared edge.
        b[0] = a[-1]
        return a[0], a[:, -1], a[:, 0], b[:, -1], b[:, 0], c[-1], c[:, -1], c[:, 0]

    # Separate patches preserve the crisp break from bevel to upright wall.
    base = [perimeter(bevel-h, above_base=h) for h in np.linspace(0, bevel, 4)]
    faces.extend(_walls(base))
    # Keep the fine return under the plate only, clear of the palm rest.
    skirt = [base[-1]]
    for inset, depth in ((0, 2.4), (0, 1.50), (.10, 1.24), (.43, 1.10),
                         (.43, .86), (0, .69), (0, .36), (0, 0)):
        skirt.append(perimeter(inset, depth))
    faces.extend(_walls(skirt))

    # Match the side boundaries of the skirt at the two crosswise stations.
    x, rear = _contours(half_width, 0)
    _, join = _contours(half_width, 0, palm=True)
    faces.append(_face(_grid(x, join, ARCH["start_y"], 6, _lip)))
    faces.append(_face(_grid(x, ARCH["start_y"], rear, 22, _lip)))
    # Round only the upper corner. The lower edge stays square to the desk.
    edge = []
    for angle in np.linspace(0, math.pi/2, 9):
        inset = PALM["edge"]*(1-math.cos(angle))
        surface = palm_grid(inset, math.sin(angle))
        edge.append(_edges(surface))
    faces.extend(_walls(edge))
    faces.append(_face(surface))
    shell = cq.Shell.makeShell(faces)
    assert shell.Closed()
    solid = cq.Solid.makeSolid(shell)
    assert solid.isValid()
    return solid


def inner_ramp(floor):
    """Reserve material above the rising underside when cutting the pocket."""
    x = np.linspace(-120, 120, 61)
    top = _face(_grid(x, ARCH["start_y"], 76, 29,
                      lambda x, y: floor - .05 + lift(x, y, inner=True)))
    return cq.Shape.cast(BRepPrimAPI_MakePrism(top.wrapped, gp_Vec(0, 0, -20)).Shape())
