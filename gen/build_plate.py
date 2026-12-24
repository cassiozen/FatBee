# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["cadquery==2.6.1", "trimesh==5.2.4", "shapely>=2", "networkx", "lxml", "scipy", "rtree"]
# ///
"""FatBee progressive switch plate. Run `uv run gen/build_plate.py` separately from KiCad."""
import json
import math

import cadquery as cq
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon

import board as geo
import design
import layout
import progressive
import routes
from progressive import ANGLE, BLEND, FLAT, HALF_WIDTH, RADIUS, RISE, arc, surface

OUT = layout.PRINT_DIR
NAME = "faceplate"
STOCK = 1.1                     # uniform switch and stabilizer seat thickness
WEB = 2.4                       # ribs between the underside pockets
CONTACT = 2.1                   # original screw boss and post depth, measured from the top
CLIP_SPAN = 16.8                # underside relief extends 1.5 mm past each clip side
CLIP_LENGTH = 12.7              # retain 0.6 mm of full web at each end of the 13.9 mm bore
SEAT_LENGTH = 16.0             # upper spotface still supports the switch across the bend
PIN_RADIUS, CENTRE_RADIUS = 0.75, 3.0
RIM = 6.0                       # flange depth below the continuous top; also sets tray ledge
RIM_WIDTH = 3.4
STAB_OFFSET = 12.0              # 24 mm centres, independent of keycap width
STAB_WIDTH = 6.4
STAB_HEIGHT = 6.8
NECK_WIDTH = 3.4
NECK_END = 8.45                 # rear edge in switch-local Y, positive towards wire
WIRE_SKIN = 1.0                 # keep the wire channel at its original depth from the top
EDGE_ANGLE = 3.5
REAR = 61.25
USB = dict(width=14.4, height=7.2, radius=2.4, axis_below_pcb=1.6)
POWER_SLOT = dict(width=9.0, height=4.0, radius=1.6, axis_below_pcb=1.1)
SCREW = dict(diameter=1.6, length=8.0, head=3.0, angle=90, clearance=2.0,
             countersink=3.3, pilot=1.25, pilot_depth=7.0, boss=3.4)


def screw_frames():
    """Plate-top datums. Project each PCB bore along the local wing normal."""
    for ref, (u, y) in geo.BOSS_HOLES.items():
        x, z, a = surface(u, layout.NEUTRAL)
        assert abs(a) == ANGLE, f"{ref}: screw in bend"
        normal = cq.Vector(math.sin(a), 0, math.cos(a))
        top = cq.Vector(x, y, z) + normal * layout.NEUTRAL
        yield ref, cq.Plane(top, (math.cos(a), 0, -math.sin(a)), normal)


def screw_cut():
    r = SCREW["clearance"]/2
    slope = math.tan(math.radians(SCREW["angle"]/2))
    depth = (SCREW["countersink"]/2 - r) / slope
    bore = cq.Solid.makeCylinder(r, WEB + 1, (0, 0, -WEB-1))
    cone = cq.Solid.makeCone(r, SCREW["countersink"]/2 + slope, depth + 1, (0, 0, -depth))
    return bore.fuse(cone).clean()


def section(top, bottom, half_width=HALF_WIDTH + 5):
    """Closed XZ profile between two depths normal to the progressive surface."""
    def point(side, angle, depth=0):
        x, z = arc(angle, depth)
        return side * x, z

    def end(side, depth=0):
        x, z = arc(ANGLE, depth)
        return side * half_width, z - (half_width - x) * math.tan(ANGLE)

    return (cq.Workplane("XZ").moveTo(*end(-1, top)).lineTo(*point(-1, ANGLE, top))
            .threePointArc(point(-1, ANGLE/2, top), (-FLAT, RISE - top)).lineTo(FLAT, RISE - top)
            .threePointArc(point(1, ANGLE/2, top), point(1, ANGLE, top)).lineTo(*end(1, top))
            .lineTo(*end(1, bottom)).lineTo(*point(1, ANGLE, bottom))
            .threePointArc(point(1, ANGLE/2, bottom), (FLAT, RISE - bottom))
            .lineTo(-FLAT, RISE - bottom)
            .threePointArc(point(-1, ANGLE/2, bottom), point(-1, ANGLE, bottom))
            .lineTo(*end(-1, bottom)).close())


def skin(top, bottom):
    return section(top, bottom).extrude(80, both=True).val()


