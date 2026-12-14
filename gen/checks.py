"""Verify the generated schematic and board.  Run with KiCad's bundled Python; exits non-zero on failure."""
import json
import math
import os
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import board as geo      # noqa: E402
import build_pcb as bp   # noqa: E402
import design            # noqa: E402
import kicad             # noqa: E402
import layout            # noqa: E402
import progressive       # noqa: E402
import routes            # noqa: E402
import sexpr             # noqa: E402

HW = os.path.join(os.path.dirname(HERE), "pcb")
PCB, SCH = os.path.join(HW, "fatbee.kicad_pcb"), os.path.join(HW, "fatbee.kicad_sch")
FAILED = []


def report(name, problems, detail=""):
    print(("ok   " if not problems else "FAIL ") + name + (f"  ({detail})" if detail and not problems else ""))
    for p in problems[:12]:
        print("       ", p)
    if problems:
        FAILED.append(name)


def check_plate(brd):
    """Check registration, not elasticity. Report what local seat relief still has to absorb."""
    with open(layout.PRINT_DIR / "faceplate.json") as f:
        plate = json.load(f)
    seats = {s["name"]: s for s in plate["openings"]}
    bad, worst, height, tilt = [], 0., 0., 0.
    if (plate.get("layout") != layout.SOURCE.name or plate.get("splay_deg") != layout.SPLAY
            or plate.get("plate_rev") != design.PLATE_REV):
        bad.append("plate layout, revision or splay is stale; rebuild the plate before the PCB")
    # The v42 key layout did not change when H3 moved. Check the actual
    # plate screw axes against the PCB holes at the neutral surface too.
    mounts = {m["ref"]: m for m in plate["mounts"]}
    if plate.get("pcb_rev") != design.MOUNT_REV or mounts.keys() != geo.BOSS_HOLES.keys():
        bad.append("plate mounting revision is stale; rebuild the plate before the PCB")
    for ref, mount in mounts.items():
        hole = brd.FindFootprintByReference(ref)
        if not hole:
            bad.append(f"{ref}: plate mount has no PCB hole")
            continue
        u, v = bp.D(hole.GetPosition())
        x, z, a = progressive.surface(u, layout.NEUTRAL)
        normal = mount["normal"]
        centre = [p - layout.NEUTRAL*d for p, d in zip(mount["centre"], normal)]
        if math.dist(centre, (x, v, z)) > 0.01 or math.dist(normal, (math.sin(a), 0, math.cos(a))) > 1e-5:
            bad.append(f"{ref}: plate screw axis misses PCB bore")
    for k in design.KEYS:
        fp = brd.FindFootprintByReference(f"SW{k.ref}")
        u, v = bp.D(fp.GetPosition())
        x, z, a = progressive.surface(u, layout.NEUTRAL)
        seat = seats[k.name]
        n = seat["normal"]
        tx, ty, tz = (p - layout.NEUTRAL * d for p, d in zip(seat["centre"], n))
        yaw = math.degrees(math.asin(seat["x_axis"][1]))
        # Check the two exports against the KLE independently, including T/Y
        # and G/H, whose yaw differs from the rest of their respective wings.
        if math.dist((u, v), (k.x, k.v)) > 0.001 or abs(yaw-k.rot) > 0.001:
            bad.append(f"{k.name}: switch location or plate yaw differs from {layout.SOURCE.name}")
        # The bottom-side socket datum must be 180° from the seat's local X
        # on every key. Do not accept a reversed switch as equivalent.
        error = abs((fp.GetOrientationDegrees() - yaw) % 360 - 180)
        xy, dz = math.hypot(x-tx, v-ty), z-tz
        da = abs(math.degrees(a - math.atan2(n[0], n[2])))
        worst, height, tilt = max(worst, xy), max(height, abs(dz)), max(tilt, da)
        space = k.name in ("LSPC", "RSPC")
        recess = progressive.seat(k.u, space)[3]
        if xy > 0.01 or error > 0.01 or abs(dz-recess) > 0.005 or da > (1 if space else 0.01):
            bad.append(f"{k.name}: XY {xy:.3f}, yaw {error:.3f}, Z {dz:.3f}, tilt {da:.3f}")
        if k.name in ("6", "B") and (abs(a) > 1e-6 or abs(z + layout.NEUTRAL - 12.7) > 0.001):
            bad.append(f"{k.name}: not level at the crest")
    report("uniform socket orientation vs progressive plate", bad, f"{len(design.KEYS)} keys, worst XY {worst:.4f} mm")
    print(f"     local accommodation vs smooth arc: up to {height:.3f} mm Z, {tilt:.3f} deg tilt")


