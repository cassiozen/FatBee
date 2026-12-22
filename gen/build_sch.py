"""Generate pcb/fatbee.kicad_sch from design.py.  Plain Python 3 plus KiCad's symbol libraries."""
import collections
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design                                # noqa: E402
import kicad                                 # noqa: E402
import sexpr                                 # noqa: E402
from sexpr import Sym as S, find, first      # noqa: E402

HW = os.path.join(os.path.dirname(HERE), "pcb")
G = 1.27                                     # every position below is in units of this grid
ROOT = str(uuid.uuid5(design.NS, "sheet:root"))
FONT = [S("font"), [S("size"), 1.27, 1.27]]
STROKE = [S("stroke"), [S("width"), 0], [S("type"), S("default")]]
# symbol rotation (CCW, library y-up): rx = a*px + b*py, ry = c*px + d*py
ROT = {0: (1, 0, 0, 1), 90: (0, -1, 1, 0), 180: (-1, 0, 0, -1), 270: (0, 1, -1, 0)}
INWARD = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}
LEFT, RIGHT, UP, DOWN = (-1, 0), (1, 0), (0, -1), (0, 1)
LABEL = {RIGHT: (0, "left"), LEFT: (180, "right"), UP: (90, "left"), DOWN: (270, "right")}
POWER = ("GND", "VBUS", "VDD")               # nets with a symbol in KiCad's power library


def mm(v):
    return round(v * G, 4)


def yn(b):
    return S("yes" if b else "no")


def _grid(v):
    u = float(v) / G
    assert abs(u - round(u)) < 1e-6, v
    return int(round(u))


_LIBS = {}


def _lib(name):
    if name not in _LIBS:
        folder = HW if name == "fatbee" else os.path.join(kicad.share(), "symbols")
        with open(os.path.join(folder, name + ".kicad_sym")) as f:
            _LIBS[name] = {s[1]: s for s in find(sexpr.parse(f.read()), "symbol")}
    return _LIBS[name]


def _flatten(child, parent):
    """Derived symbol the way KiCad embeds it: the parent's body under the child's name and fields."""
    own = collections.OrderedDict((p[1], p) for p in find(child, "property"))
    out = [child[0], child[1]]
    for it in parent[2:]:
        if isinstance(it, list) and it[0] == "property":
            out.append(own.pop(it[1], it))
        elif isinstance(it, list) and it[0] == "symbol":
            out += list(own.values())
            own.clear()
            out.append([it[0], child[1] + it[1][len(parent[1]):]] + it[2:])
        else:
            out.append(it)
    return out


class LibSym:
    def __init__(self, lib_id):
        lib, name = lib_id.split(":")
        node = _lib(lib)[name]
        ext = first(node, "extends")
        if ext:
            node = _flatten(node, _lib(lib)[ext[1]])
        self.node = [node[0], lib_id] + node[2:]
        self.props = {p[1]: p for p in find(node, "property")}
        self.pins = []
        for unit in find(node, "symbol"):
            for p in find(unit, "pin"):
                at = first(p, "at")
                self.pins.append((first(p, "number")[1], _grid(at[1]), _grid(at[2]), int(at[3])))


class Placed:
    def __init__(self, ref):
        self.ref = ref
        self.pin = {}                        # number -> (x, y, dx, dy); (dx, dy) points away from the body

    def at(self, num):
        return self.pin[str(num)][:2]


