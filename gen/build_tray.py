# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["cadquery==2.6.1", "trimesh==5.2.4", "shapely>=2", "networkx", "lxml", "scipy", "rtree"]
# ///
"""Printed lower support tray. Build the board and plate before running this script."""
import json
import math

import cadquery as cq
import numpy as np
import trimesh

import board as geo
import build_plate as plate
import design
import layout
import routes
import soft_arc
from build_plate import board_point
from soft_arc import ARCH, PALM

OUT = plate.OUT
CASE_BLACK = (0.10, 0.10, 0.10)   # matte black, sRGB for STEP previews
FLOOR = -7.5                      # inside face; plate side-edge top = 0
BOTTOM = FLOOR - 2.4
LEDGE = 2.7
LIP_GAP = 0.4
WALL_OFFSET = 2.2                 # outside of tray from the plate edge, both sides
PIN = 0.75                        # 1.5 diameter in the 2.2 clearance holes
# A 5 mm pack preserves the 1.5 mm margin at the low, outboard end of the bay.
BATTERY = dict(centre=[55.5, -1], inside=[54, 34], max_pack=[50, 30, 5], tape=0.5,
               rail=1.4, height=2, exit_x=62, exit_width=16, underside_allowance=3.5)


def supports():
    posts = []
    for ref, (x, y) in geo.PIN_HOLES.items():
        # Aim through the middle of the PCB thickness. Clip the tip to the actual rib.
        centre = board_point(x, y, layout.PLATE_TO_PCB + layout.PCB_T/2)
        posts.append(dict(ref=ref, flat=[x, y], x=centre[0], y=y, radius=PIN,
                          shoulder=centre[2] - 1.6))
    x, y = geo.CENTRE_POST
    posts.append(dict(ref="centre", x=x, y=y, radius=3.0, shoulder=plate.RISE - 5))
    for ref, frame in plate.screw_frames():
        tip = frame.origin - plate.WEB * frame.zDir
        posts.append(dict(ref=ref, flat=geo.BOSS_HOLES[ref], x=tip.x, y=tip.y,
                          radius=plate.SCREW["boss"]/2, normal=frame.zDir.toTuple(),
                          contact_z=tip.z))
    return posts


def boss(frame):
    """Head, PCB clearance and pilot share an axis normal to the local wing."""
    screw = plate.SCREW
    neck = screw["boss"]/2
    bottom = (frame.origin.z - FLOOR + 1) / frame.zDir.z
    flare = 5.0  # below the PCB underside at 3.45
    end = plate.WEB + screw["pilot_depth"]
    assert bottom > end + 1.5 and end > screw["length"] + 0.5
    stem = cq.Solid.makeCylinder(neck, flare - plate.WEB, (0, 0, -flare))
    root = cq.Solid.makeCone(3.6, neck, bottom - flare, (0, 0, -bottom))
    pilot = cq.Solid.makeCylinder(screw["pilot"]/2, screw["pilot_depth"] + 1, (0, 0, -end))
    lead = cq.Solid.makeCone(screw["pilot"]/2, 1.0, 0.375, (0, 0, -plate.WEB-0.375))
    return root.fuse(stem).cut(pilot, lead).clean().moved(frame.location)


def battery_rail():
    """Low, rounded, open-top locator. No lid, clamp, screw or sharp corner against the cell."""
    b = BATTERY
    x, y = b["centre"]
    w, h = b["inside"]
    t, z = b["rail"], FLOOR + b["height"]
    wall = plate.rounded(w+2*t, h+2*t, FLOOR, z, 2+t, x, y)
    inside = plate.rounded(w, h, FLOOR-1, z+1, 2, x, y)
    cable = plate.rounded(b["exit_width"], 6, FLOOR-1, z+1, 1, b["exit_x"], y+h/2)
    rim = wall.cut(inside, cable)
    return cq.Workplane(obj=rim).edges("|Z").fillet(0.5).edges(">Z").fillet(0.35).val()


