"""Generate pcb/fatbee.kicad_pcb.  Run with KiCad's bundled Python (see gen/README.md)."""
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import board as geo      # noqa: E402
import design            # noqa: E402
import kicad             # noqa: E402
import layout            # noqa: E402
import routes            # noqa: E402
import sexpr             # noqa: E402
from router import BOTH, B, F, World, VIA_D, VIA_DRILL   # noqa: E402

HW = os.path.join(os.path.dirname(HERE), "pcb")


KICAD_FP = os.path.join(kicad.share(), "footprints")
OX, OY = 180.0, 100.0     # design origin on the A3 sheet
mm = pcbnew.FromMM
TITLE = f"FatBee {design.REV}"
RULE_EDGE, RULE_HOLE = 0.3, 0.2     # copper to board edge / to a hole wall


def _schematic():
    """Symbol fields by reference and pin names by library symbol, from fatbee.kicad_sch."""
    path = os.path.join(HW, "fatbee.kicad_sch")
    if not os.path.exists(path):
        raise SystemExit("run gen/build_sch.py first: the board takes fields and net names from the schematic")
    with open(path) as f:
        tree = sexpr.parse(f.read())
    names = {s[1]: {sexpr.first(p, "number")[1]: sexpr.first(p, "name")[1]
                    for u in sexpr.find(s, "symbol") for p in sexpr.find(u, "pin")}
             for s in sexpr.find(sexpr.first(tree, "lib_symbols"), "symbol")}
    fields = {}
    for s in sexpr.find(tree, "symbol"):
        props = {p[1]: p[2] for p in sexpr.find(s, "property")}
        fields[props["Reference"]] = props
    return fields, names


def P(p):
    return pcbnew.VECTOR2I(mm(OX + p[0]), mm(OY - p[1]))


def D(v):
    """KiCad point -> design coords"""
    return (pcbnew.ToMM(v.x) - OX, OY - pcbnew.ToMM(v.y))


