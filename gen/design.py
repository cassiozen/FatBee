"""Electrical design: every part, its footprint and its pin -> net map.

Single source of truth for build_pcb.py (footprints, nets) and build_sch.py (schematic).
"""
import uuid
from collections import OrderedDict

import layout

NS = uuid.UUID("6f2c1d0e-fa7b-4bee-9000-000000000000")
REV, DATE = "2.5", "2026-12-22"
PLATE_REV = "1.17"  # shorter side recesses and deeper flange for tray 1.13
MOUNT_REV = "2.4"   # H9 clears the R socket


def sym_uuid(ref):
    """Schematic symbol UUID; the footprint's path is "/" + this."""
    return str(uuid.uuid5(NS, "sym:" + ref))

KEYS = layout.load_keys()

# EBYTE E73-2G4M08S1C manual §3. Expand AIN and NFC aliases to Nordic GPIOs.
MODULE_PADS = {
    1: "P1.11", 2: "P1.10", 3: "P0.03", 4: "P0.28", 5: "GND", 6: "P1.13",
    7: "P0.02", 8: "P0.29", 9: "P0.31", 10: "P0.30", 11: "P0.00/XL1", 12: "P0.26",
    13: "P0.01/XL2", 14: "P0.06", 15: "P0.05", 16: "P0.08", 17: "P1.09", 18: "P0.04",
    19: "VDD", 20: "P0.12", 21: "GND", 22: "P0.07", 23: "VDDH", 24: "GND", 25: "DCCH",
    26: "P0.18/RESET", 27: "VBUS", 28: "P0.15", 29: "D-", 30: "P0.17", 31: "D+",
    32: "P0.20", 33: "P0.13", 34: "P0.22", 35: "P0.24", 36: "P1.00", 37: "SWDIO",
    38: "P1.02", 39: "SWDCLK", 40: "P1.04", 41: "P0.09_NFC1", 42: "P1.06", 43: "P0.10_NFC2",
}

# Inner pads escape through tented vias. Both NFC pins stay unused.
ROW_PADS = [32, 30, 28, 35, 33]
COL_PADS = [42, 40, 38, 36, 34, 22, 20, 18, 16, 14, 12, 10, 9, 8, 7]
MODULE_NETS = {5: "GND", 21: "GND", 24: "GND", 11: "XL1", 13: "XL2", 19: "VDD",
               23: "VSYS", 25: "DCCH", 27: "VBUS", 29: "USB_DN", 31: "USB_DP",
               17: "LED", 26: "RESET", 37: "SWDIO", 39: "SWDCLK"}
assert len(set(ROW_PADS + COL_PADS + list(MODULE_NETS))) == 5 + 15 + len(MODULE_NETS)
for _i, _p in enumerate(ROW_PADS):
    MODULE_NETS[_p] = f"ROW{_i}"
for _i, _p in enumerate(COL_PADS):
    MODULE_NETS[_p] = f"COL{_i}"

PARTS = OrderedDict()


def part(ref, value, footprint, symbol, pins, lcsc="", dnp=False, desc=""):
    PARTS[ref] = dict(ref=ref, value=value, footprint=footprint, symbol=symbol, pins=pins, lcsc=lcsc, dnp=dnp,
                      desc=desc)


def _passive(ref, value, size, pins, lcsc="", sym=None):
    lib = {"R": "Resistor_SMD:R", "C": "Capacitor_SMD:C", "L": "Inductor_SMD:L"}[ref[0]]
    metric = {"0402": "1005", "0603": "1608", "0805": "2012"}[size]
    part(ref, value, f"{lib}_{size}_{metric}Metric", sym or f"Device:{ref[0]}", pins, lcsc)


# --- key matrix: column -> switch -> diode -> row
for k in KEYS:
    part(f"SW{k.ref}", k.name, "fatbee:SW_Choc_V1_Hotswap", "Switch:SW_Push",
         {"1": f"COL{k.col}", "2": f"K{k.ref}"}, lcsc="C5333465", desc="Kailh CPG135001S30 hot-swap socket")
    part(f"D{k.ref}", "1N4148W", "Diode_SMD:D_SOD-123", "Device:D", {"1": f"ROW{k.row}", "2": f"K{k.ref}"},
         lcsc="C81598")

# --- controller
part("U1", "E73-2G4M08S1C", "fatbee:E73-2G4M08S1C", "fatbee:E73-2G4M08S1C",
     {str(p): MODULE_NETS.get(p) for p in MODULE_PADS}, lcsc="C356849",
     desc="EBYTE E73-2G4M08S1C nRF52840 ceramic antenna")
_passive("L1", "10uH", "0805", {"1": "DCCH", "2": "VDD"}, "C88173")         # REG0 DC/DC
_passive("C1", "10uF", "0603", {"1": "VSYS", "2": "GND"}, "C19702")         # VDDH
_passive("C2", "10uF", "0603", {"1": "VDD", "2": "GND"}, "C19702")
_passive("C3", "100nF", "0402", {"1": "VDD", "2": "GND"}, "C1525")
_passive("C4", "4.7uF", "0603", {"1": "VBUS", "2": "GND"}, "C19666")        # module VBUS
part("Y1", "32.768kHz 9pF", "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", "Device:Crystal",
     {"1": "XL1", "2": "XL2"}, lcsc="C99010", desc="Epson FC-135 32.768 kHz, CL 9 pF")