def build(posts):
    # Vertical lip locates the plate; the curved ledge carries its flange.
    seat = plate.skin(-25, plate.RIM).intersect(plate.perimeter(-LIP_GAP))
    pocket = cq.Workplane(obj=plate.perimeter(LEDGE, FLOOR))
    cavity = pocket.edges("<Z").fillet(ARCH["floor_radius"]).val().cut(soft_arc.inner_ramp(FLOOR))
    tray = soft_arc.blank(plate.HALF_WIDTH + WALL_OFFSET, BOTTOM).cut(cavity, seat)
    tray = tray.cut(*plate.rear_passages()).clean()
    # Reach reset and the four SWD pads without separating the plate and PCB.
    for ref, diameter in (("SW70", 5), ("J3", 10)):
        x, y, _ = board_point(*routes.SERVICE[ref], layout.PLATE_TO_PCB + layout.PCB_T)
        tray = tray.cut(cq.Solid.makeCylinder(diameter/2, 4, (x, y, BOTTOM - 0.5)))
    roots, ends = [], []
    for p in posts:
        if p["ref"] in geo.BOSS_HOLES:
            continue
        x, y, z = p["x"], p["y"], p["shoulder"]
        foot, neck = (5, 3) if p["ref"] == "centre" else (3.8, 1.8)
        roots.append(cq.Solid.makeCone(foot, neck, z - FLOOR, (x, y, FLOOR)))
        ends.append(cq.Solid.makeCylinder(p["radius"], 5, (x, y, z)))
    tips = cq.Compound.makeCompound(ends).intersect(plate.skin(plate.WEB, 15))
    assert len(tips.Solids()) == len(ends)
    mounts = [boss(frame) for _, frame in plate.screw_frames()]
    tray = tray.fuse(*roots, *tips.Solids(), *mounts, battery_rail()).clean()
    assert tray.isValid() and len(tray.Solids()) == 1
    return tray.Solids()[0]


def check_contacts(tray, posts):
    """Probe centre and perimeter of each tip against both meshes in assembly coordinates."""
    upper = trimesh.load_mesh(OUT / (plate.NAME + ".stl"))
    for mesh, half in ((upper, plate.HALF_WIDTH), (tray, plate.HALF_WIDTH + WALL_OFFSET)):
        assert np.allclose(mesh.bounds[:, 0], [-half, half], atol=0.005, rtol=0), mesh.bounds
    xy, indices = [], {}
    for p in posts:
        tapped = p["ref"] in geo.BOSS_HOLES
        if not tapped:
            indices[p["ref"]] = len(xy)
            xy.append((p["x"], p["y"]))
        for t in np.arange(16)*math.pi/8:
            # Probe the annular shoulder outside the pilot and inside the seat reliefs.
            r = 1.24 if tapped else p["radius"] - 0.05
            xy.append((p["x"] + r*math.cos(t), p["y"] + r*math.sin(t)))
    # Both side walls and the centre of the front ledge.
    xy.extend([(-147.5, 0), (147.5, 0), (0, -60)])

    base, tips = heights(upper, xy, from_below=True), heights(tray, xy)
    error = np.max(np.abs(base - tips))
    assert error < 0.025, f"contact mismatch: {error:.3f} mm"
    for p in posts:
        if p["ref"] in indices:
            p["contact_z"] = float(base[indices[p["ref"]]])
    print(f"{len(posts)} posts + ledge: {len(xy)} contact samples, max mismatch {error:.4f} mm")


def first_hits(mesh, origins, direction):
    """Return hits in probe order; missing material is a failure."""
    points, ids, _ = mesh.ray.intersects_location(
        origins, np.tile(direction, (len(origins), 1)), multiple_hits=False)
    assert len(ids) == len(origins), origins[np.setdiff1d(np.arange(len(origins)), ids)]
    return points[np.argsort(ids)]


def heights(mesh, xy, from_below=False):
    z, direction = (-20, 1) if from_below else (25, -1)
    origins = np.column_stack((xy, np.full(len(xy), z)))
    return first_hits(mesh, origins, (0, 0, direction))[:, 2]


