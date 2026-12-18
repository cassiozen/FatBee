"""Export manufacturing files to pcb/fab/ (JLCPCB naming).  Plain Python 3 plus kicad-cli."""
import collections
import csv
import itertools
import math
import os
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design            # noqa: E402
import kicad             # noqa: E402
import layout            # noqa: E402

HW = os.path.join(os.path.dirname(HERE), "pcb")
PCB, SCH = os.path.join(HW, "fatbee.kicad_pcb"), os.path.join(HW, "fatbee.kicad_sch")
OUT = os.path.join(HW, "fab")
OX, OY = 180.0, 100.0                      # design origin on the sheet, as in build_pcb.py
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
SOCKET = (-2.5, -4.85)                     # hot-swap socket body centre, key-local; the footprint origin is the switch
BOM_FIELDS = ["Comment", "Designator", "Footprint", "LCSC Part #"]
CPL_FIELDS = ["Designator", "Mid X", "Mid Y", "Rotation", "Layer"]
UPLOAD = ("gerbers.zip", "bom.csv", "cpl.csv")
# Use exact orderable part numbers where schematic values are generic.
COMMENTS = {
    "C5118826": "Raytac MDBT50Q-1MV2 nRF52840 chip antenna",
    "C165948": "HRO TYPE-C-31-M-12 USB-C receptacle",
    "C295747": "JST S2B-PH-SM4-TB(LF)(SN) 2-pin right-angle connector",
    "C14879": "Microchip MCP73831T-2ATI/OT 4.2V",
    "C99010": "Epson Q13FC13500003 FC-135 32.768kHz CL 9pF",
}


def run(*args):
    r = subprocess.run([kicad.cli()] + list(args), capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"kicad-cli {' '.join(args[:3])} failed:\n{r.stdout}{r.stderr}")


def natural(ref):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2)))