class Sch:
    def __init__(self):
        self.libs = collections.OrderedDict()
        self.items = []
        self.segs = []
        self.ends = collections.Counter()
        self.pinpts = collections.defaultdict(list)
        self.marks = set()                   # label and no-connect positions
        self.count = collections.Counter()

    def uid(self, kind):
        self.count[kind] += 1
        return str(uuid.uuid5(design.NS, f"sch:{kind}:{self.count[kind]}"))

    # ------------------------------------------------------------ primitives
    def place(self, ref, lib_id, x, y, angle=0, value="", footprint="", fields=(), ref_at=None, val_at=None,
              show_value=True, dnp=False, bom=True, uid=None):
        """ref_at / val_at: (x, y[, justify]) for horizontal text, else the library's own field position."""
        lib = self.libs.get(lib_id)
        if lib is None:
            lib = self.libs[lib_id] = LibSym(lib_id)
        a, b, c, d = ROT[angle]

        def prop(name, val, at=None, hide=None):
            src = lib.props.get(name)
            just = None
            if at is not None:
                # KiCad stores a field's angle relative to its symbol
                px, py, ang = mm(at[0]), mm(at[1]), (90 if angle in (90, 270) else 0)
                just = at[2] if len(at) > 2 else None
            elif src is not None:
                q = first(src, "at")
                lx, ly = float(q[1]), float(q[2])
                px, py, ang = round(mm(x) + a * lx + b * ly, 4), round(mm(y) - (c * lx + d * ly), 4), int(q[3])
                j = first(first(src, "effects"), "justify")
                just = str(j[1]) if j else None
            else:
                px, py, ang = mm(x), mm(y), 0
            if hide is None:
                hide = src is None or first(src, "hide") is not None
            node = [S("property"), name, val, [S("at"), px, py, ang]]
            if hide:
                node.append([S("hide"), S("yes")])
            eff = [S("effects"), FONT] + ([[S("justify"), S(just)]] if just else [])
            return node + [[S("show_name"), S("no")], [S("do_not_autoplace"), S("no")], eff]

        node = [S("symbol"), [S("lib_id"), lib_id], [S("at"), mm(x), mm(y), angle], [S("unit"), 1],
                [S("body_style"), 1], [S("exclude_from_sim"), S("no")], [S("in_bom"), yn(bom)],
                [S("on_board"), S("yes")], [S("in_pos_files"), yn(bom)], [S("dnp"), yn(dnp)],
                [S("uuid"), uid or self.uid("sym")],
                prop("Reference", ref, ref_at),
                prop("Value", value, val_at, hide=None if show_value else True),
                prop("Footprint", footprint, hide=True),
                prop("Datasheet", lib.props["Datasheet"][2], hide=True),
                prop("Description", lib.props["Description"][2], hide=True)]
        node += [prop(k, v, hide=True) for k, v in fields]
        out = Placed(ref)
        for num, px, py, pa in lib.pins:
            node.append([S("pin"), num, [S("uuid"), self.uid("pin")]])
            pos = (x + a * px + b * py, y - (c * px + d * py))
            ox, oy = -INWARD[pa][0], -INWARD[pa][1]
            out.pin[num] = pos + (a * ox + b * oy, -(c * ox + d * oy))
            self.pinpts[pos].append((ref, num))
        node.append([S("instances"), [S("project"), "fatbee",
                                      [S("path"), "/" + ROOT, [S("reference"), ref], [S("unit"), 1]]]])
        self.items.append(node)
        return out

    def part(self, ref, x, y, angle=0, **kw):
        p = design.PARTS[ref]
        fields = [("LCSC", p["lcsc"])] if p["lcsc"] else []
        return self.place(ref, p["symbol"], x, y, angle, value=p["value"], footprint=p["footprint"],
                          fields=fields, dnp=p["dnp"], bom=not p["dnp"], uid=design.sym_uuid(ref), **kw)

    def wire(self, *pts):
        for p, q in zip(pts, pts[1:]):
            assert p != q and (p[0] == q[0] or p[1] == q[1]), (p, q)
            self.segs.append((p, q))
            self.ends[p] += 1
            self.ends[q] += 1
            self.items.append([S("wire"), [S("pts"), [S("xy"), mm(p[0]), mm(p[1])], [S("xy"), mm(q[0]), mm(q[1])]],
                               STROKE, [S("uuid"), self.uid("wire")]])

    def label(self, net, x, y, d):
        ang, just = LABEL[d]
        self.marks.add((x, y))
        hidden = [S("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [S("at"), mm(x), mm(y), 0],
                  [S("hide"), S("yes")], [S("show_name"), S("no")], [S("do_not_autoplace"), S("no")],
                  [S("effects"), FONT]]
        self.items.append([S("global_label"), net, [S("shape"), S("passive")], [S("at"), mm(x), mm(y), ang],
                           [S("effects"), FONT, [S("justify"), S(just)]], [S("uuid"), self.uid("label")], hidden])

    def power(self, net, x, y):
        return self.place(f"#PWR{self.count['pwr'] + 1:02d}", "power:" + net, x, y, value=net,
                          uid=self.uid("pwr"))

    def flag(self, net, x, y):
        self.place(f"#FLG{self.count['flg'] + 1:02d}", "power:PWR_FLAG", x, y, value="PWR_FLAG", uid=self.uid("flg"))
        self.wire((x, y), (x + 3, y))
        self.label(net, x + 3, y, RIGHT)

    def nc(self, x, y):
        self.marks.add((x, y))
        self.items.append([S("no_connect"), [S("at"), mm(x), mm(y)], [S("uuid"), self.uid("nc")]])

    def text(self, s, x, y, size=1.27, bold=False):
        font = [S("font"), [S("size"), size, size]] + ([[S("bold"), S("yes")]] if bold else [])
        self.items.append([S("text"), s, [S("exclude_from_sim"), S("no")], [S("at"), mm(x), mm(y), 0],
                           [S("effects"), font, [S("justify"), S("left"), S("bottom")]], [S("uuid"), self.uid("text")]])

    def box(self, x0, y0, x1, y1):
        self.items.append([S("rectangle"), [S("start"), mm(x0), mm(y0)], [S("end"), mm(x1), mm(y1)],
                           [S("stroke"), [S("width"), 0], [S("type"), S("dash")]], [S("fill"), [S("type"), S("none")]],
                           [S("uuid"), self.uid("box")]])

    # ------------------------------------------------------------ helpers
    def stub(self, pin, net, length=2, power=POWER):
        """Short wire from a pin to a power symbol or a net label."""
        x, y, dx, dy = pin
        if net is None:
            return self.nc(x, y)
        ex, ey = x + dx * length, y + dy * length
        self.wire((x, y), (ex, ey))
        if net == "GND" and net in power and (dx, dy) != UP:
            if dy == 0:
                self.wire((ex, ey), (ex, ey + 2))
                ey += 2
            self.power(net, ex, ey)
        elif net in power and (dx, dy) == UP:
            self.power(net, ex, ey)
        else:
            self.label(net, ex, ey, (dx, dy))

    def auto(self, ref, x, y, angle=0, skip=(), length=2, power=POWER, **kw):
        """Place a part and stub every pin with its net."""
        p = self.part(ref, x, y, angle, **kw)
        groups = collections.OrderedDict()
        for num, pin in p.pin.items():
            groups.setdefault(pin, []).append(num)
        for pin, nums in groups.items():
            if set(nums) & set(skip):
                continue
            nets = {design.PARTS[ref]["pins"].get(n) for n in nums}
            assert len(nets) == 1, (ref, nums, nets)
            self.stub(pin, nets.pop(), length, power)
        return p

    # ------------------------------------------------------------ output
    def tree(self):
        for p in sorted(set(self.ends) | set(self.pinpts)):
            if self.ends[p] + (1 if p in self.pinpts else 0) >= 3:
                self.items.append([S("junction"), [S("at"), mm(p[0]), mm(p[1])], [S("diameter"), 0],
                                   [S("color"), 0, 0, 0, 0], [S("uuid"), self.uid("junction")]])
        # a connection point strictly inside a wire would join nets without showing it
        pts = set(self.ends) | set(self.pinpts) | self.marks
        for (ax, ay), (bx, by) in self.segs:
            for (px, py) in pts:
                inside = (ax == bx == px and min(ay, by) < py < max(ay, by)) or \
                         (ay == by == py and min(ax, bx) < px < max(ax, bx))
                assert not inside, ("point inside wire", (px, py), ((ax, ay), (bx, by)))
        for p, pins in self.pinpts.items():
            ok = self.ends[p] or p in self.marks or len({r for r, _ in pins}) > 1
            assert ok, ("floating pin", pins)
        head = [S("kicad_sch"), [S("version"), 20260306], [S("generator"), "fatbee_gen"],
                [S("generator_version"), "10.0"], [S("uuid"), ROOT], [S("paper"), "A3"],
                [S("title_block"), [S("title"), "FatBee"], [S("date"), design.DATE], [S("rev"), design.REV],
                 [S("comment"), 1, "Generated by gen/build_sch.py; edit gen/design.py instead"]],
                [S("lib_symbols")] + [l.node for l in self.libs.values()]]
        tail = [[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]], [S("embedded_fonts"), S("no")]]
        return head + self.items + tail