def check_palm_outline(mesh):
    """Measure the V and both side tapers directly on the exported mesh."""
    slope = math.tan(math.radians(layout.SPLAY))
    x = np.arange(-144, 145, 4)
    origins = np.column_stack((x, np.full(len(x), -160), np.full(len(x), BOTTOM+2)))
    front = first_hits(mesh, origins, (0, 1, 0))[:, 1]
    assert np.allclose(front, front[::-1], atol=0.02)
    assert abs(front.min() - PALM["nose_y"]) < 0.04
    straight = (x >= 20) & (x <= 120)
    assert np.allclose(np.diff(front[straight]), slope*np.diff(x[straight]), atol=0.02)

    # The sides leave the straight deck parallel to it, then ease into the
    # corner. Check the actual run, both end slopes and absence of a bulge.
    half = plate.HALF_WIDTH + WALL_OFFSET
    corner_y = soft_arc._front_contour(half, 0)[1][-1]
    y = np.linspace(-52, corner_y, 11)
    sides = []
    for s in (-1, 1):
        origins = np.column_stack((np.full(len(y), 170*s), y, np.full(len(y), BOTTOM+2)))
        width = s*first_hits(mesh, origins, (-s, 0, 0))[:, 0]
        assert abs(width[0]-half) < 0.02
        assert abs(half-width[-1]-PALM["side_inset"]) < 0.03
        slopes = np.diff(width)/np.diff(y)
        assert np.all((slopes >= 0) & (slopes < slope+0.01)), slopes
        assert slopes[0] < 0.02 and abs(slopes[-1]-slope) < 0.01, slopes
        sides.append(width)
    assert np.allclose(*sides, atol=0.02)
    return x, front


def check_palm(mesh):
    """Verify the flatter palm sections and desk contact under the whole V."""
    xs = (0.2, 20, 40, 60, 80, 100, 120)
    ys = np.linspace(-69, -114, 6)
    xy = np.array([(s*x, y) for s in (-1, 1) for x in xs for y in ys])
    top = heights(mesh, xy)
    assert np.allclose(top, soft_arc.palm_surface(*xy.T, BOTTOM), atol=0.06)
    assert np.allclose(heights(mesh, xy, True), BOTTOM, atol=0.02)
    sections = top.reshape(2, len(xs), len(ys))
    assert np.allclose(sections[0], sections[1], atol=0.04)
    assert np.all(np.diff(sections, axis=-1) < 0)
    line = np.linspace(sections[..., 0], sections[..., -1], len(ys), axis=-1)
    deviation = np.max(np.abs(sections-line))
    assert deviation < 0.04, f"palm section bows by {deviation:.3f} mm"
    shoulder = heights(mesh, [(-80, -66), (80, -66)]) - BOTTOM
    assert np.allclose(shoulder, 16.64, atol=0.06), shoulder
    assert abs(mesh.extents[2] - 24.01) < 0.04, mesh.extents

    x, front = check_palm_outline(mesh)
    lip = np.array([(u, y+d) for u, y in zip(x, front) for d in (15, 8, 4, 1, 0.1)])
    assert np.allclose(heights(mesh, lip, True), BOTTOM, atol=0.01)
    z = heights(mesh, lip).reshape(len(x), -1) - BOTTOM
    assert np.allclose(z, z[::-1], atol=0.06) and np.all(np.diff(z, axis=1) < 0)
    assert np.all(z[:, -1] > 3.5)
    assert np.max(z[abs(x) <= 120, -1]) < 5.0
    print(f"Palm: {layout.SPLAY}° V, {PALM['side_inset']} mm side inset, {shoulder.mean():.2f} mm at hands, "
          f"{deviation:.3f} mm max bow, {len(lip)} desk contacts")


def check_arch(mesh):
    """Check the rear-only arch and clearances above its ramp."""
    xs = (0.2, 10, 20, 30, 45, 70, 95, 130)
    ys = (-100, -55, -32, -13, 11, 33, 41, 50, 55, 57)
    xy = np.array([(side*x, y) for side in (-1, 1) for y in ys for x in xs])
    underside = heights(mesh, xy, True)
    left, right = (underside - BOTTOM).reshape(2, len(ys), len(xs))
    assert np.allclose(left, right, atol=0.05)
    assert np.allclose(underside - BOTTOM, soft_arc.lift(*xy.T), atol=0.08)
    assert left[-1, 0] > 9.9 and left[0, 0] < 0.01
    top = heights(mesh, xy)
    for (x, y), z, bottom in zip(xy, top, underside):
        if y < -50 or abs(x) > 70:
            continue
        assert z - bottom >= 2.30, (x, y, z-bottom)
        pcb_z = board_point(abs(x)+1, y, layout.PLATE_TO_PCB + layout.PCB_T)[2]
        allowance = 8 if 35 < x < 60 and y > 40 else BATTERY["underside_allowance"]
        assert pcb_z - z > allowance, (x, y, pcb_z-z)
    print(f"Arch: {len(xy)} samples, {left[-1, 0]:.2f} mm rear lift, flat front")