def gerbers():
    with tempfile.TemporaryDirectory() as d:
        run("pcb", "export", "gerbers", "-o", d + os.sep, "--layers", LAYERS, "--no-x2", "--no-netlist",
            "--subtract-soldermask", PCB)
        run("pcb", "export", "drill", "-o", d + os.sep, "--format", "excellon", "--drill-origin", "absolute",
            "--excellon-units", "mm", "--excellon-oval-format", "alternate", "--excellon-separate-th", PCB)
        files = sorted(f for f in os.listdir(d) if not f.endswith(".gbrjob"))
        with zipfile.ZipFile(os.path.join(OUT, UPLOAD[0]), "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                z.write(os.path.join(d, f), f)
    return files


def bom():
    groups = collections.OrderedDict()
    for ref, p in design.PARTS.items():
        if not p["dnp"]:
            code = p["lcsc"]
            comment = COMMENTS.get(code, p["desc"] or p["value"])
            groups.setdefault((comment, p["footprint"].split(":")[1], code), []).append(ref)
    with open(os.path.join(OUT, UPLOAD[1]), "w", encoding="ascii", newline="") as f:
        w = csv.writer(f)
        w.writerow(BOM_FIELDS)
        for (comment, fp, lcsc), refs in groups.items():
            refs.sort(key=natural)
            for i in range(0, len(refs), 200):
                w.writerow([comment, ",".join(refs[i:i+200]), fp, lcsc])


def cpl():
    tmp = os.path.join(OUT, "pos.tmp.csv")
    run("pcb", "export", "pos", "-o", tmp, "--format", "csv", "--units", "mm", "--side", "both", "--exclude-dnp", PCB)
    keys = {f"SW{k.ref}": k for k in design.KEYS}
    rows = []
    with open(tmp, newline="") as f:
        for r in csv.DictReader(f):
            ref = r["Ref"]
            if ref not in design.PARTS or design.PARTS[ref]["dnp"]:
                continue
            assert r["Side"].lower() == "bottom", ref
            x, y = float(r["PosX"]), float(r["PosY"])
            if ref in keys:
                k = keys[ref]
                assert abs(x - (OX + k.x)) < 1e-3 and abs(y - (k.v - OY)) < 1e-3, (ref, x, y)
                assert abs((float(r["Rot"]) - k.rot) % 360 - 180) < 0.01, f"{ref}: socket reversed"
                sx, sv = k.pt(*SOCKET)
                x, y = OX + sx, sv - OY
            elif ref == "SW71":
                # PCM12 B.Fab case extends from -1.60 to +1.00 in KiCad Y.
                # Centre the nozzle on the case, excluding the moving lever.
                assert r["Package"] == "SW_SPDT_PCM12"
                dx, dy = layout.rot((0, 0.30), float(r["Rot"]))
                x, y = x + dx, y + dy
            # Preserve KiCad's common absolute Gerber coordinates on both sides.
            rotation = float(r["Rot"]) % 360
            rows.append([ref, f"{x:.4f}", f"{y:.4f}", f"{rotation:.6f}", "Bottom"])
    os.remove(tmp)
    rows.sort(key=lambda r: natural(r[0]))
    with open(os.path.join(OUT, UPLOAD[2]), "w", encoding="ascii", newline="") as f:
        w = csv.writer(f)
        w.writerow(CPL_FIELDS)
        w.writerows(rows)


def check_upload():
    """Validate the actual files JLC will parse, not just the input parts list."""
    with zipfile.ZipFile(os.path.join(OUT, UPLOAD[0])) as z:
        assert z.testzip() is None
        layers = ("F_Cu.gtl", "B_Cu.gbl", "F_Mask.gts", "B_Mask.gbs",
                  "F_Silkscreen.gto", "B_Silkscreen.gbo", "F_Paste.gtp", "B_Paste.gbp",
                  "Edge_Cuts.gm1", "PTH.drl", "NPTH.drl")
        assert sorted(z.namelist()) == sorted("fatbee-" + s for s in layers)
        assert b"D03*" in z.read("fatbee-B_Paste.gbp") and b"D03*" not in z.read("fatbee-F_Paste.gtp")
    expected = {ref: p for ref, p in design.PARTS.items() if not p["dnp"]}
    parts, points = {}, {}
    with open(os.path.join(OUT, UPLOAD[1]), encoding="ascii", newline="") as f:
        rows = csv.reader(f)
        assert next(rows) == BOM_FIELDS
        for comment, refs, fp, code in rows:
            assert comment and re.fullmatch(r"C[1-9]\d*", code), refs
            assert len(refs.split(",")) <= 200
            for ref in refs.split(","):
                assert ref not in parts and expected[ref]["lcsc"] == code, ref
                assert expected[ref]["footprint"].split(":")[1] == fp, ref
                parts[ref] = code
    with open(os.path.join(OUT, UPLOAD[2]), encoding="ascii", newline="") as f:
        rows = csv.reader(f)
        assert next(rows) == CPL_FIELDS
        for ref, x, y, angle, side in rows:
            assert ref not in points and side == "Bottom" and 0 <= float(angle) < 360, ref
            points[ref] = float(x), float(y)
            assert all(map(math.isfinite, points[ref])), ref
    assert parts.keys() == points.keys() == expected.keys()
    nearest = min(math.dist(a, b) for a, b in itertools.combinations(points.values(), 2))
    assert nearest >= 0.2, nearest
    print(f"JLCPCB: {len(set(parts.values()))} part numbers, {len(parts)} bottom placements, "
          f"minimum centroid separation {nearest:.3f} mm")


def mechanical():
    run("pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet",
        "--mirror", "--sketch-pads-on-fab-layers", "--hide-DNP-footprints-on-fab-layers",
        "--layers", "B.Fab,Edge.Cuts", "-o", os.path.join(OUT, "fatbee-assembly-bottom.svg"), PCB)
    run("pcb", "export", "step", "-o", os.path.join(OUT, "fatbee-flat.step"), "--subst-models", "--no-dnp", "-f", PCB)
    run("pcb", "export", "dxf", "-o", os.path.join(OUT, "fatbee-flat.dxf"), "--layers", "Edge.Cuts,B.CrtYd,B.Fab,F.Fab",
        "--mode-single", "--output-units", "mm", "--exclude-refdes", "--exclude-value", PCB)
    run("sch", "export", "pdf", "-o", os.path.join(OUT, "schematic.pdf"), SCH)
    images = layout.ROOT / "images"
    images.mkdir(exist_ok=True)
    run("pcb", "render", "-o", str(images / "pcb-bottom.png"), "--side", "bottom", "--width", "2400",
        "--height", "1100", "--zoom", "1.85", "--background", "opaque", PCB)
    run("pcb", "render", "-o", str(images / "pcb-nameplate.png"), "--side", "bottom", "--width", "1600",
        "--height", "452", "--zoom", "13.15", "--pivot", "0,4.35,0", "--background", "opaque", PCB)


def main():
    os.makedirs(OUT, exist_ok=True)
    print("gerbers:", ", ".join(gerbers()))
    bom()
    cpl()
    check_upload()
    mechanical()
    print("Fabrication files:", OUT)


if __name__ == "__main__":
    main()