def check_passages(brd):
    """Test the drilled supports and stabilizer windows in the routed outline."""
    outline = pcbnew.SHAPE_POLY_SET()
    brd.GetBoardPolygonOutlines(outline, False)
    bad = []
    for k in design.KEYS:
        if k.name not in ("LSPC", "RSPC"):
            continue
        for x in (-12, 12):
            for label, y, dx, dy in (("stem", 0, 2.05, 2.2), ("heel", 7, 1.7, 1.5)):
                if any(outline.Contains(bp.P(k.pt(x + i*dx, y + j*dy)))
                       for i in (-1, 0, 1) for j in (-1, 0, 1)):
                    bad.append(f"{k.name} {x}: board material in {label} passage")
    air = rectangle(geo.HALF_WIDTH + 10, -80, 80)
    air.BooleanSubtract(outline)
    for ref, pos in geo.DRILLED_SUPPORTS.items():
        hole = brd.FindFootprintByReference(ref)
        if not hole or math.dist(bp.D(hole.GetPosition()), pos) > 0.01:
            bad.append(f"{ref}: missing or displaced")
            continue
        pad = next(iter(hole.Pads()))
        diameter = geo.BOSS_BORE if ref in geo.BOSS_HOLES else geo.PIN_BORE
        drill = pad.GetDrillSize()
        if pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH or any(
                abs(pcbnew.ToMM(d) - diameter) > 1e-6 for d in (drill.x, drill.y)):
            bad.append(f"{ref}: expected {diameter} mm unplated passage")
        # Test the entire circumference against all routed voids and the perimeter.
        web = pcbnew.ToMM(air.Distance(pad.GetPosition())) - diameter/2
        if web < (8.0 if ref in geo.BOSS_HOLES else 1.0):
            bad.append(f"{ref}: only {web:.3f} mm from bore wall to routed edge")
    report("independent drilled passages and stabilizer reliefs", bad, "6 bosses, 4 pins, 4 stems + 4 heels")


def polygon(points):
    poly = pcbnew.SHAPE_POLY_SET()
    poly.NewOutline()
    for corner in points:
        poly.Append(bp.P(corner))
    return poly


def rectangle(x, low, high):
    return polygon(((-x, high), (x, high), (x, low), (-x, low)))


def check_spine(stock):
    """Clip away both continuous end bands, then restore each independently."""
    bad = []
    if stock.Distance(bp.P(geo.CENTRE_POST)) < bp.mm(geo.CENTRE_WINDOW/2 - 0.005):
        bad.append("insufficient centre post clearance")
    for tip in geo.stop_centres():
        radius = pcbnew.ToMM(stock.Distance(bp.P(tip)))
        if abs(radius - geo.STOP_DIAMETER/2) > 0.005:
            bad.append(f"missing or oversized circular stop at {tip}: R{radius:.3f}")
    # These strips must be free of routing, not just connected at one point.
    for span, low, high in ((30, 33.26, 55.24), (40, -50.4, -46.4)):
        strip = rectangle(span, low, high)
        strip.BooleanSubtract(stock)
        if strip.Area():
            bad.append(f"broken end band at Y={low}..{high}")

    left = {"R", "F", "V"}
    right = {"U", "J", "N"}
    keys = left | right | geo.SPINE_KEYS
    for low, high, expected in ((-30, 31, (left, geo.SPINE_KEYS, right)),
                                (-60, 31, (keys,)), (-30, 66, (keys,))):
        band = pcbnew.SHAPE_POLY_SET(stock)
        band.BooleanIntersection(rectangle(60, low, high))
        groups = [{name for name in keys if band.Contains(bp.P(routes.KEY[name].pt(0, 0)), i)}
                  for i in range(band.OutlineCount())]
        if len(groups) != len(expected) or any(group not in groups for group in expected):
            bad.append(f"unexpected spine connections at Y={low}..{high}: {groups}")
    report("six-key centre, six circular stops and continuous end bands", bad)