def check_perimeter(mesh):
    """Check the small base bevel and the material behind it on both sides."""
    # The outer edges are the lowest part of the formed PCB. Project the
    # socket and solder allowance along each wing normal to the actual floor.
    depth = layout.PLATE_TO_PCB + layout.PCB_T + BATTERY["underside_allowance"]
    limits = np.array([board_point(s*geo.HALF_WIDTH, y, depth)
                       for s in (-1, 1) for y in (-32, -12, 8, 28, 48)])
    clearance = limits[:, 2] - heights(mesh, limits[:, :2])
    assert clearance.min() >= 0.75, clearance
    print(f"Outer PCB: {clearance.min():.2f} mm minimum spare height below socket allowance")

    slope = math.radians(plate.EDGE_ANGLE)
    # The sides and the rear corners outside the arch meet the desk just
    # inside the bevel. Check both the slope and the start of flat contact.
    bevel = ARCH["base_bevel"]
    offsets = np.array([0.1, bevel/2, bevel-0.1, bevel+0.1, bevel+1])
    probes = []
    for s in (-1, 1):
        for y in (-38, -10, 20, 54):
            probes.extend((s*(plate.HALF_WIDTH+WALL_OFFSET-d), y) for d in offsets)
        for x in (100, 120, 140):
            rear = plate.REAR + WALL_OFFSET + (x-12)*math.tan(slope)
            probes.extend((s*x, rear-d) for d in offsets)
    gap = heights(mesh, probes, True).reshape(-1, len(offsets)) - BOTTOM
    assert np.allclose(gap, np.maximum(0, bevel-offsets), atol=0.02), gap

    # Measure through the inner fillet obliquely, not just vertically.
    r = ARCH["floor_radius"]
    sections = []
    for s in (-1, 1):
        for y in (-31, 1, 24, 48):
            sections.append((s*(plate.HALF_WIDTH-LEDGE), y, s, 0))
        for x in (62, 66, 70, 75, 85, 100, 120, 139):
            y = plate.REAR - LEDGE + (x-12)*math.tan(slope)
            sections.append((s*x, y, -s*math.sin(slope), math.cos(slope)))
    origins, rays = [], []
    for x, y, nx, ny in sections:
        centre = np.array([x-nx*r, y-ny*r, FLOOR+r])
        for angle in np.radians([15, 30, 45, 60, 75]):
            ray = np.array([nx*math.cos(angle), ny*math.cos(angle), -math.sin(angle)])
            # Start outside and measure both actual surfaces: the rising
            # floor can meet the wall above the nominal corner radius.
            origins.append(centre + 12*ray)
            rays.append(-ray)
    points, ids, _ = mesh.ray.intersects_location(origins, rays)
    assert np.all(np.bincount(ids, minlength=len(origins)) >= 2)
    distances = np.linalg.norm(points - np.asarray(origins)[ids], axis=1)
    wall = np.array([np.diff(np.sort(distances[ids == i])[:2])[0] for i in range(len(origins))])
    assert wall.min() > 1.8, (origins[wall.argmin()], wall.min())
    print(f"Base bevel: {bevel} mm at {len(gap)} sections; {len(wall)} wall samples, minimum {wall.min():.2f} mm")


def check_bores(posts):
    """Check the real exported KiCad core, not just the requested mounting coordinates."""
    board = cq.importers.importStep(str(layout.FAB_DIR / "fatbee-flat.step")).val()
    core = max(board.Solids(), key=lambda s: s.Volume())
    bounds = core.BoundingBox()
    for side, x in ((-1, bounds.xmin - 180), (1, bounds.xmax - 180)):
        assert abs(x - side * geo.HALF_WIDTH) < 0.005, f"asymmetric board: {x}"
        # At the sides the outermost point is on the PCB's top face. The
        # inner rim overhangs the tray ledge, so check against the tighter one.
        edge = board_point(x, 0, layout.PLATE_TO_PCB)[0]
        gap = plate.HALF_WIDTH - max(plate.RIM_WIDTH, LEDGE) - abs(edge)
        assert gap >= 0.75, f"PCB side clearance {gap:.3f} mm"
        print(f"PCB edge X={x:.3f} flat, {edge:.3f} formed: {gap:.3f} mm side clearance")
    probes = []
    for p in posts:
        if "flat" in p:
            x, y = p["flat"]
            if p["ref"] in geo.BOSS_HOLES:
                # The screw bosses are coaxial to their bores. During vertical insertion
                # the end of a boss sweeps laterally until it clears the board.
                r = p["radius"] + (layout.PLATE_TO_PCB + layout.PCB_T - plate.WEB)*math.tan(plate.ANGLE) + 0.2
                bore = geo.BOSS_BORE
            else:
                r = PIN / math.cos(plate.ANGLE) + layout.PCB_T/2 * math.tan(plate.ANGLE) + 0.2
                bore = geo.PIN_BORE
            for side in (-1, 1):
                assert core.isInside((180 + x + side*(bore/2 + 0.2), y - 100, 0.25)), p["ref"]
        else:
            x, y, r = p["x"], p["y"], p["radius"] + 1
            for side in (-1, 1):
                assert core.isInside((180+x, y-100 + side*(geo.CENTRE_WINDOW/2+0.5), 0.25)), p["ref"]
        probes.append(cq.Solid.makeCylinder(r, 2, (180 + x, y - 100, -0.5)))
    assert core.intersect(cq.Compound.makeCompound(probes)).Volume() < 1e-6
    print("PCB: support passages clear, including 0.2 mm radial allowance and centre window")


