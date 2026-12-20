# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["cadquery==2.6.1", "trimesh==5.2.4", "shapely>=2", "networkx", "lxml", "scipy", "rtree"]
# ///
"""Check the optional Adafruit 1578 assembly against the exported tray.

Run from the project root after build_tray.py. All shapes except the tray
are clearance envelopes, not vendor models or parts to manufacture.
"""
import cadquery as cq

import build_plate as plate
import build_tray as tray
import layout
import routes

# https://www.adafruit.com/product/1578 — long edge across the keyboard.
SIZE = (36, 29, 4.75)
CENTRE = tuple(tray.BATTERY["centre"])
LEAD_LENGTH = 102
WIRE_RADIUS = 1.5  # clearance envelope for the insulated pair, not one conductor


def lead_path(z, connector):
    """Rise out of the rear gap, then loop parallel to the PCB into J2."""
    x = CENTRE[0] + SIZE[0]/2 - WIRE_RADIUS  # leave at the pack's rear-right corner
    y = CENTRE[1] + SIZE[1]/2
    turn_y = 30.5
    loop_x = 77
    end = connector.toWorldCoords((0, 5.4, 9.4))
    loop_radius = (end.y - turn_y)/2
    assert loop_radius >= 8
    a = cq.Vector(x, y, z)
    b = cq.Vector(x, 21, z)
    # Extend the plug axis out to the turn so the return clears the raised
    # floor without entering the socket allowance on the tilted wing.
    outward = connector.zDir
    e = end + outward*((loop_x-end.x)/outward.x)
    d = cq.Vector(loop_x, turn_y, e.z)
    mid = (d+e)*0.5 + outward*loop_radius
    return cq.Wire.assembleEdges([
        cq.Edge.makeLine(a, b),
        cq.Edge.makeBezier([b, b+cq.Vector(0, 5, 0), d-outward*5, d]),
        cq.Edge.makeThreePointArc(d, mid, e),
        cq.Edge.makeLine(e, end),
    ])


def main():
    lower = cq.importers.importStep(str(tray.OUT / "tray.step")).val()
    b = tray.BATTERY
    w, h, t = SIZE
    x, y = CENTRE
    z = tray.FLOOR + b["tape"]
    cell = cq.Solid.makeBox(w, h, t, (x-w/2, y-h/2, z))
    assert all(d <= limit for d, limit in zip(SIZE, b["max_pack"]))
    margins = [(span-d)/2 - abs(a-c) for span, d, a, c in
               zip(b["inside"], SIZE[:2], CENTRE, b["centre"])]
    assert min(margins) >= 2, margins
    assert routes.placement()["J2"][1] == -90
    frame = plate.port_frame("J2")
    # Allow for a side-entry JST-PH header and mated plug. Frame Y is down
    # from the PCB underside; frame Z follows the plug insertion axis.
    header = cq.Solid.makeBox(8.4, 7, 9.2, (-4.2, 0, -4.8)).moved(frame.location)
    plug = cq.Solid.makeBox(6, 5.8, 5, (-3, 1.2, 4.4)).moved(frame.location)
    path = lead_path(z+t/2, frame)
    profile = cq.Wire.makeCircle(WIRE_RADIUS, path.startPoint(), (0, 1, 0))
    lead = cq.Solid.sweep(profile, [], path)
    assert lead.isValid() and path.Length() + 10 <= LEAD_LENGTH
    assert abs(path.startPoint().x - b["exit_x"]) + WIRE_RADIUS < b["exit_width"]/2
    for label, part in (("pack", cell), ("J2", header), ("plug", plug), ("lead", lead)):
        assert lower.intersect(part).Volume() < 1e-6, f"tray obstructs {label}"
    # The exit runs beside the O stop and the loop passes around the 0 stop.
    lead_gap = lower.distance(lead)
    assert lead_gap >= 1, f"lead envelope to tray: {lead_gap:.3f} mm"
    # Screen against a continuous, conservative underside allowance. The
    # header itself mounts on the board and is excluded from this check.
    keepout = plate.skin(-15, layout.PLATE_TO_PCB + layout.PCB_T + b["underside_allowance"])
    assert keepout.intersect(cell, lead).Volume() < 1e-6
    assert cell.intersect(lead).Volume() < 1e-6
    gap = keepout.distance(cell)
    assert gap >= 3
    print(f"Adafruit 1578: margins X/Y {margins} mm, pack to underside allowance {gap:.2f} mm")
    print(f"Lead route {path.Length():.1f} mm of {LEAD_LENGTH} mm, {lead_gap:.2f} mm minimum tray gap; "
          "check actual free lead and slack")
    model = cq.Assembly(name="FatBee battery fit - reference only")
    for label, part, colour in [
        ("Tray", lower, tray.CASE_BLACK),
        ("Adafruit 1578 envelope", cell, (0.17, 0.67, 0.6)),
        ("Lead clearance", lead, (1, 0.64, 0.1)),
        ("J2 envelope", header, (0.94, 0.92, 0.85)),
        ("Plug envelope", plug, (0.8, 0.8, 0.75)),
    ]:
        model.add(part, name=label, color=cq.Color(*colour))
    dest = tray.OUT / "fatbee-battery-fit.step"
    model.export(str(dest))
    check = cq.importers.importStep(str(dest)).val()
    assert check.isValid() and len(check.Solids()) == 5


if __name__ == "__main__":
    main()