class Builder:
    def __init__(self):
        self.brd = pcbnew.NewBoard(os.path.join(HW, "fatbee.kicad_pcb"))
        self.nets = {}
        self.fps = {}
        self.world = World()
        self.sym, self.pin_names = _schematic()
        ds = self.brd.GetDesignSettings()
        ds.SetBoardThickness(mm(layout.PCB_T))
        ds.SetCopperLayerCount(2)
        # design rules (JLCPCB 2-layer capabilities with margin); SaveBoard writes them to fatbee.kicad_pro
        ds.m_MinClearance = mm(0.15)
        ds.m_TrackMinWidth = mm(0.15)
        ds.m_ViasMinSize = mm(0.5)
        ds.m_ViasMinAnnularWidth = mm(0.13)
        ds.m_MinThroughDrill = mm(0.3)
        ds.m_HoleClearance = mm(RULE_HOLE)
        ds.m_HoleToHoleMin = mm(0.25)
        ds.m_CopperEdgeClearance = mm(RULE_EDGE)
        nc = ds.m_NetSettings.GetDefaultNetclass()
        nc.SetClearance(mm(0.15))
        nc.SetTrackWidth(mm(0.2))
        nc.SetViaDiameter(mm(VIA_D))
        nc.SetViaDrill(mm(VIA_DRILL))

    # ------------------------------------------------------------ parts
    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.brd, design.pcb_net(name))
            self.brd.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def code(self, name):
        return self.net(name).GetNetCode()

    def add(self, ref, pos, orient, bottom=True):
        part = design.PARTS[ref]
        lib, name = part["footprint"].split(":")
        path = os.path.join(HW, "fatbee.pretty") if lib == "fatbee" else os.path.join(KICAD_FP, lib + ".pretty")
        fp = pcbnew.FootprintLoad(path, name)
        assert fp is not None, part["footprint"]
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(part["value"])
        # fields before the flip so their text is mirrored with the rest
        for name in ("Datasheet", "Description") + (("LCSC",) if part["lcsc"] else ()):
            fp.SetField(name, self.sym[ref][name])
            fld = fp.GetField(name)
            fld.SetVisible(False)
            fld.SetLayer(pcbnew.F_Fab)
        self.brd.Add(fp)
        fp.SetPosition(P(pos))
        if bottom:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees((orient + 180) % 360 - 180)
        fp.SetPath(pcbnew.KIID_PATH("/" + design.sym_uuid(ref)))
        fp.SetSheetname("/")
        fp.SetSheetfile("fatbee.kicad_sch")
        if part["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromPosFiles(True)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            num = pad.GetNumber()
            n = part["pins"].get(num)
            if num in part["pins"] and not n:
                # KiCad gives every no-connect pin its own net
                pin = self.pin_names[part["symbol"]][num]
                n = f"unconnected-({ref}-{pin}-Pad{num})" if pin not in ("", "~") else f"unconnected-({ref}-Pad{num})"
            if n:
                pad.SetNet(self.net(n))
        self.fps[ref] = fp
        return fp

    def pad(self, ref, num, nth=0):
        """Design position of a pad (nth pad carrying that number)."""
        pads = [p for p in self.fps[ref].Pads() if p.GetNumber() == str(num)]
        return D(pads[nth].GetPosition())

    def register(self, fp):
        """Feed a footprint's pads to the router world."""
        w = self.world
        for pad in fp.Pads():
            pos = D(pad.GetPosition())
            net = pad.GetNetCode() if pad.GetNetCode() > 0 else 0
            attr = pad.GetAttribute()
            if attr in (pcbnew.PAD_ATTRIB_NPTH, pcbnew.PAD_ATTRIB_PTH):
                lset = BOTH
            else:
                lset = (B,) if pad.IsOnLayer(pcbnew.B_Cu) else (F,)
            layer = pcbnew.B_Cu if B in lset else pcbnew.F_Cu
            sz = pad.GetSize(layer)
            sx = pcbnew.ToMM(sz.x)
            if attr == pcbnew.PAD_ATTRIB_NPTH:
                dr = pad.GetDrillSize()
                # +0.05 so tracks keep 0.25 from bare holes
                w.circle(BOTH, 0, pos, max(pcbnew.ToMM(dr.x), pcbnew.ToMM(dr.y)) / 2 + 0.05)
                continue
            pasted = pad.IsOnLayer(pcbnew.B_Paste) or pad.IsOnLayer(pcbnew.F_Paste)
            if pad.GetShape(layer) == pcbnew.PAD_SHAPE_CIRCLE and not pasted:
                w.circle(lset, net, pos, sx / 2)
                continue
            ps = pcbnew.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(ps, layer, 0, mm(0.01), pcbnew.ERROR_OUTSIDE)
            ch = ps.Outline(0)
            points = [D(ch.CPoint(i)) for i in range(ch.PointCount())]
            w.poly(lset, net, points)
            # Same-net tracks may enter a paste pad, but an unfilled drill in
            # the aperture (e.g. the VBUS handoff at C7) can wick solder.
            if pasted:
                w.novia(points)

    # ------------------------------------------------------------ outline
    def outline(self):
        err = mm(0.005)
        S = pcbnew.SHAPE_POLY_SET
        total = S()

        def poly(pts):
            s = S()
            s.NewOutline()
            for p in pts:
                s.Append(P(p))
            return s

        for pts in geo.body():
            total.BooleanAdd(poly(pts))
        slots, polys = geo.cuts()
        cut = S()
        for line in slots:
            for a, b in zip(line, line[1:]):
                cut.BooleanAdd(poly(stadium(a, b, geo.SLOT / 2)))
        for pts in polys:
            cut.BooleanAdd(poly(pts))
        total.BooleanSubtract(cut)
        # round every convex corner (r = 0.5)
        total.Deflate(mm(0.5), pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, err)
        total.Inflate(mm(0.5), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, err)
        total.Simplify()
        assert total.OutlineCount() == 1, total.OutlineCount()
        loops = []
        chains = [total.Outline(0)] + [total.Hole(0, i) for i in range(total.HoleCount(0))]
        for ch in chains:
            pts = [ch.CPoint(i) for i in range(ch.PointCount())]
            sh = pcbnew.PCB_SHAPE(self.brd)
            sh.SetShape(pcbnew.SHAPE_T_POLY)
            sh.SetPolyPoints(pts)
            sh.SetLayer(pcbnew.Edge_Cuts)
            sh.SetWidth(mm(0.1))
            sh.SetFilled(False)
            self.brd.Add(sh)
            loops.append([D(p) for p in pts])
        self.loops = loops
        self.area = total
        return loops

    # ------------------------------------------------------------ copper
    def emit_copper(self):
        for (layer, net, a, b, w) in self.world.tracks:
            t = pcbnew.PCB_TRACK(self.brd)
            t.SetStart(P(a))
            t.SetEnd(P(b))
            t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu if layer == F else pcbnew.B_Cu)
            t.SetNetCode(net)
            self.brd.Add(t)
        for (net, p) in self.world.vias:
            v = pcbnew.PCB_VIA(self.brd)
            v.SetPosition(P(p))
            v.SetWidth(pcbnew.F_Cu, mm(VIA_D))
            v.SetDrill(mm(VIA_DRILL))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNetCode(net)
            self.brd.Add(v)

    def text(self, s, pos, layer, size=1.0, ang=0.0, mirror=False):
        t = pcbnew.PCB_TEXT(self.brd)
        t.SetText(s)
        t.SetPosition(P(pos))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetTextAngleDegrees(ang)
        t.SetMirrored(mirror)
        self.brd.Add(t)
        return t