_passive("C5", "12pF", "0402", {"1": "XL1", "2": "GND"}, "C1547")
_passive("C6", "12pF", "0402", {"1": "XL2", "2": "GND"}, "C1547")
part("SW70", "RESET", "Button_Switch_SMD:SW_SPST_B3U-1000P", "Switch:SW_Push", {"1": "RESET", "2": "GND"},
     lcsc="C231329", desc="Omron B3U-1000P")
part("D70", "LED blue", "LED_SMD:LED_0603_1608Metric", "Device:LED", {"1": "GND", "2": "LED_A"}, lcsc="C2288")
_passive("R8", "1k", "0402", {"1": "LED", "2": "LED_A"}, "C11702")
part("J3", "SWD", "fatbee:SWD_2x02_P2.54mm", "Connector_Generic:Conn_02x02_Odd_Even",
     {"1": "VDD", "2": "SWDIO", "3": "GND", "4": "SWDCLK"}, dnp=True, desc="bare holes, nothing to fit")

# --- USB
part("J1", "USB-C", "fatbee:USB_C_HRO_TYPE-C-31-M-12_C165948",
     "Connector:USB_C_Receptacle_USB2.0_16P",
     {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND",
      "A4": "VBUS_C", "A9": "VBUS_C", "B4": "VBUS_C", "B9": "VBUS_C",
      "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN",
      "A8": None, "B8": None}, lcsc="C165948")
_passive("R1", "5.1k", "0402", {"1": "CC1", "2": "GND"}, "C25905")
_passive("R2", "5.1k", "0402", {"1": "CC2", "2": "GND"}, "C25905")
part("F1", "500mA PTC", "Fuse:Fuse_0805_2012Metric", "Device:Polyfuse", {"1": "VBUS_C", "2": "VBUS"},
     lcsc="C269104")
# I/O1 (1, 6) and I/O2 (3, 4) are interchangeable; picked so D- / D+ run straight through the package
part("U3", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "Power_Protection:USBLC6-2SC6",
     {"1": "USB_DN", "2": "GND", "3": "USB_DP", "4": "USB_DP", "5": "VBUS", "6": "USB_DN"}, lcsc="C7519")

# --- battery, charger, power path
part("J2", "LiPo 1S", "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal",
     "Connector_Generic_MountingPin:Conn_01x02_MountingPin", {"1": "BAT+", "2": "GND", "MP": "GND"},
     lcsc="C295747")
# The cell is on the common so the unused throw disconnects it from both
# the charger and the load. C&K PCM12SMTR: 0.3 A at 6 V DC.
part("SW71", "PCM12SMTR", "Button_Switch_SMD:SW_SPDT_PCM12", "Switch:SW_SPDT",
     {"1": "VBAT", "2": "BAT+", "3": None}, lcsc="C221841",
     desc="C&K PCM12SMTR SPDT slide switch 300mA 6V DC")
part("U2", "MCP73831-2-OT", "Package_TO_SOT_SMD:SOT-23-5", "Battery_Management:MCP73831-2-OT",
     {"1": "STAT", "2": "GND", "3": "VBAT", "4": "VBUS", "5": "PROG"}, lcsc="C14879")
_passive("R5", "10k", "0402", {"1": "PROG", "2": "GND"}, "C25744")          # 100 mA charge current
_passive("C7", "4.7uF", "0603", {"1": "VBUS", "2": "GND"}, "C19666")
_passive("C8", "4.7uF", "0603", {"1": "VBAT", "2": "GND"}, "C19666")
part("D71", "LED red", "LED_SMD:LED_0603_1608Metric", "Device:LED", {"1": "STAT", "2": "CHG_A"}, lcsc="C2286")
_passive("R6", "1k", "0402", {"1": "VBUS", "2": "CHG_A"}, "C11702")
# load sharing: USB feeds VSYS through D72 and turns Q1 off; without USB R7 turns Q1 on
part("Q1", "AO3401A", "Package_TO_SOT_SMD:SOT-23", "Transistor_FET:AO3401A",
     {"1": "VBUS", "2": "VSYS", "3": "VBAT"}, lcsc="C15127")
part("D72", "B5819W", "Diode_SMD:D_SOD-123", "Device:D_Schottky", {"1": "VSYS", "2": "VBUS"}, lcsc="C8598")
_passive("R7", "10k", "0402", {"1": "VBUS", "2": "GND"}, "C25744")

NETS = sorted({n for p in PARTS.values() for n in p["pins"].values() if n})
# nets drawn as plain wires in the schematic; KiCad names them after the diode anode
AUTO_NETS = {"LED_A": "Net-(D70-A)", "CHG_A": "Net-(D71-A)"}
AUTO_NETS.update({f"K{k.ref}": f"Net-(D{k.ref}-A)" for k in KEYS})


def pcb_net(name):
    """Net name as KiCad derives it from the schematic."""
    return AUTO_NETS.get(name, name)

POWER_NETS = ("GND", "VBUS", "VBUS_C", "VBAT", "BAT+", "VSYS", "VDD", "DCCH")

if __name__ == "__main__":
    print(len(PARTS), "parts,", len(NETS), "nets")
    single = [n for n in NETS if sum(n == x for p in PARTS.values() for x in p["pins"].values()) < 2]
    print("single-pin nets:", single)