def check_milling(outline):
    """Check continuous tool clearance, including the slot-to-pocket junctions."""
    bad = []
    slots, _ = geo.cuts()
    # Whole-segment distances, not sampled points. Allow 5 µm for the
    # polygon approximation of the nominal round ends.
    for path in slots:
        for a, b in zip(path, path[1:]):
            seg = pcbnew.SEG(bp.P(a), bp.P(b))
            if outline.SquaredDistanceToSeg(seg) < bp.mm(geo.SLOT/2 - 0.005)**2:
                bad.append(f"narrow or missing relief {a} to {b}")

    # Close gaps a round Ø1 mm cutter cannot enter without overcutting.
    # In rev 1.2 this left a second attachment at each inner stabilizer.
    stock = pcbnew.SHAPE_POLY_SET(outline)
    tool = (bp.mm(0.5), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, bp.mm(0.001))
    stock.Inflate(*tool)
    stock.Deflate(*tool)
    if (len(slots) != 3 or outline.HoleCount(0) != 8 or
            stock.OutlineCount() != 1 or stock.HoleCount(0) != 8):
        bad.append("expected three internal slots, four stem windows and one post window before and after milling")

    check_spine(stock)
    report("Ø1 mm cutter access", bad, f"{len(slots)} internal paths")


def check_relief_margins(brd, outline):
    """Measure slot clearances to the actual socket footprints, drills and traces."""
    air = rectangle(geo.HALF_WIDTH + 10, -80, 80)
    air.BooleanSubtract(outline)
    bad = []
    traces = [t.GetEffectiveShape(t.GetLayer()) for t in brd.GetTracks()]
    for tip in geo.stop_centres():
        gap = pcbnew.ToMM(min(t.Distance(bp.P(tip)) for t in traces)) - geo.STOP_DIAMETER/2
        if gap < 0.60:
            bad.append(f"trace or via only {gap:.3f} mm from slot end at {tip}")
    for key in design.KEYS:
        if abs(key.x) > geo.SPACE_ROOT[0] + 10:
            continue
        fp = brd.FindFootprintByReference(f"SW{key.ref}")
        # B.Fab is the socket body; the courtyard also includes solder lands.
        edges = [pcbnew.SEG(item.GetStart(), item.GetEnd()) for item in fp.GraphicalItems()
                 if item.GetLayer() == pcbnew.B_Fab and item.GetShape() == pcbnew.SHAPE_T_SEGMENT]
        if not edges or min(air.SquaredDistanceToSeg(edge) for edge in edges) < bp.mm(0.5)**2:
            bad.append(f"{key.name}: missing socket outline or less than 0.5 mm to cut")
        for pad in fp.Pads():
            diameter = pad.GetDrillSize().x
            if diameter and air.Distance(pad.GetPosition()) < diameter/2 + bp.mm(1.0):
                bad.append(f"{key.name}: less than 1 mm from drill wall to cut")
    report("bend slot margins to sockets, switch holes and trace turns", bad)