def stadium(a, b, r, n=32):
    """Outline of a slot with round ends (arcs drawn outside the true circle)."""
    th = math.atan2(b[1] - a[1], b[0] - a[0])
    ro = r / math.cos(math.pi / (2 * n))
    pts = []
    for c, t0 in ((b, th - math.pi / 2), (a, th + math.pi / 2)):
        for i in range(n + 1):
            t = t0 + math.pi * i / n
            pts.append((c[0] + (r if i in (0, n) else ro) * math.cos(t), c[1] + (r if i in (0, n) else ro) * math.sin(t)))
    return pts


def place_all(b):
    # --- matrix
    for k in design.KEYS:
        # The socket footprint is drawn from underneath. Use the same conversion for every seat.
        b.add(f"SW{k.ref}", (k.x, k.v), k.rot + 180)
        diode = routes.diode(k)
        b.add(f"D{k.ref}", k.pt(*diode), k.rot)
        exp = {"1": k.pt(-5, -3.75), "2": k.pt(0, -5.95)}
        for pad in b.fps[f"SW{k.ref}"].Pads():
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                assert math.dist(D(pad.GetPosition()), exp[pad.GetNumber()]) < 1e-3, k
        assert math.dist(b.pad(f"D{k.ref}", 2), k.pt(diode[0] + 1.65, diode[1])) < 1e-3
    # --- everything else: ref -> (design position, orientation)
    for ref, (pos, ang) in routes.placement().items():
        b.add(ref, pos, ang)
    # Check the actual flipped land pattern, including both staggered inner rows.
    ux, uy = routes.RADIO
    assert sorted(int(p.GetNumber()) for p in b.fps["U1"].Pads()) == sorted(design.MODULE_PADS)
    for n, x, y in ((1, -5.03, 6.25), (11, 8.75, 4.44), (12, 6.90, 3.81),
                    (25, 8.75, -4.45), (26, 6.40, -6.25), (28, 4.495, -4.40),
                    (42, -4.395, -4.40), (43, -5.03, -6.25)):
        assert math.dist(b.pad("U1", n), routes.M(ux+x, uy+y)) < 1e-3, n
    # --- mounting holes (board only)
    path = os.path.join(HW, "fatbee.pretty")
    for ref, pos in geo.DRILLED_SUPPORTS.items():
        boss = ref in geo.BOSS_HOLES
        name = "Boss_Clearance_4.1mm" if boss else "MountingHole_M2"
        fp = pcbnew.FootprintLoad(path, name)
        fp.SetFPID(pcbnew.LIB_ID("fatbee", name))
        fp.SetReference(ref)
        fp.SetValue("Boss" if boss else "Support pin")
        b.brd.Add(fp)
        fp.SetPosition(P(pos))
        fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        b.fps[ref] = fp
    for fp in b.fps.values():
        b.register(fp)


