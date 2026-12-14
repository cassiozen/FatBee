# /// script
# requires-python = ">=3.11"
# dependencies = ["shapely>=2"]
# ///
"""Screen the shipped KiCad profile and drills against the printed plate and tray.

This reads the project's metric, absolute, straight-segment Gerber/Excellon
exports, not the generator's slot definitions. It is not a strain simulation.
"""
import json
import math
import re
import zipfile

from shapely import LineString, Point, Polygon, box, get_parts, union_all

import layout


def profile(text):
    assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text
    loops = []
    for line in text.splitlines():
        if line.startswith(("G02", "G03")):
            raise ValueError("Expected a polygonal KiCad profile")
        if not line.startswith(("X", "Y")):
            continue
        match = re.fullmatch(r"X(-?\d+)Y(-?\d+)D0([12])\*", line)
        assert match, line
        x, y, op = match.groups()
        if op == "2":
            loops.append([])
        loops[-1].append((int(x)/1e6 - 180, int(y)/1e6 + 100))
    assert loops and all(p[0] == p[-1] for p in loops)
    loops.sort(key=lambda p: -Polygon(p).area)
    stock = Polygon(loops[0], loops[1:])
    assert stock.is_valid, "invalid routed profile"
    return stock


def drills(text):
    assert "METRIC" in text and "G90" in text
    tools = {}
    radius = None
    for line in text.splitlines():
        if line.startswith("T"):
            if "C" in line:
                tool, diameter = line.split("C")
                tools[tool] = float(diameter)
            else:
                radius = tools[line]/2
        elif line.startswith(("X", "Y")):
            assert radius is not None, "drill tool not selected"
            pts = []
            for part in line.split("G85"):
                match = re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", part)
                assert match, line
                x, y = map(float, match.groups())
                pts.append((x - 180, y + 100))
            axis = Point(pts[0]) if len(pts) == 1 else LineString(pts)
            yield axis.buffer(radius, quad_segs=32)


def check_spine(stock, outer):
    # Check connectivity on the drilled laminate, not the uncut key centres.
    left = {"R", "F", "V"}
    centre = {"6", "T", "Y", "G", "H", "B"}
    right = {"U", "J", "N"}
    sites = {k.name: Point(k.x, k.v) for k in layout.load_keys() if k.name in left | centre | right}

    def groups(x, low, high):
        # 1.7 mm centre-hole radius, plus the optional 0.4 mm erosion and
        # rounding allowance. Disregard scraps outside the switch sites.
        parts = get_parts(stock.intersection(box(-x, low, x, high)))
        return [keys for part in parts if (keys := {k for k, p in sites.items() if part.distance(p) < 2.2})]

    # Clip just inside the stops. The plate-derived bend plus 10 mm
    # includes both outer clip pockets, but not the outer screw bosses.
    span = outer + 10
    separated = groups(span, -30, 31)
    assert len(separated) == 3 and all(g in separated for g in (left, centre, right)), separated
    for low, high in ((-60, 31), (-30, 66)):
        assert groups(span, low, high) == [left | centre | right], (low, high, "broken end band")


def check_stops(slot, *tips):
    for tip in tips:
        # A semicircular slot cap fails both the radius and arc-coverage tests.
        assert slot.contains(tip) and abs(slot.boundary.distance(tip) - 1) < 0.005, ("stop radius", tip)
        arc = tip.buffer(1, quad_segs=64).boundary.intersection(slot.boundary.buffer(0.005))
        assert arc.length > math.radians(260), ("missing circular stop", tip)


def check_slots(stock):
    """Identify each complete slot by its stops; reject forks into the stem windows."""
    voids = [Polygon(r) for r in stock.interiors]
    assert len(voids) == 8, "expected three slots, four stems and the post"
    assert stock.contains(box(-30, 33.26, 30, 55.24)), "routing in the rear band"
    assert stock.contains(box(-40, -50.4, 40, -46.4)), "routing below the spacebars"
    # Independently measure the 6–T/Y slot in the factory profile, including
    # both ends, the connecting channel and material to the adjacent seams.
    short, = [p for p in voids if p.contains(Point(-0.5, 20.35))]
    check_stops(short, Point(-3, 20.35), Point(2, 20.35))
    assert short.within(box(-4.005, 19.345, 3.005, 21.355)), "oversized 6–T/Y slot"
    assert short.contains(box(-3, 19.805, 2, 20.895)), "narrow 6–T/Y slot"
    neck = short.intersection(LineString([(-0.5, 19), (-0.5, 22)]))
    assert abs(neck.length - 1.10) < 0.005, ("6–T/Y slot width", neck.length)
    voids.remove(short)
    spaces = {k.name: k for k in layout.load_keys() if k.name in ("LSPC", "RSPC")}
    for side, key, x in ((-1, spaces["LSPC"], -9.9), (1, spaces["RSPC"], 10)):
        top, bottom = Point(x, 32.25), Point(side*38, -30.30)
        slot, = [p for p in voids if p.contains(top)]
        assert slot.contains(bottom) and slot.bounds[0]*slot.bounds[2] > 0, "crossed or split slot"
        assert abs(top.distance(stock.exterior) - 23) < 0.005, "rear stop moved"
        check_stops(slot, top, bottom)
        assert short.distance(slot) >= 4.9, "6–T/Y relief too close to a longitudinal slot"
        for dx in (-12, 12):
            assert slot.contains(Point(key.pt(dx, 7.05))), "wire clip outside slot"
            stem, = [p for p in voids if p.contains(Point(key.pt(dx, 0)))]
            assert stem.distance(slot) >= 2.7, "stem window joined to slot or web too thin"
            voids.remove(stem)
        voids.remove(slot)
    post, = voids
    return post