def perimeter(inset=0, base=-15, ceiling=20, extension=0):
    """Nested splayed boundaries shared by the flange, the case ledge and the lip."""
    w = HALF_WIDTH - inset
    rear = REAR - inset
    back = rear + (w - 12) * math.tan(math.radians(EDGE_ANGLE))
    front = -61.5 + inset / math.cos(math.radians(layout.SPLAY)) - extension
    side = front + w * math.tan(math.radians(layout.SPLAY))
    boundary = [(-w, side), (0, front), (w, side), (w, back),
                (12, rear), (-12, rear), (-w, back)]
    return (cq.Workplane("XY", origin=(0, 0, base)).polyline(boundary).close()
            .extrude(ceiling - base).edges("|Z").fillet(5 - inset).val())


def contact_reliefs():
    """Seat the existing tray on the original datum inside the thicker ribs."""
    clearance = 0.4
    for _, plane in screw_frames():
        tool = cq.Solid.makeCylinder(SCREW["boss"]/2 + clearance, 2, (0, 0, -CONTACT-2))
        yield tool.moved(plane.location)
    # The five tips are vertical, with tops clipped to the curved underside.
    tips = []
    for u, v in geo.PIN_HOLES.values():
        x = surface(u, layout.NEUTRAL)[0]
        tips.append(cq.Solid.makeCylinder(PIN_RADIUS + clearance, 30, (x, v, -10)))
    tips.append(cq.Solid.makeCylinder(CENTRE_RADIUS + clearance, 30, (*geo.CENTRE_POST, -10)))
    yield cq.Compound.makeCompound(tips).intersect(skin(CONTACT, WEB + 1))


def blank():
    assert CONTACT < WEB <= layout.PLATE_TO_PCB - 0.4
    plate = skin(0, RIM).intersect(perimeter())
    cavity = skin(WEB, RIM + 1).intersect(perimeter(RIM_WIDTH))
    return plate.cut(cavity, *contact_reliefs()).clean()


def rounded(w, h, bottom, top, radius=0.5, x=0, y=0):
    return (cq.Workplane("XY", origin=(x, y, bottom)).rect(w, h)
            .extrude(top - bottom).edges("|Z").fillet(radius).val())


def board_point(x, y, depth):
    """Project a flat PCB position onto the nominal local plate-parallel surface."""
    px, z, tilt = surface(x, layout.NEUTRAL)
    return (px + (layout.NEUTRAL - depth) * math.sin(tilt), y,
            z + (layout.NEUTRAL - depth) * math.cos(tilt))


def port_frame(ref):
    """PCB underside origin; local X along the component, Y down, Z rearward."""
    (u, y), angle = routes.placement()[ref]
    origin = board_point(u, y, layout.PLATE_TO_PCB + layout.PCB_T)
    tilt = surface(u, layout.NEUTRAL)[2]
    along = cq.Vector(math.cos(tilt), 0, -math.sin(tilt))
    rear = cq.Vector(0, 1, 0)
    s, c = math.sin(math.radians(angle)), math.cos(math.radians(angle))
    return cq.Plane(origin, along*c + rear*s, rear*c - along*s)


def rear_passages():
    """Use the same cutters for the flange underside and the tray wall."""
    for ref, slot, start in (("J1", USB, routes.USB_INSET), ("SW71", POWER_SLOT, 1.4)):
        tool = rounded(slot["width"], slot["height"], start, 16, slot["radius"],
                       y=slot["axis_below_pcb"])
        yield tool.moved(port_frame(ref).location)


def stabilizer_tool():
    # Origin on the housing centreline, not the bounding box of the asymmetric T.
    # The 6.3 x 6.6 body and 3.2 neck must pass; the spring catches must not.
    base = rounded(STAB_WIDTH, STAB_HEIGHT, -5, 2, 0.2)
    neck = rounded(NECK_WIDTH, NECK_END, -5, 2, 0.2, y=NECK_END/2)
    return base.fuse(neck).clean()


def frame(u, v, yaw, space):
    x, z, tilt, recess = progressive.seat(u, space)
    a = math.radians(yaw)
    normal = cq.Vector(math.sin(tilt), 0, math.cos(tilt))
    along = cq.Vector(math.cos(tilt) * math.cos(a), math.sin(a), -math.sin(tilt) * math.cos(a))
    return cq.Plane(cq.Vector(x, v, z) - normal * recess, along, normal)