def decorate(b):
    """Silkscreen: key legends on top, connector / switch markings on the back."""
    for ref, fp in b.fps.items():
        # Crowded nonpolar outlines clip pads at JLC's 0.15 mm stroke/clearance;
        # the USB outline hangs over the edge. Keep polarity and pin-one marks.
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                continue
            # The PCM12 lever overhangs the rear edge. Keep the body and
            # pin-one legend, but show the lever only on the assembly drawing.
            overhang = ref == "SW71" and any(
                y > geo.rear(x) for x, y in (D(g.GetStart()), D(g.GetEnd())))
            if overhang or ref in ("J1", "Y1") or ref[0] in "RCLF":
                fp.Remove(g)
            elif g.GetWidth() < mm(0.15):
                g.SetWidth(mm(0.15))
    for k in design.KEYS:
        b.text(k.name, k.pt(0, 3.3), pcbnew.F_SilkS, 1.0, k.rot)
        # The custom socket has no visible reference in the assembly drawing.
        b.text(f"SW{k.ref}", k.pt(0, 3.3), pcbnew.B_Fab, 1.0, k.rot, mirror=True)
    jx, jv = routes.SERVICE["J3"]
    for label, x, v in (("IO", -1.65, 3.2), ("CLK", -1.65, -3.2), ("GND", 1.65, 3.2), ("VDD", 1.65, -3.2)):
        b.text(label, (jx + x, jv + v), pcbnew.F_SilkS, 1.0)
    sx, sv = routes.SERVICE["SW70"]
    bx, bv = routes.BATTERY
    title = (39.0, 50.0)
    back = (("RST", (sx, sv - 2.4), 1.0),
            ("ON", (routes.POWER_X - 5.4, routes.POWER[1] - 0.35), 1.0),
            ("OFF", (routes.POWER_X + 5.6, routes.POWER[1] + 0.35), 1.0),
            ("+", (bx - 5.55, bv + 1.1), 1.3), (TITLE, (39, 44.1), 1.15))
    for label, pos, size in back:
        b.text(label, pos, pcbnew.B_SilkS, size, mirror=True)
    b.text(TITLE, title, pcbnew.F_SilkS, 1.5)


def under_part(b):
    """Test for 'point lies under a part or a screw head' (hot-swap sockets do not count)."""
    boxes = []
    for ref, fp in b.fps.items():
        if ref.startswith("SW") and ref not in ("SW70", "SW71"):
            continue
        for layer in (pcbnew.B_CrtYd, pcbnew.F_CrtYd):
            cy = fp.GetCourtyard(layer)
            if cy.OutlineCount():
                bb = cy.BBox()
                bb.Inflate(mm(0.4))
                boxes.append(bb)
    return lambda p: any(bb.Contains(P(p)) for bb in boxes)


def add_zones(b):
    """GND pour on both layers, kept off the flexures and away from the antenna."""
    brd = b.brd
    both = pcbnew.LSET()
    both.AddLayer(pcbnew.F_Cu)
    both.AddLayer(pcbnew.B_Cu)

    def zone(pts):
        z = pcbnew.ZONE(brd)
        o = z.Outline()
        o.NewOutline()
        for p in pts:
            o.Append(P(p))
        brd.Add(z)
        return z

    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = zone([(-150, -60), (150, -60), (150, 66), (-150, 66)])
        z.SetLayer(layer)
        z.SetNetCode(b.code("GND"))
        z.SetZoneName("GND")
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.25))
        z.SetThermalReliefSpokeWidth(mm(0.3))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    for name, pts, novia in routes.keepouts():
        z = zone(pts)
        z.SetIsRuleArea(True)
        z.SetLayerSet(both)
        z.SetZoneName(name)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowVias(novia)
        z.SetDoNotAllowTracks(name == "antenna")
        z.SetDoNotAllowPads(name == "antenna")
        z.SetDoNotAllowFootprints(False)