def check_transitions(brd):
    """Inspect the outline and the actual tracks crossing both bends at the rear."""
    outline = pcbnew.SHAPE_POLY_SET()
    brd.GetBoardPolygonOutlines(outline, False)
    bad = []
    if outline.OutlineCount() != 1:
        bad.append("disconnected board")
    # Require solid material on both sides of the 6–T/Y slot, and across
    # the entire centre elsewhere. The outline here excludes drilled holes.
    spine = rectangle(6, -32, 54)
    (left, y), (right, _) = geo.SIX_TY
    r = geo.STOP_DIAMETER/2 + 0.005
    spine.BooleanSubtract(polygon([(left-r, y-r), (left-r, y+r), (right+r, y+r), (right+r, y-r)]))
    spine.BooleanSubtract(outline)
    if spine.Area():
        bad.append("unexpected cut between B and USB outside the 6–T/Y relief")
    report("continuous spine", bad)
    if not bad:
        check_milling(outline)
        check_relief_margins(brd, outline)

    bad, crossing = [], {-1: [], 1: []}
    x0, x1 = geo.BUS_SPAN
    v0, v1 = geo.BUS_BAND
    for t in brd.GetTracks():
        a, b = bp.D(t.GetStart()), bp.D(t.GetEnd())
        if t.Type() == pcbnew.PCB_VIA_T:
            if progressive.FLAT <= abs(a[0]) <= progressive.FLAT + (progressive.RADIUS-layout.NEUTRAL)*progressive.ANGLE:
                bad.append(f"via in transition at {a}")
            continue
        for s in (-1, 1):
            # Clip to the X extent and subtract the bus slope before testing V.
            (xa, va), (xb, vb) = sorted(((s*a[0], a[1]), (s*b[0], b[1])))
            lo, hi = max(x0, xa), min(x1, xb)
            if lo > hi:
                continue
            if xa == xb:
                vs = [v - geo.sweep(xa) for v in (va, vb)]
            else:
                vs = [va + (vb-va)*(x-xa)/(xb-xa) - geo.sweep(x) for x in (lo, hi)]
            if max(vs) < v0 or min(vs) > v1:
                continue
            crossing[s].append(t.GetNetname())
            if xa > x0 or xb < x1 or abs(vs[1]-vs[0]) > 0.01:
                bad.append(f"{t.GetNetname()}: not a straight through crossing: {a} to {b}")
    for fp in brd.GetFootprints():
        for pad in fp.Pads():
            x, v = bp.D(pad.GetPosition())
            if x0 <= abs(x) <= x1 and v0 <= v - geo.sweep(x) <= v1:
                bad.append(f"pad {fp.GetReference()}.{pad.GetNumber()} in rear bus")
    common = [f"ROW{i}" for i in range(5)] + [f"COL{i}" for i in range(8, 15)] + ["GND", "VBUS", "VSYS"]
    left = common + ["GND", "USB_DP", "USB_DN", "COL6", "COL7"]
    if sorted(crossing[-1]) != sorted(left) or sorted(crossing[1]) != sorted(common):
        bad.append(f"unexpected rear bus nets {crossing}")
    report("via-free transitions; straight rear crossings", bad, f"{len(left)} left, {len(common)} right")


def check_profile(brd):
    """Check the splayed outline and the alignment of the edge-mounted controls."""
    outline = pcbnew.SHAPE_POLY_SET()
    brd.GetBoardPolygonOutlines(outline, False)
    box = outline.BBox()
    left = bp.OX - pcbnew.ToMM(box.GetLeft())
    right = pcbnew.ToMM(box.GetRight()) - bp.OX
    errors = [] if max(abs(w - geo.HALF_WIDTH) for w in (left, right)) < 0.001 else [
        f"PCB edges must be at ±{geo.HALF_WIDTH} mm relative to the crest"]
    report("symmetric PCB width", errors, f"{left:.3f} mm left, {right:.3f} mm right")
    x0 = math.ceil(pcbnew.ToMM(box.GetLeft()) - bp.OX + geo.REAR_RADIUS)
    x1 = math.floor(pcbnew.ToMM(box.GetRight()) - bp.OX - geo.REAR_RADIUS)
    bad = []
    for x in range(x0, x1 + 1):
        v = geo.rear(x)
        if not outline.Contains(bp.P((x, v - 0.15))) or outline.Contains(bp.P((x, v + 0.05))):
            bad.append(f"rear edge breaks the angled profile at X={x}")
    for ref, angle, inset in (("J1", 0, routes.USB_INSET), ("SW71", geo.REAR_ANGLE, routes.POWER_INSET)):
        fp = brd.FindFootprintByReference(ref)
        x, v = bp.D(fp.GetPosition())
        if abs(fp.GetOrientationDegrees() - angle) > 0.01 or abs(
                (geo.rear(x) - v) * math.cos(math.radians(angle)) - inset) > 0.01:
            bad.append(f"{ref} not aligned with rear edge")
        if ref == "J1" and abs(x) > 0.01:
            bad.append("USB-C not centred")
    # Only the USB mouth and the power lever are allowed to overhang.
    for ref in routes.placement().keys() - {"J1", "SW71"}:
        fp = brd.FindFootprintByReference(ref)
        if fp is None:
            bad.append(f"{ref} missing")
            continue
        court = fp.GetCourtyard(pcbnew.B_CrtYd)
        court.BooleanSubtract(outline)
        if court.OutlineCount():
            bad.append(f"{ref} courtyard crosses the PCB outline")
    report("splayed profile, centred USB, power switch and auxiliary part fit", bad)