# ---------------------------------------------------------------- sheet layout
MX0, MY0, MPX, MPY = 30, 30, 18, 16          # matrix origin and cell pitch


def matrix(s):
    cols, rows = collections.defaultdict(list), collections.defaultdict(list)
    for k in design.KEYS:
        cx, cy = MX0 + k.col * MPX, MY0 + k.row * MPY
        sw = s.part(f"SW{k.ref}", cx + 6, cy, ref_at=(cx + 6, cy - 3.5), val_at=(cx + 6, cy + 2))
        d = s.part(f"D{k.ref}", cx + 12, cy + 5, 90, ref_at=(cx + 15, cy + 5), show_value=False)
        s.wire((cx, cy), sw.at(1))
        s.wire(sw.at(2), (cx + 12, cy), d.at(2))
        s.wire(d.at(1), (cx + 12, cy + 10))
        cols[k.col].append(cy)
        rows[k.row].append(cx + 12)
    for c, ys in cols.items():
        x = MX0 + c * MPX
        s.wire(*[(x, y) for y in [MY0 - 6] + sorted(ys)])
        s.label(f"COL{c}", x, MY0 - 6, UP)
    for r, xs in rows.items():
        y = MY0 + r * MPY + 10
        s.wire(*[(x, y) for x in [MX0 - 6] + sorted(xs)])
        s.label(f"ROW{r}", MX0 - 6, y, LEFT)
    s.text("KEY MATRIX", 18, 14.5, 2.5, True)
    s.text("5 x 15, COL2ROW.  D1-D69: 1N4148W.  SW1-SW69: Kailh choc v1 hot-swap sockets, value = key legend.",
           42, 14.5)