def fill(b, brd):
    """Fill the pours, then drop stitching vias that ended up on a cut-off piece of copper."""
    filler = pcbnew.ZONE_FILLER(brd)
    gnd = b.code("GND")
    stitch = set(b.ctx.stitch)
    pours = {z.GetLayer(): z for z in brd.Zones() if not z.GetIsRuleArea()}
    vias = {}
    for t in brd.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            q = D(t.GetPosition())
            near = min(stitch, key=lambda p: math.dist(p, q))
            if math.dist(near, q) < 0.01:
                vias[near] = t
    side = {pcbnew.F_Cu: F, pcbnew.B_Cu: B}
    for _ in range(4):
        filler.Fill(brd.Zones())
        polys = {l: z.GetFilledPolysList(l) for l, z in pours.items()}
        boxes = {l: [ps.Outline(i).BBox() for i in range(ps.OutlineCount())] for l, ps in polys.items()}

        def island(l, p):
            v = P(p)
            for i, bb in enumerate(boxes[l]):
                if bb.Contains(v) and polys[l].Contains(v, i):
                    return i
            return None

        # copper that touches routed GND is connected for certain; grow from there through the stitching vias
        main = {l: set() for l in pours}
        for l in pours:
            for (layer, net, p0, p1, w) in b.world.tracks:
                if net == gnd and layer == side[l]:
                    main[l].add(island(l, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)))
            for (net, p) in b.world.vias:
                if net == gnd and p not in b.ctx.stitch:
                    main[l].add(island(l, p))
        isl = {p: (island(pcbnew.F_Cu, p), island(pcbnew.B_Cu, p)) for p in stitch}
        grew = True
        while grew:
            grew = False
            for p, (i, j) in isl.items():
                a, bb = i in main[pcbnew.F_Cu], j in main[pcbnew.B_Cu]
                if i is not None and j is not None and a != bb:
                    main[pcbnew.F_Cu].add(i)
                    main[pcbnew.B_Cu].add(j)
                    grew = True
        dead = [p for p, (i, j) in isl.items()
                if i is None or j is None or i not in main[pcbnew.F_Cu] or j not in main[pcbnew.B_Cu]]
        if not dead:
            break
        for p in dead:
            brd.Remove(vias.pop(p))
            stitch.discard(p)
    else:
        raise SystemExit("stitching did not settle")
    print("stitching vias kept:", len(stitch))


def save(brd, edge=RULE_EDGE, hole=RULE_HOLE):
    out = os.path.join(HW, "fatbee.kicad_pcb")
    ds = brd.GetDesignSettings()
    ds.m_CopperEdgeClearance, ds.m_HoleClearance = mm(edge), mm(hole)
    pcbnew.SaveBoard(out, brd)
    # page size is not reachable from the Python API
    txt = open(out).read().replace('(paper "A4")', '(paper "A3")', 1)
    open(out, "w").write(txt)
    # SaveBoard also writes the project file; the generator, not the library, defines the footprints here
    # (silkscreen stripped from the small parts), so the library comparison is switched off
    pro = out.replace(".kicad_pcb", ".kicad_pro")
    cfg = json.load(open(pro))
    settings = cfg["board"]["design_settings"]
    settings.setdefault("rule_severities", {})["lib_footprint_mismatch"] = "ignore"
    settings["rules"].update(min_text_height=1.0, min_text_thickness=0.15, min_silk_clearance=0.15)
    json.dump(cfg, open(pro, "w"), indent=2, sort_keys=True)
    return out


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    b = Builder()
    loops = b.outline()
    place_all(b)
    if stage != "place":
        routes.route_all(b, loops, stage, under_part(b))
        if b.ctx.fail:
            raise SystemExit("routing did not complete")
    b.emit_copper()
    decorate(b)
    if stage == "all":
        add_zones(b)
        # Only a board loaded from disk has its design rules wired into the zone filler. Fill 0.05 inside
        # the rules: the polygon approximation of round edges would otherwise dip under them.
        brd = pcbnew.LoadBoard(save(b.brd, RULE_EDGE + 0.05, RULE_HOLE + 0.05))
        fill(b, brd)
        save(brd)
    else:
        save(b.brd)
    print("saved", len(b.world.tracks), "tracks", len(b.world.vias), "vias")


if __name__ == "__main__":
    main()