def check_mounts(stock, post, bare, pins):
    """Match actual NPTH hits to the tray's flat datums, independent of hole numbering in KiCad."""
    screws = {"H1", "H3", "H4", "H6", "H7", "H8"}
    assert set(pins) == screws | {"H2", "H5", "H9", "H10", "centre"}
    webs = {}
    for ref, pin in pins.items():
        if ref == "centre":
            p = Point(pin["x"], pin["y"])
            assert post.contains(p) and abs(post.boundary.distance(p) - 4.3) < 0.005
            assert post.boundary.distance(p) - pin["radius"] > 1.29
            continue
        centre = Point(pin["flat"])
        bore, = [h for h in bare if h.contains(centre)]
        radius = 2.05 if ref in screws else 1.1
        assert centre.distance(bore.centroid) < 0.001 and abs(bore.boundary.distance(centre) - radius) < 0.002, ref
        assert radius - pin["radius"] >= 0.349, ref
        # Use the nominal circle radius, not a faceted drill approximation.
        webs[ref] = stock.boundary.distance(bore.centroid) - radius
        assert webs[ref] >= (8 if ref in screws else 1), (ref, webs[ref])
    print("  bore wall to routed edge (mm):", " ".join(f"{k} {v:.3f}" for k, v in webs.items()))


def check_component_drills(stock, plated, bare):
    """Verify finished socket and USB cuts from Excellon, not the KiCad pad definitions."""
    def dimensions(hole):
        x0, y0, x1, y1 = hole.bounds
        return round(x1-x0, 3), round(y1-y0, 3)

    keys = layout.load_keys()
    barrels = [h for h in plated if dimensions(h) == (3.10, 3.10)]
    assert len(barrels) == 2*len(keys), "expected two Ø3.10 plated holes per socket"
    centres = [h.centroid for h in barrels]
    for key in keys:
        for offset in ((-5, -3.75), (0, -5.95)):
            expected = Point(key.pt(*offset))
            # Coordinates in the drill file are rounded to 1 µm.
            assert min(p.distance(expected) for p in centres) < 0.001, (key.name, offset)

    # Measure from the actual straight edge at the USB mouth.
    rear = stock.exterior.intersection(LineString([(0, 50), (0, 60)])).y
    def position(hole):
        return round(hole.centroid.x, 3), round(rear-hole.centroid.y, 3)

    slots = sorted((*position(h), *dimensions(h)) for h in plated if dimensions(h)[0] != dimensions(h)[1])
    expected = sorted((x, inset, 0.60, length) for x in (-4.325, 4.325)
                      for inset, length in ((2.11, 1.40), (6.29, 1.70)))
    assert slots == expected, ("HRO shell slots", slots)
    pegs = sorted(position(h) for h in bare if dimensions(h) == (0.60, 0.60))
    assert pegs == [(-2.89, 5.79), (2.89, 5.79)], ("HRO locating holes", pegs)
    print(f"{len(barrels)} plated Ø3.10 contact holes, four HRO shell slots and two locating holes verified")


def main():
    plate = json.loads((layout.PRINT_DIR / "faceplate.json").read_text())
    tray = json.loads((layout.PRINT_DIR / "tray.json").read_text())
    inner = plate["flat_width"]/2
    outer = inner + (plate["radius"] - layout.NEUTRAL)*math.radians(plate["wing_angle_deg"])
    pins = {p["ref"]: p for p in tray["supports"]}
    assert plate["layout"] == tray["layout"] == layout.SOURCE.name
    with zipfile.ZipFile(layout.FAB_DIR / "gerbers.zip") as gerbers:
        stock = profile(gerbers.read("fatbee-Edge_Cuts.gm1").decode())
        check_slots(stock)
        plated = list(drills(gerbers.read("fatbee-PTH.drl").decode()))
        bare = list(drills(gerbers.read("fatbee-NPTH.drl").decode()))
    # Each switch has two contact barrels, a centre hole and two locating
    # holes. Also expect six bosses, four drilled pins and four auxiliaries.
    keys = len(layout.load_keys())
    assert len(plated) >= 2*keys and len(bare) == 3*keys + 14, "unexpected drill set"
    check_component_drills(stock, plated, bare)
    holes = plated + bare
    assert all(stock.contains(h) for h in holes), "drill intersects a relief"
    drilled = union_all(holes)
    # Follow the V under both spacebar contact holes. A horizontal strip
    # misses the material below the contacts and overhangs the outer ends.
    slope = math.tan(math.radians(layout.SPLAY))
    path = LineString([(x, -52.8 + abs(x)*slope) for x in (-39, 0, 39)])
    front = path.buffer(2.35, cap_style="flat")
    for diameter in (0.8, 1.0):
        r = diameter/2
        swept = stock.buffer(r, quad_segs=96).buffer(-r, quad_segs=96)
        assert swept.geom_type == "Polygon" and len(swept.interiors) == len(stock.interiors)
        # Ignore tiny residuals at polygonal approximations of round corners.
        assert all(p.area < 0.001 for p in get_parts(swept.difference(stock))), "inaccessible cut"
        check_mounts(swept, check_slots(swept), bare, pins)
        core = swept.difference(drilled)
        assert core.geom_type == "Polygon", "detached board section"
        assert core.contains(front), "less than 4.7 mm continuous material below the spacebars"
        check_spine(core, outer)
        # Check for fragile tips or links joined by only a hairline web.
        # This is a geometric screen, not a manufacturing tolerance.
        check_spine(core.buffer(-0.4), outer)
        print(f"Ø{diameter:.1f} cutter: 7 mm 6–T/Y slot, six Ø2 stops, continuous front and rear, "
              f"{len(holes)} drills, 11 supports and both spacebars verified")


if __name__ == "__main__":
    main()