def switch_tool():
    return rounded(*layout.CUT, -5, 2)


def tools():
    # Continuous clearance over the 1 mm wire (Y = 7.25) and both rear housing heels.
    channel = rounded(28.2, 2.9, -5, -WIRE_SKIN, 0.35, y=7.85)
    return switch_tool(), stabilizer_tool(), channel


def clip_pocket():
    # Leave the clip travel and shelf thickness unchanged; shorten only along local Y.
    return rounded(CLIP_SPAN, CLIP_LENGTH, -5, -STOCK)


def export_switch_coupon():
    """Replicate the rib-to-lip step missing from the thin spacebar sample."""
    coupon = rounded(22, 22, -WEB, 0, 2).cut(switch_tool(), clip_pocket()).clean()
    assert coupon.isValid() and len(coupon.Solids()) == 1
    path = OUT / "switch-fit-test.stl"
    coupon.rotate((0, 0, 0), (0, 1, 0), 180).exportStl(str(path), tolerance=0.005, relative=False)
    mesh = trimesh.load_mesh(path)
    assert mesh.is_volume and mesh.body_count == 1 and mesh.euler_number == 0
    assert np.allclose(mesh.extents, [22, 22, WEB])
    print("Switch fit test:", mesh.extents, "mm, pocket up")


def export_coupon():
    """Use the plate's exact cutters on a small flat sample. Wire channel faces up."""
    switch, stabilizer, channel = tools()
    housings = [stabilizer.translate((s * STAB_OFFSET, 0, 0)) for s in (-1, 1)]
    coupon = rounded(40, 22, -STOCK, 0, 2).cut(switch, channel, *housings).clean()
    assert coupon.isValid() and len(coupon.Solids()) == 1
    path = OUT / "spacebar-fit-test.stl"
    coupon.rotate((0, 0, 0), (0, 1, 0), 180).exportStl(str(path), tolerance=0.005, relative=False)
    mesh = trimesh.load_mesh(path)
    assert mesh.is_volume and mesh.body_count == 1 and mesh.euler_number == -4
    assert np.allclose(mesh.extents, [40, 22, STOCK])
    print("Spacebar fit test:", mesh.extents, "mm, three through openings")


