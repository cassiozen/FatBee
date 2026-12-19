"""Flat-pattern key layout derived from the keyboard-layout-editor file (keyboard-layout.json).

Design coordinates: X right, V toward the rear (y-up), origin on the tent ridge.
u is developed on the plate top; x is developed on the thinner inner PCB's neutral surface.
"""
import json
import math
from pathlib import Path

import progressive

ROOT = Path(__file__).resolve().parent.parent
PRINT_DIR = ROOT / "3d_print"
FAB_DIR = ROOT / "pcb" / "fab"
SOURCE = ROOT / "keyboard-layout.json"
KLE = json.loads(SOURCE.read_text())

PITCH_X = 18.50  # mm per key unit along a splayed row on the plate
PITCH_Y = 18.05  # row spacing, also the original square KLE grid
V6 = 30.646     # V of key 6; arbitrary datum, every V in gen/ hangs on it
CUT = (13.8, 13.9)   # Choc V1 opening, local width × height in mm
# Ring-free prototype 1: retain the original seat datum. This is a fit target,
# not a guaranteed seating height for a given CPG135001S30 socket lot.
PLATE_TO_PCB = 2.85
PCB_T = 0.6
NEUTRAL = PLATE_TO_PCB + PCB_T / 2

LABELS = {
    "L": [["ESC", "GRV", "1", "2", "3", "4", "5"],
          ["FN", "TAB", "Q", "W", "E", "R", "T"],
          ["VOL", "CAPS", "A", "S", "D", "F", "G"],
          ["BRT", "LSFT", "Z", "X", "C", "V"],
          ["MOD", "LCTL", "LALT", "LCODE", "LSPC"]],
    "R": [["7", "8", "9", "0", "MINS", "EQL", "BSPC"],
          ["Y", "U", "I", "O", "P", "LBRC", "RBRC", "BSLS"],
          ["H", "J", "K", "L", "SCLN", "QUOT", "ENT"],
          ["N", "M", "COMM", "DOT", "SLSH", "UP", "RSFT"],
          ["RSPC", "RCODE", "RALT", "LEFT", "DOWN", "RGHT"]],
}
# electrical column of each key, same shape as LABELS
COLS = {
    "L": [[0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 5]],
    "R": [[8, 9, 10, 11, 12, 13, 14], [7, 8, 9, 10, 11, 12, 13, 14], [7, 8, 9, 10, 11, 12, 14],
          [8, 9, 10, 11, 12, 13, 14], [8, 10, 11, 12, 13, 14]],
}
NROWS, NCOLS = 5, 15


def rot(p, deg):
    a = math.radians(deg)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def _kle(rows):
    """KLE raw data -> key centres in key units (x right, y down), rotation clockwise."""
    out = []
    cx = cy = r = rx = ry = 0.0
    w = 1.0
    for row in rows:
        for it in row:
            if isinstance(it, dict):
                r = it.get("r", r)
                if "rx" in it or "ry" in it:
                    rx, ry = it.get("rx", rx), it.get("ry", ry)
                    cx, cy = rx, ry
                cx += it.get("x", 0)
                cy += it.get("y", 0)
                w = it.get("w", 1.0)
                assert it.get("h", 1) == 1
            else:
                dx, dy = rot((cx + w / 2 - rx, cy + 0.5 - ry), r)
                out.append(dict(x=rx + dx, y=ry + dy, r=r, w=w, legend=it))
                cx += w
                w = 1.0
        cy += 1
        cx = rx
    return out