def mcu(s):
    s.text("MCU", 10, 120, 2.5, True)
    s.auto("U1", 56, 168, power=())
    s.text("U1: EBYTE ceramic antenna variant. NFC1 and NFC2 unused.", 10, 215)
    s.text("RESET on P0.18, as on the nice!nano.  VDDH fed from VSYS, REG0 DC/DC through L1.", 10, 217)

    for i, ref in enumerate(("C1", "C2", "C3", "C4")):
        s.auto(ref, 98 + 9 * i, 134, ref_at=(100 + 9 * i, 133, "left"), val_at=(100 + 9 * i, 135, "left"))
    s.auto("L1", 146, 134, 90, ref_at=(146, 132), val_at=(146, 136))

    y1 = s.part("Y1", 104, 152, ref_at=(104, 147.3), val_at=(104, 149))
    for ref, pin, x, d, net in (("C5", 1, 98, LEFT, "XL1"), ("C6", 2, 110, RIGHT, "XL2")):
        c = s.auto(ref, x, 157, skip=("1",), ref_at=(x + 2, 156, "left"), val_at=(x + 2, 158, "left"))
        s.wire(y1.at(pin), (x, 152), c.at(1))
        s.wire((x, 152), (x + 3 * d[0], 152))
        s.label(net, x + 3 * d[0], 152, d)

    s.auto("SW70", 136, 152, ref_at=(136, 148.5), val_at=(136, 154))

    r8 = s.auto("R8", 104, 170, 90, skip=("2",), ref_at=(104, 168), val_at=(104, 172))
    d70 = s.auto("D70", 112, 170, 180, skip=("2",), length=4, ref_at=(112, 167.3), val_at=(112, 173.2))
    s.wire(r8.at(2), d70.at(2))

    s.auto("J3", 136, 170)
    s.text("J3: bare 2x2 2.54 mm holes for the one-time SWD bootloader flash.", 94, 180)


