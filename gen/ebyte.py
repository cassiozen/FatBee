"""Project libraries for EBYTE E73-2G4M08S1C (C356849), user manual §3.

Run with Python after changing this land pattern or the pin names in design.py.
The drawing's bottom view is mirrored for the PCB and rotated antenna-up.
"""
from pathlib import Path

import design

PCB = Path(__file__).resolve().parents[1] / "pcb"
NAME = design.PARTS["U1"]["value"]
MANUAL = "https://jlcpcb.com/api/file/downloadByFileSystemAccessId/8612736116701077504"


def lands():
    # Origin at body centre. Extend the 1 mm castellations 0.50 mm beyond
    # the body for a solder fillet. Hidden lands match the 0.80 mm squares.
    for i in range(10):
        yield 1+i, -6.25, -5.03+1.27*i, 1.5, 0.8
    for i in range(8):
        yield 11+2*i, -4.44+1.27*i, 8.75, 0.8, 1.5
    for i in range(7):
        yield 12+2*i, -3.81+1.27*i, 6.90, 0.8, 0.8
    for i in range(10):
        yield (26 if not i else 25+2*i), 6.25, 6.40-1.27*i, 1.5, 0.8
    for i in range(8):
        yield 28+2*i, 4.40, 4.495-1.27*i, 0.8, 0.8


def footprint():
    pads = [f'\t(pad "{n}" smd rect (at {x:g} {y:g}) (size {w:g} {h:g}) (layers "F.Cu" "F.Mask" "F.Paste"))'
            for n, x, y, w, h in sorted(lands())]
    return f'''(footprint "{NAME}"
	(version 20240108)
	(generator "fatbee")
	(layer "F.Cu")
	(descr "EBYTE {NAME}, 13 x 18 x 3 mm, ceramic antenna at -Y; {MANUAL}")
	(property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
	(property "Value" "{NAME}" (at 0 2 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
	(attr smd)
	(fp_poly (pts (xy -6.75 -9.25) (xy 6.75 -9.25) (xy 6.75 -5.75) (xy 7.25 -5.75)
		(xy 7.25 9.75) (xy -7.25 9.75) (xy -7.25 -5.75) (xy -6.75 -5.75))
		(stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
	(fp_rect (start -6.5 -9) (end 6.5 9) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
	(fp_rect (start -4.2 -8.5) (end 4.2 -6.9) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
	(fp_line (start -6.5 -8.9) (end 6.5 -8.9) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))
	(fp_circle (center -6.4 -6.1) (end -6.15 -6.1) (stroke (width 0.15) (type solid)) (fill solid) (layer "F.SilkS"))
''' + "\n".join(pads) + "\n)\n"


def symbol():
    fields = []
    for i, (key, val) in enumerate((("Reference", "U"), ("Value", NAME), ("Footprint", f"fatbee:{NAME}"),
                                    ("Datasheet", MANUAL), ("Description", design.PARTS["U1"]["desc"]))):
        fields.append(f'\t\t(property "{key}" "{val}" (at 0 {31.75-i*2.54:g} 0)'
                      f' (effects (font (size 1.27 1.27)){" hide" if i > 1 else ""}))')
    pins = []
    for n, name in design.MODULE_PADS.items():
        x, y, a = (-17.78, 11-n, 0) if n <= 22 else (17.78, n-33, 180)
        kind = {5: "power_in", 19: "power_in", 21: "power_in", 23: "power_in", 24: "power_in",
                25: "passive", 27: "power_in", 39: "input"}.get(n, "bidirectional")
        pins.append(f'\t\t\t(pin {kind} line (at {x} {2.54*y:g} {a}) (length 2.54)'
                    f' (name "{name}" (effects (font (size 1.27 1.27))))'
                    f' (number "{n}" (effects (font (size 1.27 1.27)))))')
    return f'''(kicad_symbol_lib (version 20231120) (generator "fatbee")
	(symbol "{NAME}"
		(in_bom yes) (on_board yes)
''' + "\n".join(fields) + f'''
		(symbol "{NAME}_0_1"
			(rectangle (start -15.24 27.94) (end 15.24 -30.48)
				(stroke (width 0.254) (type default)) (fill (type background))))
		(symbol "{NAME}_1_1"
''' + "\n".join(pins) + "\n\t\t)\n\t)\n)\n"


if __name__ == "__main__":
    assert sorted(p[0] for p in lands()) == sorted(design.MODULE_PADS)
    (PCB / "fatbee.pretty" / f"{NAME}.kicad_mod").write_text(footprint())
    (PCB / "fatbee.kicad_sym").write_text(symbol())
