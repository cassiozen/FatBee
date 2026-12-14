# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["cadquery==2.6.1"]
# ///
"""Check the plate against koktoh's Choc 2u assembly (see 3d_print/README.md)."""
import argparse
import json
from pathlib import Path

import cadquery as cq

import layout

PLATE = layout.PRINT_DIR / "faceplate"
TOP = 2.2  # plate top above z=0 in the reference STEP, not the FatBee PCB datum


def check(model):
    assembly = cq.importers.importStep(str(model)).val().rotate((0, 0, 0), (0, 0, 1), 180)
    housings, stems = [], []
    for part in assembly.Solids():
        bounds = part.BoundingBox()
        if bounds.xlen > 20:
            wire = part
            assert abs(bounds.ymax - 7.75) < 0.001 and abs(bounds.zmax - 5.172) < 0.001
        elif bounds.zmin < 0:
            housings.append(part)
        else:
            stems.append(part)
    assert len(assembly.Solids()) == 5 and len(housings) == len(stems) == 2

    plate = cq.importers.importStep(str(PLATE.with_suffix(".step"))).val()
    seats = {s["name"]: s for s in json.loads(PLATE.with_suffix(".json").read_text())["openings"]}
    # The PCB comparison is local to each switch, not a simulation of the folded assembly.
    board = cq.importers.importStep(str(layout.FAB_DIR / "fatbee-flat.step")).val()
    core = max(board.Solids(), key=lambda s: s.Volume())
    window = cq.Workplane("XY").box(38, 22, 12).val()
    for key in layout.load_keys():
        if key.name not in ("LSPC", "RSPC"):
            continue
        f = seats[key.name]
        frame = cq.Plane(f["centre"], f["x_axis"], f["normal"])
        seat = plate.moved(frame.location.inverse).translate((0, 0, TOP)).intersect(window)
        assert seat.Volume() > 100
        for body in housings:
            assert body.intersect(seat).Volume() < 1e-6, f"{key.name} housing interference"
            assert body.distance(seat) < 1e-5, f"{key.name} flange not seated"
        # Sample components independently. No claim about wire/stem coupling or clip deflection.
        stem_gap = min(seat.distance(s.translate((0, 0, -i / 4)))
                       for s in stems for i in range(13))
        wire_gap = min(seat.distance(wire.rotate((0, 7.25, 0.5), (1, 7.25, 0.5), a))
                       for a in range(31))
        assert min(stem_gap, wire_gap) > 0.01, (key.name, stem_gap, wire_gap)
        print(f"{key.name}: housings seated; min sampled gap to plate: "
              f"stem {stem_gap:.3f}, wire {wire_gap:.3f} mm")

        # KiCad sheet origin (180, 100), Y inverted in STEP. Align core top to the
        # local board datum, then inspect remaining material under the moving parts.
        shift = (-180 - key.x, 100 - key.v, TOP - layout.PLATE_TO_PCB - core.BoundingBox().zmax)
        pcb = core.translate(shift).rotate((0, 0, 0), (0, 0, 1), -key.rot).intersect(window)
        assert pcb.Volume() > 50
        for kind, parts in (("housings", housings),
                            ("stems", [s.translate((0, 0, -i/4)) for i in range(13) for s in stems])):
            gap = min(p.distance(pcb) for p in parts)
            print(f"{key.name}: local PCB core vs {kind}: {gap:.3f} mm min sampled gap")
            assert gap > 0.05, f"{key.name}: insufficient PCB clearance for {kind}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="stabilizer/choc/step/stabilizer_2u.step")
    check(parser.parse_args().model)