def usb(s):
    s.text("USB", 160, 120, 2.5, True)
    s.auto("J1", 172, 146)
    s.auto("F1", 206, 128, 90, ref_at=(206, 126), val_at=(206, 130.2))
    s.auto("R1", 202, 146, ref_at=(204, 145, "left"), val_at=(204, 147, "left"))
    s.auto("R2", 212, 146, ref_at=(214, 145, "left"), val_at=(214, 147, "left"))
    s.auto("U3", 206, 166)
    s.text("CC1 / CC2 5.1k pull-downs: sink only.", 160, 180)


def power(s):
    s.text("BATTERY, CHARGER, POWER PATH", 228, 120, 2.5, True)
    s.auto("J2", 236, 134)
    s.auto("SW71", 254, 134)
    s.auto("Q1", 282, 134)
    s.auto("D72", 260, 146, ref_at=(260, 143.5), val_at=(260, 148.5))

    u2 = s.auto("U2", 246, 162, skip=("5",))
    r5 = s.auto("R5", 232, 171, skip=("1",), ref_at=(234, 170, "left"), val_at=(234, 172, "left"))
    s.wire(u2.at(5), (232, 164), r5.at(1))
    s.wire((232, 164), (230, 164))
    s.label("PROG", 230, 164, LEFT)
    s.auto("C7", 268, 162, ref_at=(270, 161, "left"), val_at=(270, 163, "left"))
    s.auto("C8", 278, 162, ref_at=(280, 161, "left"), val_at=(280, 163, "left"))
    s.auto("R7", 292, 162, ref_at=(294, 161, "left"), val_at=(294, 163, "left"))

    r6 = s.auto("R6", 250, 184, 90, skip=("2",), ref_at=(250, 182), val_at=(250, 186))
    d71 = s.auto("D71", 258, 184, 180, skip=("2",), ref_at=(258, 181.3), val_at=(258, 187.2))
    s.wire(r6.at(2), d71.at(2))

    for i, net in enumerate(("GND", "VBUS", "VDD", "VSYS")):
        s.flag(net, 296, 178 + 6 * i)
    s.text("SW71: 300 mA at 6 V DC. ON to charge.", 228, 190)
    s.text("R5 10k: 100 mA charge current.", 228, 192)
    s.text("USB in: Q1 off, VSYS = VBUS through D72.", 228, 194)
    s.text("USB out: R7 turns Q1 on, VSYS = VBAT.", 228, 196)


def main():
    s = Sch()
    matrix(s)
    mcu(s)
    usb(s)
    power(s)
    path = os.path.join(HW, "fatbee.kicad_sch")
    with open(path, "w") as f:
        f.write(sexpr.dump(s.tree()) + "\n")
    placed = {it[11][2] for it in s.items if it[0] == "symbol"}
    missing = sorted(set(design.PARTS) - placed)
    assert not missing, missing
    print("wrote", path, "-", len(placed), "symbols,", len(s.segs), "wires")


if __name__ == "__main__":
    main()