def _cutouts():
    """Plate cutouts: u along the plate from the ridge (X for the flat keys), v, rot CCW (y-up)."""
    ks = _kle(KLE)
    k6 = next(k for k in ks if k["legend"].endswith("6"))
    cuts = []
    for k in ks:
        # KLE has already rotated each cluster. Expand about the ridge origin
        # in that cluster's frame, preserving its row heights and yaw.
        p = ((k["x"] - k6["x"]) * PITCH_Y, V6 - (k["y"] - k6["y"]) * PITCH_Y)
        x, y = rot(p, k["r"])
        u, v = rot((x * PITCH_X / PITCH_Y, y), -k["r"])
        cuts.append(dict(zone="L" if k["r"] > 0 else "R" if k["r"] < 0 else "F",
                         u=u, v=v, rot=-k["r"], w=k["w"], legend=k["legend"]))
    return cuts


CUTOUTS = _cutouts()
# The main rows set the case splay. The inner columns retain their own KLE yaw.
SPLAY = max(c["rot"] for c in CUTOUTS)
assert min(c["rot"] for c in CUTOUTS) == -SPLAY


class Key:
    def __init__(self, name, zone, u, v, rot_deg, row, col, w=1.0):
        self.name, self.zone, self.u, self.v, self.rot, self.row, self.col, self.w = name, zone, u, v, rot_deg, row, col, w
        self.x = progressive.developed_x(u, name in ("LSPC", "RSPC"), NEUTRAL)
        self.ref = None

    def pt(self, lx, ly):
        """Key-local point -> design coordinates. Every switch faces the same way in its seat."""
        dx, dy = rot((lx, ly), self.rot)
        return (self.x + dx, self.v + dy)

    def __repr__(self):
        return f"Key({self.name} {self.zone} r{self.row}c{self.col} {self.x:.3f},{self.v:.3f} rot{self.rot:+.1f})"


def _rows(cuts, sign):
    """Cluster one half's cutouts into rows using the half-local frame (rows horizontal)."""
    loc = [(rot((c["u"], c["v"]), -sign * SPLAY), c) for c in cuts]
    loc.sort(key=lambda t: -t[0][1])
    rows, cur = [], [loc[0]]
    for t in loc[1:]:
        if abs(t[0][1] - cur[-1][0][1]) > PITCH_Y / 2:
            rows.append(cur)
            cur = []
        cur.append(t)
    rows.append(cur)
    return [[c for _, c in sorted(r, key=lambda t: t[0][0])] for r in rows]


def load_keys():
    keys = []
    for zone, sign in (("L", -1), ("R", 1)):
        rows = _rows([c for c in CUTOUTS if c["zone"] == zone], sign)
        assert [len(r) for r in rows] == [len(r) for r in LABELS[zone]], [len(r) for r in rows]
        for r, row in enumerate(rows):
            for c, name, col in zip(row, LABELS[zone][r], COLS[zone][r]):
                # the row clustering must agree with the legends of the layout file
                assert len(name) > 1 or name in c["legend"].split("\n"), (name, c["legend"])
                keys.append(Key(name, zone, c["u"], c["v"], c["rot"], r, col, c["w"]))
    flat = sorted((c for c in CUTOUTS if c["zone"] == "F"), key=lambda c: -c["v"])
    assert [c["legend"].split("\n")[-1] for c in flat] == ["6", "B"]
    assert all(abs(c["u"]) < 0.001 for c in flat)
    # Both level keys share the continuous spine.
    keys.append(Key("6", "T", flat[0]["u"], flat[0]["v"], 0.0, 0, 7))
    keys.append(Key("B", "B", flat[1]["u"], flat[1]["v"], 0.0, 3, 7, flat[1]["w"]))
    keys.sort(key=lambda k: (k.row, k.x))
    for i, k in enumerate(keys, 1):
        k.ref = i
    assert len(keys) == 69 and len({(k.row, k.col) for k in keys}) == 69
    return keys


if __name__ == "__main__":
    print(f"wing {math.degrees(progressive.ANGLE):.3f} neutral radius {progressive.RADIUS - NEUTRAL:.3f}")
    ks = load_keys()
    for r in range(NROWS):
        print(r, " ".join(f"{k.name}:{k.col}@{k.x:.1f},{k.v:.1f}" for k in ks if k.row == r))