def check_usb(brd):
    """Check C165948 in board coordinates, independent of the local footprint origin."""
    fp = brd.FindFootprintByReference("J1")
    bad = []
    # HRO drawing 2020-12-08, component side. Ground and power contacts
    # share four lands; the data, CC and SBU contacts each have their own.
    groups = ("A1 B12", "A4 B9", "B8", "A5", "B7", "A6", "A7", "B6", "A8", "B5", "B4 A9", "B1 A12")
    xs = (-3.2, -2.4, -1.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 1.75, 2.4, 3.2)
    expected = {num: (x, 0.6 if " " in group else 0.3)
                for x, group in zip(xs, groups) for num in group.split()}
    slots = {(sign*4.325, inset, length) for sign in (-1, 1) for inset, length in ((2.11, 1.4), (6.29, 1.7))}
    pegs = {(-2.89, 5.79), (2.89, 5.79)}
    if fp.GetField("LCSC").GetText() != "C165948" or abs(geo.REAR - bp.D(fp.GetPosition())[1] - 3.185) > 0.001:
        bad.append("wrong part or housing centre")
    for pad in fp.Pads():
        num = pad.GetNumber()
        x, v = bp.D(pad.GetPosition())
        pos = round(x, 4), round(geo.REAR-v, 4)
        size = pad.GetSize(pcbnew.B_Cu)
        if num in ("", "SH"):
            if pad.IsOnLayer(pcbnew.B_Paste):
                bad.append("paste over peg or shell slot")
            drill = pad.GetDrillSize()
            if num == "SH":
                slots.discard((*pos, pcbnew.ToMM(drill.y)))
                if (pad.GetNetname() != "GND" or pad.GetAttribute() != pcbnew.PAD_ATTRIB_PTH or
                        drill.x != bp.mm(0.6) or min(size.x - drill.x, size.y - drill.y) < bp.mm(0.4)):
                    bad.append(f"J1 shell {pos}: check plating, ground and annular copper")
            else:
                pegs.discard(pos)
                if pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH or not drill.x == drill.y == bp.mm(0.6):
                    bad.append(f"J1 locating hole {pos}: expected Ø0.60 NPTH")
            continue
        target, width = expected.pop(num, (math.inf, 0))
        if (max(abs(x-target), abs(geo.REAR-v-6.86), abs(pcbnew.ToMM(size.x)-width),
                abs(pcbnew.ToMM(size.y)-1.14)) > 0.001 or not pad.IsOnLayer(pcbnew.B_Paste)):
            bad.append(f"J1.{num}: check position, size and paste")
    if expected:
        bad.append(f"missing J1 pins: {list(expected)}")
    if slots or pegs:
        bad.append(f"missing or misplaced J1 slots {slots} or pegs {pegs}")
    report("HRO USB-C contact pattern and shell grounding", bad, "16 contacts on 12 lands")