def build():
    body = blank().cut(*rear_passages())
    openings, lands, features, outlines = [], [], [], []
    switch, stabilizer, channel = tools()
    pocket = clip_pocket()

    def seat(plane, space, transition):
        # Face both sides to preserve clip thickness where the base is curved.
        # Bridge both stabs and the switch with one rigid flat, including the wire.
        w, h, y = (33, 17.6, 0.75) if space else (CLIP_SPAN, SEAT_LENGTH, 0)
        if space:
            lands.append(rounded(w, h, -STOCK, 0, 1, y=y).moved(plane.location))
        if transition or space:
            openings.append(rounded(w, h, 0, 2, 1, y=y).moved(plane.location))
        underside = rounded(w, h, -5, -STOCK, 1, y=y) if space else pocket
        openings.append(underside.moved(plane.location))

    def feature(name, plane, tool, width, height, centre_y=0):
        openings.append(tool.moved(plane.location))
        corners = [plane.toWorldCoords((dx * width/2, centre_y + dy * height/2)).toTuple()[:2]
                   for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        outlines.append(Polygon(corners))
        features.append(dict(name=name, centre=plane.origin.toTuple(), normal=plane.zDir.toTuple(),
                             x_axis=plane.xDir.toTuple()))

    for key in layout.load_keys():
        u = key.u
        assert any(math.hypot(c["u"] - u, c["v"] - key.v) < 1e-6 for c in layout.CUTOUTS)
        transition = abs(u) > FLAT - 9 and abs(u) < FLAT + BLEND + 9
        space = key.name in ("LSPC", "RSPC")
        plane = frame(u, key.v, key.rot, space)
        seat(plane, space, transition)
        feature(key.name, plane, switch, *layout.CUT)
        if space:
            openings.append(channel.moved(plane.location))
            # A rigid spacebar must see three parallel axes, not three independent tangents.
            for direction in (-1, 1):
                centre = plane.toWorldCoords((direction * STAB_OFFSET, 0))
                stab = cq.Plane(centre, plane.xDir, plane.zDir)
                feature(f"{key.name}:{direction:+d}", stab, stabilizer, STAB_WIDTH,
                        NECK_END + STAB_HEIGHT/2, (NECK_END - STAB_HEIGHT/2)/2)

    assert len(features) == 73
    web, a, b = min((p.distance(q), features[i]["name"], features[j]["name"])
                    for i, p in enumerate(outlines) for j, q in enumerate(outlines[:i]))
    print(f"Minimum projected spacing between opening envelopes: {web:.3f} mm ({a}, {b})")
    assert web > 0.5
    cutter = screw_cut()
    for ref, plane in screw_frames():
        # Retain material between the countersink rim and every switch opening.
        centre = Point(plane.origin.x, plane.origin.y)
        gap = min(centre.distance(p) for p in outlines) - SCREW["countersink"]/2
        assert gap > 0.5, (ref, gap)
        openings.append(cutter.moved(plane.location))
    print("Facing switch seats and cutting 69 switches + 4 stabilizers", flush=True)
    body = body.fuse(*lands).clean()
    body = body.cut(*openings).clean()
    assert body.isValid() and len(body.Solids()) == 1
    return body.Solids()[0], features


def check_key_spacing(seats):
    """Check pitch on both straight wings and project 1U CFX skirts at the centre too."""
    caps = {}
    for key in design.KEYS:
        if key.w != 1:
            continue
        seat = seats[key.name]
        p, x, z = (np.asarray(seat[k]) for k in ("centre", "x_axis", "normal"))
        y = np.cross(z, x)
        caps[key.name] = Polygon([(p + z + 8.25*(i*x + j*y))[:2]
                                  for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    # These triples have a 1U neighbour to the right and a staggered key below.
    for name, right, below in (("Q", "W", "A"), ("I", "O", "K")):
        seat = seats[name]
        x = np.asarray(seat["x_axis"])
        y = np.cross(seat["normal"], x)
        p = np.asarray(seat["centre"])
        assert np.allclose(seats[right]["centre"] - p, layout.PITCH_X*x), name
        assert np.isclose((p - seats[below]["centre"]) @ y, layout.PITCH_Y), name

    # The yaw changes at the spine, so compare the closest projected skirt
    # edges, not just the switch centres. Targets are for 16.5 mm CFX caps.
    for a, b, target in (("R", "T", 1.41), ("Y", "U", 1.64), ("F", "G", 1.72), ("H", "J", 1.72)):
        gap = caps[a].distance(caps[b])
        assert abs(gap - target) < 0.01, (a, b, gap)

    # Check the inverted T in the wing's frame, not in the top-view projection.
    down = seats["DOWN"]
    x = np.asarray(down["x_axis"])
    y = np.cross(down["normal"], x)
    for name, offset in (("LEFT", -layout.PITCH_X*x), ("RGHT", layout.PITCH_X*x), ("UP", layout.PITCH_Y*y)):
        delta = np.asarray(seats[name]["centre"]) - down["centre"]
        assert np.allclose(delta, offset, atol=0.001, rtol=0), (name, delta)

    gaps = [(p.distance(q), a, b) for a, p in caps.items() for b, q in caps.items() if a < b]
    assert min(gaps)[0] > 0, min(gaps)
    gap, a, b = min(g for g in gaps if routes.KEY[g[1]].row == routes.KEY[g[2]].row)
    print(f"1U CFX: minimum projected same-row gap {gap:.3f} mm ({a}, {b})")


def check_seats(mesh, features):
    """Measure the exported part in each seat's local frame; a clear bore alone isn't enough."""
    probes = []
    seats = {f["name"]: f for f in features}
    check_key_spacing(seats)

    def probe(origin, direction, distance, label):
        probes.append((origin, direction, distance, label))

    for name, seat in seats.items():
        p, x, z = (np.asarray(seat[k]) for k in ("centre", "x_axis", "normal"))
        y = np.cross(z, x)
        probe(p + 2*z, -z, None, f"{name} through opening")
        if ":" not in name:
            space = name in ("LSPC", "RSPC")
            # Check both ends of the straight pocket walls; spacebars have a wire channel.
            end = CLIP_LENGTH/2 - 0.55  # just inside the corner radii
            samples = (-3.9, 0, 3.9) if space else (-end, -3.9, 0, 3.9, end)
            for s in (-1, 1):
                probe(p - 0.55*z, s*x, layout.CUT[0]/2, f"{name} half width")
                probe(p - 0.55*z, s*y, layout.CUT[1]/2, f"{name} half height")
                for along in samples:
                    for offset in (7.1, CLIP_SPAN/2 - 0.1):
                        probe(p + along*y + s*offset*x - 4*z, z, 4 - STOCK, f"{name} flat clip shoulder")
                    if not space:
                        for depth in (STOCK + 0.05, WEB - 0.35):
                            probe(p + along*y - depth*z, s*x, CLIP_SPAN/2, f"{name} clip wall")
                for along in (-6, 6):
                    probe(p + s*7.4*x + along*y - 4*z, z, 4 - STOCK, f"{name} seat corner")
                if not space:
                    # Probe both restored ends of each side shelf below the lip.
                    for side in (-1, 1):
                        probe(p + side*7.4*x - (STOCK + 0.5)*z, s*y, CLIP_LENGTH/2, f"{name} clip end")
                    # Below the clips the front and rear walls must stay at the bore.
                    for across in (-6, 0, 6):
                        for depth in (STOCK + 0.05, WEB - 0.35):
                            probe(p + across*x - depth*z, s*y, layout.CUT[1]/2, f"{name} end wall")
                elif s < 0:
                    probe(p + s*7.4*y - 4*z, z, 4 - STOCK, f"{name} seat edge")
                for axis in (x, y):
                    probe(p + s*7.4*axis + 2*z, -z, 2, f"{name} seat")
            if space:
                for pos in (-10, -8, 0, 8, 10):
                    probe(p + pos*x + 7.25*y - 4*z, z, 4 - WIRE_SKIN, f"{name} wire")
        else:
            switch = seats[name.split(":")[0]]
            assert np.allclose(z, switch["normal"]) and abs((p - switch["centre"]) @ z) < 1e-6
            assert np.allclose(p - switch["centre"], int(name.split(":")[1])*12*x)
            for s in (-1, 1):
                probe(p - 0.55*z, s*x, 3.2, f"{name} body")
                probe(p + 5*y - 0.55*z, s*x, 1.7, f"{name} neck")
                probe(p + s*3.5*x - 4*z, z, 4 - STOCK, f"{name} flange")
            probe(p + 8.8*y - 4*z, z, 4 - WIRE_SKIN, f"{name} heel")

    for ref, plane in screw_frames():
        p, n = np.array(plane.origin.toTuple()), np.array(plane.zDir.toTuple())
        if ref == "H3":
            # Check the entire countersink under the left Shift skirt, in
            # the key's own splayed, tented frame. Allow 1 mm off each edge
            # of the nominal key unit, not the full 1.75u pitch rectangle.
            shift = seats["LSFT"]
            axis = np.array(shift["x_axis"])
            assert np.allclose(n, shift["normal"])
            offset = (p - shift["centre"]) @ np.array([axis, np.cross(n, axis)]).T
            skirt = np.array([layout.PITCH_X * geo.LEFT_SHIFT.w, layout.PITCH_Y]) / 2 - 1
            cover = skirt - abs(offset) - SCREW["countersink"]/2
            assert cover.min() > 0.5, f"H3 exposed at left Shift: {cover}"
            print(f"H3: {cover.min():.2f} mm minimum cover under nominal left Shift skirt")
        probe(p + 2*n, -n, None, f"{ref} screw passage")
        for angle in np.arange(8)*math.pi/4:
            radial = np.array(plane.xDir.toTuple())*math.cos(angle) + np.array(plane.yDir.toTuple())*math.sin(angle)
            probe(p + 0.94*radial + 2*n, -n, None, f"{ref} bore radius")
            probe(p + 1.30*radial + 2*n, -n, 2 + SCREW["countersink"]/2 - 1.30, f"{ref} countersink")
            if ref == "H3":
                probe(p + SCREW["boss"]/2*radial - 4*n, n, 4-CONTACT, "H3 boss seat")
    # The rim must follow the same top surface as the field on all four edges.
    for v in (-32, 52):
        for s in (-1, 1):
            for inset in (0.05, RIM_WIDTH - 0.2, RIM_WIDTH + 0.2):
                height = inset*math.tan(ANGLE)
                probe((s*(HALF_WIDTH - inset), v, 2), (0, 0, -1), 2 - height, "flush side rim")
        probe((0, v, RISE + 2), (0, 0, -1), 2, "crown")
    for v in (-60, REAR - 1):
        probe((0, v, RISE + 2), (0, 0, -1), 2, "flush end rim")
    # The normal moves inward with depth; keep the ray inside the vertical flange walls.
    rim_u = HALF_WIDTH - RIM_WIDTH/2
    for u, depth in ((0, WEB), (60, WEB), (rim_u, RIM), (-rim_u, RIM)):
        x, z, angle = surface(u)
        n = np.array([math.sin(angle), 0, math.cos(angle)])
        probe(np.array([x, 52, z]) - (RIM + 1)*n, n, RIM + 1 - depth, "rib / rim thickness")
    roof = layout.PLATE_TO_PCB + layout.PCB_T + USB["axis_below_pcb"] - USB["height"]/2
    assert roof >= 1.4
    for y in (56, 60):
        probe((0, y, RISE-5), (0, 0, 1), 5-roof, "USB ceiling")

    origins = np.array([p[0] for p in probes])
    directions = np.array([p[1] for p in probes])
    hits, indices, _ = mesh.ray.intersects_location(origins, directions, multiple_hits=False)
    distances = dict(zip(indices, np.linalg.norm(hits - origins[indices], axis=1)))
    for i, (_, _, expected, label) in enumerate(probes):
        got = distances.get(i)
        if expected is None:
            assert got is None, f"{label}: obstructed"
        else:
            assert got is not None and abs(got - expected) < 0.012, (label, got, expected)
    print(f"3MF: {len(probes)} bore, seat and profile checks passed")


def export(body, features):
    OUT.mkdir(exist_ok=True)
    stem = OUT / NAME
    step, stl = stem.with_suffix(".step"), stem.with_suffix(".stl")
    body.exportStep(str(step))
    body.exportStl(str(stl), tolerance=0.01, angularTolerance=0.12, relative=False)
    mesh = trimesh.load_mesh(stl)
    mesh.units = "mm"
    mesh.export(stem.with_suffix(".3mf"))
    imported = cq.importers.importStep(str(step)).val()
    assert imported.isValid() and len(imported.Solids()) == 1
    assert abs(imported.Volume() - body.Volume()) < 0.01
    for suffix in (".stl", ".3mf"):
        part = trimesh.load_mesh(stem.with_suffix(suffix))
        # One closed shell, one handle per through opening.
        print(suffix, "bounds", part.extents.round(3), "watertight", part.is_watertight,
              "Euler", part.euler_number, "volume", round(part.volume, 1), flush=True)
        assert part.is_volume and part.body_count == 1
        assert part.euler_number == 2 - 2 * (len(features) + len(geo.BOSS_HOLES))
        assert abs(part.volume / body.Volume() - 1) < 0.001
        assert abs(part.bounds[1, 2] - RISE) < 0.001
        if suffix == ".3mf":
            check_seats(part, features)
    for name in ("6", "B"):
        item = next(f for f in features if f["name"] == name)
        assert np.allclose(item["normal"], (0, 0, 1)) and abs(item["centre"][2] - RISE) < 1e-6
    meta = dict(units="mm", layout=layout.SOURCE.name, pcb_rev=design.MOUNT_REV,
                plate_rev=design.PLATE_REV, splay_deg=layout.SPLAY,
                pitch_x=layout.PITCH_X, pitch_y=layout.PITCH_Y,
                rise=RISE, flat_width=2*FLAT, blend_length=BLEND, radius=RADIUS,
                wing_angle_deg=math.degrees(ANGLE), stock=WEB, clip=STOCK, seat_stock=STOCK,
                contact=CONTACT, clip_span=CLIP_SPAN, clip_length=CLIP_LENGTH,
                rim=RIM, rim_width=RIM_WIDTH, rear_ports=dict(J1=USB, SW71=POWER_SLOT),
                wire_relief=round(STOCK - WIRE_SKIN, 3), stabilizer_pitch=2*STAB_OFFSET, openings=features,
                screw=SCREW, mounts=[dict(ref=ref, centre=p.origin.toTuple(), normal=p.zDir.toTuple())
                                     for ref, p in screw_frames()])
    stem.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print("Valid STEP solid; STL and 3MF verified.")


if __name__ == "__main__":
    print(f"Rise {RISE} mm, wings {math.degrees(ANGLE):.4f}°, R {RADIUS:.3f} mm", flush=True)
    export(*build())
    export_switch_coupon()
    export_coupon()