def check_ports(tray, upper):
    """Check the reopened solids against fit envelopes, not the window cutters."""
    (x, y), angle = routes.placement()["J1"]
    assert x == angle == 0
    mouth = y + routes.USB_HALF_DEPTH
    axis = board_point(x, mouth, layout.PLATE_TO_PCB + layout.PCB_T + 1.6)
    # 12 x 6 R1.5 overmould, padded by 0.4 all round, right up to the socket.
    plug = plate.rounded(12.8, 6.8, 0, 13, 1.9)
    plug = plug.rotate((0, 0, 0), (1, 0, 0), -90).translate(axis)
    frame = plate.port_frame("SW71")
    # PCM12SMTBR: 1.3 wide tab, 1.5 nominal / 1.8 max travel.
    # Keep the original pick access clear across both switch positions.
    access = cq.Solid.makeBox(6.4, 2.3, 11, (-3.2, -0.3, 1.4)).moved(frame.location)
    for name, probe in (("USB plug", plug), ("power switch", access)):
        for part in (tray, upper):
            assert part.intersect(probe).Volume() < 1e-6, name
    # The components must drop in vertically behind the closed bridges.
    usb = cq.Solid.makeBox(9.5, 8, 12, (x-4.75, mouth-7.6, axis[2]-2))
    # Include the solder tabs and the 0.33 mm footprint-origin offset.
    body = cq.Solid.makeBox(8.5, 1.8, 4.2, (-4.25, 0, -2.3)).moved(frame.location)
    lever = cq.Solid.makeBox(3.6, 1.8, 2.0, (-1.8, 0, 1.4)).moved(frame.location)
    assert upper.intersect(body, lever).Volume() < 1e-6, "switch fouls plate"
    for component in (usb, body, lever):
        b = component.BoundingBox()
        drop = cq.Solid.makeBox(b.xlen, b.ylen, 20-b.zmin, (b.xmin, b.ymin, b.zmin))
        assert tray.intersect(drop).Volume() < 1e-6, "rear lip blocks insertion"
    print("Rear ports: 12 × 6 plug + 0.4 clearance, slider access and vertical insertion verified")