def check_sockets(brd):
    """Preserve the copper ring without merging the hole and SMT mask apertures."""
    bad = []
    for key in design.KEYS:
        ref = f"SW{key.ref}"
        pads = list(brd.FindFootprintByReference(ref).Pads())
        for num, offset in (("1", (-5, -3.75)), ("2", (0, -5.95))):
            same = [pad for pad in pads if pad.GetNumber() == num]
            holes = [p for p in same if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
            lands = [p for p in same if p.IsOnLayer(pcbnew.B_Paste)]
            if len(holes) != 1 or len(lands) != 1:
                bad.append(f"{ref}.{num}: expected one plated hole and one paste aperture")
                continue
            hole, land = holes[0], lands[0]
            drill, size = hole.GetDrillSize(), hole.GetSize(pcbnew.B_Cu)
            if (math.dist(bp.D(hole.GetPosition()), key.pt(*offset)) > 0.001 or
                    not drill.x == drill.y == bp.mm(3.10) or not size.x == size.y == bp.mm(3.60)):
                bad.append(f"{ref}.{num}: wrong socket collar bore, land or position")
            gap = land.GetEffectiveShape(pcbnew.B_Cu).Distance(hole.GetPosition()) - size.x/2
            if gap < bp.mm(0.119):
                bad.append(f"{ref}.{num}: insufficient separation between barrel copper and paste pad")
    report("Kailh contact barrels and land spacing", bad, f"{2*len(design.KEYS)} × Ø3.10 on Ø3.60")


def check_battery_switch(brd):
    """The common must isolate the pack, not just switch the keyboard load."""
    switch = brd.FindFootprintByReference("SW71")
    bad = []
    if (switch.GetValue(), switch.GetFPID().GetLibItemName(), switch.GetField("LCSC").GetText()) != (
            "PCM12SMTBR", "SW_SPDT_PCM12", "C18197923"):
        bad.append("SW71: wrong switch, land pattern or order code")
    pins = {pad.GetNumber(): pad.GetNetname() for pad in switch.Pads() if pad.GetNumber()}
    if pins.get("1") != "VBAT" or pins.get("2") != "BAT+" or not pins.get("3", "").startswith("unconnected-"):
        bad.append(f"SW71 contacts: {pins}")
    if brd.FindFootprintByReference("R5").GetValue() != "10k":
        bad.append("charge current changed: recheck battery and switch ratings")
    # With J2 opening toward +X on the underside, the rear contact must
    # be positive. Pin numbers alone differ between JST-PH CAD libraries.
    jack = brd.FindFootprintByReference("J2")
    contacts = {p.GetNumber(): p for p in jack.Pads() if p.GetNumber() in ("1", "2")}
    if (jack.GetOrientationDegrees() != -90 or
            {n: pad.GetNetname() for n, pad in contacts.items()} != {"1": "BAT+", "2": "GND"} or
            bp.D(contacts["1"].GetPosition())[1] <= bp.D(contacts["2"].GetPosition())[1]):
        bad.append("J2: check battery lead orientation and polarity")
    report("battery switch, J2 polarity and charger", bad, "PCM12SMTBR 300 mA / 6 V DC, 100 mA nominal charge")


def check_copper_free(brd):
    """No pour on the flexures (it would crack) or beside the antenna (it would detune it)."""
    bad = []
    fills = [(z.GetFilledPolysList(l), l) for z in brd.Zones() if not z.GetIsRuleArea()
             for l in (pcbnew.F_Cu, pcbnew.B_Cu) if z.IsOnLayer(l)]
    # Keep the formed front edge below the two spacebars copper-free.
    front = rectangle(32.55, -57, -48.4)
    if any(front.Collide(t.GetEffectiveShape(t.GetLayer())) for t in brd.GetTracks()):
        bad.append("track or via at the front edge")
    if any(front.Collide(p.GetEffectiveShape(l)) for p in brd.GetPads()
           for l in (pcbnew.F_Cu, pcbnew.B_Cu) if p.IsOnLayer(l)):
        bad.append("pad at the front edge")
    for fill, layer in fills:
        overlap = pcbnew.SHAPE_POLY_SET(fill)
        overlap.BooleanIntersection(front)
        if overlap.Area():
            bad.append(f"front edge pour on {brd.GetLayerName(layer)}")
    vias = [bp.D(t.GetPosition()) for t in brd.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    for name, poly, novia in routes.keepouts():
        if novia:
            bad.extend(f"{name}: via at {p}" for p in vias if routes._inside(p, poly))
        # A shared boundary is not a pour inside the keepout. Intersect the
        # full polygons; allow only rounding at oblique antenna edges.
        region = polygon(poly)
        for fill, layer in fills:
            overlap = pcbnew.SHAPE_POLY_SET(fill)
            overlap.BooleanIntersection(region)
            area = overlap.Area() / bp.mm(1)**2
            if area > (1e-5 if name == "antenna" else 0):
                bad.append(f"{name}: {area:.6f} mm² pour on {brd.GetLayerName(layer)}")
        if name == "antenna":
            for t in brd.GetTracks():
                if routes._inside(bp.D(t.GetStart()), poly) or routes._inside(bp.D(t.GetEnd()), poly):
                    bad.append(f"antenna: {t.GetNetname()} copper at {bp.D(t.GetStart())}")
    report("front centre edge copper-free; no bend pours or vias; antenna clear", bad, f"{len(fills)} pours checked")


def check_assembly(brd):
    bad = []
    for ref in design.PARTS:
        fp = brd.FindFootprintByReference(ref)
        if fp is None:
            bad.append(f"{ref} missing")
        elif fp.GetLayer() != pcbnew.B_Cu:
            bad.append(f"{ref} not on the bottom side")
    holes = {fp.GetReference() for fp in brd.GetFootprints() if fp.GetReference().startswith("H")}
    if holes != set(geo.DRILLED_SUPPORTS):
        bad.append(f"unexpected support references: {holes ^ set(geo.DRILLED_SUPPORTS)}")
    if abs(pcbnew.ToMM(brd.GetDesignSettings().GetBoardThickness()) - layout.PCB_T) > 1e-6:
        bad.append("board thickness is not 0.6 mm")
    report("single-sided assembly, mounting holes, thickness", bad, f"{len(design.PARTS)} parts on B.Cu")

    # DRC permits same-net via-in-pad. For this ordinary tented-via order,
    # the full drill must be outside the paste pads, even for hand-routed vias.
    bad = []
    vias = [(via.GetPosition(), via.GetDrillValue() // 2) for via in brd.GetTracks()
            if via.Type() == pcbnew.PCB_VIA_T]
    fitted = set()
    for pad in brd.GetPads():
        ref = pad.GetParentFootprint().GetReference()
        if pad.IsOnLayer(pcbnew.F_Paste):
            bad.append(f"{ref}: unexpected top paste")
        if not pad.IsOnLayer(pcbnew.B_Paste):
            continue
        fitted.add(ref)
        for centre, radius in vias:
            if pad.HitTest(centre, radius):
                bad.append(f"{ref}.{pad.GetNumber()}: via in paste pad at {bp.D(centre)}")
    expected = {ref for ref, part in design.PARTS.items() if not part["dnp"]}
    if fitted != expected:
        bad.append(f"paste and assembly references differ: {sorted(fitted ^ expected)}")
    report("bottom paste and via separation", bad, f"{len(fitted)} placements, {len(vias)} vias")


def check_kicad(tmp):
    def run(*args):
        return subprocess.run([kicad.cli()] + list(args), capture_output=True, text=True)

    erc = os.path.join(tmp, "erc.json")
    run("sch", "erc", "--format", "json", "--severity-all", "-o", erc, SCH)
    v = [x for sh in json.load(open(erc)).get("sheets", []) for x in sh["violations"]]
    report("ERC", [f"{x['type']}: {x['description']}" for x in v], "0 violations")

    net = os.path.join(tmp, "fatbee.net")
    run("sch", "export", "netlist", "--format", "kicadsexpr", "-o", net, SCH)
    tree = sexpr.parse(open(net).read())
    got = {(sexpr.first(n, "ref")[1], sexpr.first(n, "pin")[1]): sexpr.first(net_, "name")[1]
           for net_ in sexpr.find(sexpr.first(tree, "nets"), "net") for n in sexpr.find(net_, "node")}
    bad = []
    for ref, part in design.PARTS.items():
        for pin, name in part["pins"].items():
            g = got.get((ref, pin), "")
            if (g != design.pcb_net(name)) if name else not (g == "" or g.startswith("unconnected-")):
                bad.append(f"{ref}.{pin}: design {name}, schematic {g}")
    report("schematic netlist == design.py", bad, f"{sum(len(p['pins']) for p in design.PARTS.values())} pins")

    drc = os.path.join(tmp, "drc.json")
    run("pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "--units", "mm", "-o", drc, PCB)
    d = json.load(open(drc))
    for key, name in (("violations", "DRC"), ("unconnected_items", "DRC unconnected"),
                      ("schematic_parity", "schematic parity")):
        report(name, [f"{x['type']}: {x['description']}" for x in d.get(key, [])], "0")


def main():
    brd = pcbnew.LoadBoard(PCB)
    check_plate(brd)
    check_passages(brd)
    check_transitions(brd)
    check_profile(brd)
    check_usb(brd)
    check_sockets(brd)
    check_battery_switch(brd)
    check_copper_free(brd)
    check_assembly(brd)
    with tempfile.TemporaryDirectory() as tmp:
        check_kicad(tmp)
    print("FAILED: " + ", ".join(FAILED) if FAILED else "all checks passed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