def check_hardware(tray, upper):
    # Rear-entry gauge below USB only. The underside closes before the cell.
    gauge = cq.Solid.makeBox(2, 25, ARCH["rise"]-0.2, (-1, ARCH["end_y"], BOTTOM))
    assert tray.intersect(gauge).Volume() < 1e-6, "blocked rear lift"
    assert tray.isInside((0, 0, BOTTOM+1)), "centre floor missing"
    screw = plate.SCREW
    for ref, frame in plate.screw_frames():
        # Check the exported pilot and its closed end, not the nominal cutter alone.
        end = plate.WEB + screw["pilot_depth"]
        probe = cq.Solid.makeCylinder(screw["pilot"]/2 - 0.01, end, (0, 0, -end+0.01))
        assert tray.intersect(probe.moved(frame.location)).Volume() < 1e-6, ref
        assert tray.isInside(frame.toWorldCoords((0, 0, -end-0.2))), ref
        r = screw["diameter"]/2
        head = screw["head"]/2
        seat = (screw["countersink"]-screw["head"])/2
        shaft = cq.Solid.makeCylinder(r, screw["length"], (0, 0, -screw["length"]-seat))
        cone = cq.Solid.makeCone(r, head, head-r, (0, 0, -seat-head+r))
        assert upper.intersect(shaft.fuse(cone).moved(frame.location)).Volume() < 1e-6, ref
    print("Six screw heads, shafts and blind pilots verified")

    # H3 sits under the left Shift overhang. The Ø4.1 PCB hole checks the
    # neck, but the boss flares out below it, beside the hot-swap socket.
    # Bound SW_Choc_V1_Hotswap's entire back courtyard in the key frame.
    key = geo.LEFT_SHIFT
    shift = plate.frame(key.u, key.v, key.rot, False)
    depth = BATTERY["underside_allowance"]
    underside = layout.PLATE_TO_PCB + layout.PCB_T
    socket = cq.Solid.makeBox(14.7, 7.0, depth, (-9.85, -8.35, -underside-depth))
    gap = tray.distance(socket.moved(shift.location))
    assert gap > 0.4, f"H3 to left Shift socket: {gap:.3f} mm"
    print(f"H3: {gap:.2f} mm to left Shift socket envelope")

    b = BATTERY
    x, y = b["centre"]
    w, h, thickness = b["max_pack"]
    z = FLOOR + b["tape"]
    # Include 1 mm lateral margin beyond the maximum protected pack.
    pack = cq.Solid.makeBox(w+2, h+2, thickness, (x-w/2-1, y-h/2-1, z))
    leads = cq.Solid.makeBox(b["exit_width"]-2, 12, 3, (b["exit_x"]-b["exit_width"]/2+1, y+h/2, z))
    assert tray.intersect(pack, leads).Volume() < 1e-6
    # Use the lowest PCB height over the entire bay (outboard edge on the straight wing).
    outer = x + b["inside"][0]/2
    underside = board_point(outer + 1, 0, layout.PLATE_TO_PCB + layout.PCB_T)
    assert underside[0] >= outer
    gap = underside[2] - b["underside_allowance"] - z - thickness
    assert gap > 1.5, gap
    print(f"Battery: {w} × {h} × {thickness} mm plus tape; {gap:.2f} mm nominal spare height")


def main():
    posts = supports()
    tray = build(posts)
    path = OUT / "tray"
    black = cq.Color(*CASE_BLACK)
    cq.Assembly(tray, name="Tray", color=black).export(str(path.with_suffix(".step")))
    # Resolve the steep corners at the 0.1 mm lip probes on both wings.
    tray.exportStl(str(path.with_suffix(".stl")), tolerance=0.015, angularTolerance=0.14, relative=False)
    mesh = trimesh.load_mesh(path.with_suffix(".stl"))
    # Four through-openings: USB, power, reset and SWD.
    assert mesh.is_volume and mesh.body_count == 1 and mesh.euler_number == 2 - 2*4
    check_contacts(mesh, posts)
    check_palm(mesh)
    check_arch(mesh)
    check_perimeter(mesh)
    check_bores(posts)
    mesh.units = "mm"
    mesh.export(path.with_suffix(".3mf"))
    assert trimesh.load_mesh(path.with_suffix(".3mf")).is_volume
    print("Tray envelope:", mesh.extents.round(3))
    lower = cq.importers.importStep(str(path.with_suffix(".step"))).val()
    upper = cq.importers.importStep(str(OUT / (plate.NAME + ".step"))).val()
    assert lower.isValid() and len(lower.Solids()) == 1
    # Use adaptive integration for the broad spline face, not fixed-order quadrature.
    assert abs(lower.Volume(tol=1e-6)/mesh.volume - 1) < 0.001
    assert lower.intersect(upper).Volume() < 1e-5, "tray collides with plate"
    check_ports(lower, upper)
    check_hardware(lower, upper)
    assembly = cq.Assembly(name="FatBee")
    assembly.add(upper, name="Plate", color=black)
    assembly.add(lower, name="Tray", color=black)
    assembly.export(str(OUT / "assembly.step"))
    path.with_suffix(".json").write_text(json.dumps(dict(units="mm", layout=layout.SOURCE.name, pcb_rev=design.MOUNT_REV,
        splay_deg=layout.SPLAY, floor=FLOOR, bottom=BOTTOM,
        case="B2 Soft V", ledge=LEDGE, lip_gap=LIP_GAP, palm_rest=PALM, arch=ARCH,
        supports=posts, screw=plate.SCREW, battery=BATTERY,
        rear_ports=dict(J1=plate.USB, SW71=plate.POWER_SLOT)), indent=2) + "\n")
    print("Tray and plate: no solid interference")


if __name__ == "__main__":
    main()
