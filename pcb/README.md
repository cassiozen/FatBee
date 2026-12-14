# FatBee PCB 1.9

One thin board follows the curve of the [printed faceplate](../3d_print/README.md). It carries 69 Choc V1 hot-swap sockets, the nRF52840 controller, USB-C data and power, and a charger for a single protected LiPo cell. There's no separate controller board to plug in.

**Prototype, not production tested.** An earlier 0.6 mm board bent successfully, but it didn't have hot-swap sockets. Start with bare boards. Test forming, socket engagement, solder integrity and the power path before ordering a populated batch.

![Underside of PCB 1.9, USB connector at the top](../images/pcb-bottom.png)

Viewed from underneath. Some parts, including the sockets, have no 3D model and appear as pads.

## Files

- **Inspect:** [KiCad 10 project](fatbee.kicad_pro), [schematic](fatbee.kicad_sch), [board](fatbee.kicad_pcb), [PDF schematic](fab/schematic.pdf). Keep [the local footprints](fatbee.pretty/) and [library table](fp-lib-table) beside the project.
- **Order:** [Gerbers and drills](fab/gerbers.zip), [assembly BOM](fab/bom.csv), [placement file](fab/cpl.csv), [JLCPCB settings and inspection checklist](JLCPCB.md). Use files from the same commit.
- **Modify:** [Generator guide](../gen/README.md). The [layout](../keyboard-layout.json) drives both the switch positions and the plate cutouts. The scripts overwrite the KiCad files.

| Item | Specification |
|---|---|
| Board | 291.30 × 119.72 mm flat, **0.6 mm** FR-4, two layers, 1 oz copper |
| Finish | ENIG, green solder mask, white silkscreen, tented vias |
| Routing | Tracks ≥ 0.20 mm; 0.60/0.30 mm vias; 0.15 mm clearance rule; 0.30 mm copper to edge |
| Assembly | Bottom only, 23 part numbers, 166 placements. J3 is four bare programming holes. |
| Matching prints | Faceplate **1.3**, tray **1.2**. No spacers for this prototype. |

Have the factory confirm it can handle this width at 0.6 mm, including temporary rails, fixturing and depanelization. The Gerber ZIP is all you need for bare boards. Switches, caps, stabilizers, fasteners and the cell are separate purchases.

## Forming and fit

![Three internal bend reliefs, screw holes, support pins and continuous end bands](../images/reliefs.png)

This is a **one-time static bend** of thin rigid FR-4, not a flex circuit. The two long slots flank the six central keys (6, T, Y, G, H and B). They stop 22 mm before the rear edge and turn outward above the spacebars. The short 7 mm slot below 6 is separate. All three have 1.10 mm channels and Ø2 mm circular ends, milled as part of the contours.

### What's up with all those screws?

The board has to bend, but you shouldn't feel it flex every time you press a key. Six screws transfer load from the plate directly to the tray bosses. The PCB has six Ø4.1 mm boss holes, four independent Ø2.2 mm pin holes and an Ø8.6 mm centre window. The narrowest pin-to-slot web is about 1.01 mm at H9. Don't extend the slots or pull a misaligned board into place with the screws.

1. Check the factory's outline and drill overlay. Look for intact circular ends, uninterrupted front and rear bands, and four separate stabilizer stem windows.
2. Check continuity flat. Support the centre and wings on a smooth former, then check again in the intended curve and after 24 hours. Don't crease or repeatedly bend it. Inspect the rear trace crossings, slot ends, holes and solder joints for cracking, whitening or intermittent connections.
3. Dry-fit the [printed parts](../3d_print/README.md). Check H9 beside R and H10 beside U, the gap below 6, and the two spacebars. The recessed seats need about 0.20 mm of local movement; the spacebars need up to 0.45 mm and about 0.96° relative to the nominal smooth board.
4. On the first assembled board, test all 69 keys, USB data, BLE range, charging, sleep current and low-battery behaviour. A clean design-rule check cannot predict local strain, antenna performance or solder fatigue.

### Sockets and USB-C

- All 69 Choc V1 switches face the same way relative to their key seats. Viewed from above with USB
  at the rear, the two contact holes lie toward the front, with the offset contact on the left.
  The sockets mount underneath. CPL rotations include the local row angle and bottom-side footprint
  convention; **do not** replace them with one global angle.
- **J1** uses the [HRO TYPE-C-31-M-12 drawing, 2020-12-08](https://datasheet.lcsc.com/datasheet/pdf/9e56b777c022540fcce7c7f67825f55e.pdf?productCode=C165948).
  The local footprint places the Ø0.60 locating holes 5.79 mm from the board edge. Its 12 SMT lands
  extend 0.50–1.64 mm inboard of the peg centres. The GND and VBUS pairs span 6.40 and
  4.80 mm respectively. Four plated slots are 0.60 × 1.40 mm at the mouth and 0.60 × 1.70 mm
  at the SMT row. Copper around the slots is 0.20 mm radially rather than the drawing's 0.15 mm
  to meet the two-layer annular copper requirement. The 7.35 mm housing overhangs by 0.49 mm.
  Dry-fit the exact connector. Solder and inspect all four shell stakes separately; there is no paste on them.
- **SW1–SW69** use Ø3.10 mm finished plated holes on Ø3.60 mm pads at the original pitch.
  The footprint retains Ø3.40 centre and Ø1.90 locating drills and the original solder lands.
  The [Kailh rev D drawing](https://www.kailhswitch.com/uploads/15927/files/CPG135001S30.pdf?rnd=925)
  gives Ø2.90 ±0.10 mm collars and recommends Ø3.00 mm holes on a **1.60 mm** reference board.
  At [JLCPCB's −0.08 mm finished-hole limit](https://jlcpcb.com/capabilities/pcb-capabilities),
  the original hole could be 2.92 mm. The new minimum is 3.02 mm, leaving just 0.02 mm
  diametral clearance for a maximum-size collar before position and pitch errors.
  This improves the diameter margin but cannot guarantee paired fit or prevent socket float.
  Ø3.10 retains 0.25 mm nominal annular copper and a **0.12 mm green solder-mask dam**.
  Ø3.15 with equally wide annular copper would leave 0.095 mm, below the 0.10 mm green-mask minimum.
- **The prototype uses no socket spacers.** The 2.85 mm plate-seat to PCB-top spacing is a test assumption,
  not guaranteed by the wider holes. Confirm socket lot, switch insertion depth, rocking, contact
  continuity and solder integrity on a soldered sample before paying for full assembly. Check a flat key,
  the inner columns and both spacebars on the formed board. Support socket backs during insertion.

## Power

SW71 carries both battery charge and discharge current. The [C&K PCM12SMTBR](https://www.littelfuse.com/products/switches/slide-switches/pcm/pcm12smtbr) ([JLCPCB C18197923](https://jlcpcb.com/partdetail/C18197923)) is rated **300 mA at 6 V DC**. Pin 2 is battery positive, pin 1 feeds VBAT and pin 3 is unconnected. With USB and battery disconnected, check continuity between 1 and 2 in ON and isolation in OFF.

- **Prototype battery, buy separately:** one [Adafruit 1578](https://www.adafruit.com/product/1578), protected 500 mAh 1S LiPo, 3.7 V nominal / 4.2 V full, two-pin JST-PH. This is not a placement in the JLCPCB BOM. See the [tray installation and lead route](../3d_print/README.md#battery).
- USB present: VSYS = VBUS through D72, Q1 off. USB absent: VSYS = battery through Q1.
- [MCP73831 charger](https://ww1.microchip.com/downloads/en/DeviceDoc/MCP73831-Family-Data-Sheet-DS20001984H.pdf), 100 mA nominal (R5 = 10 kΩ). Red LED on while charging. The specified range at 10 kΩ is 90–110 mA. Allow for resistor tolerance too: choose a pack that permits at least 120 mA charging. A 50 mAh cell would see 2C nominal and must not be assumed suitable.
- The slide switch disconnects the battery: **it must be ON to charge**. Slide it toward the USB connector for ON.
- J2 pad 1 = BAT+ (marked `+`, contact nearer the rear edge), pad 2 = GND. **Check the actual disconnected pack with a meter before mating.** The plug is keyed but polarity varies. Do not connect a reversed or uncertain pack.

## First flash

USB-C can supply power immediately. A **blank Raytac module needs SWD programming** before it can accept USB firmware updates. No tested FatBee bootloader or ZMK image ships with this revision.

1. Leave the battery disconnected. Locate J3 between the utility column and the typing block. Use pogo pins or a temporary 2×2 header at 2.54 mm pitch. Follow the labels on the key side; the underside view is mirrored.
2. Power the board from USB-C. Use an SWD probe that follows the target voltage: a blank module in this configuration can start at **1.8 V**. Connect VDD to the probe's voltage **reference**, not a power output. Don't drive the pins with a fixed 3.3 V probe.

   | J3 pad | Label | Probe |
   |---|---|---|
   | 1 (square) | VDD | VTref |
   | 2 | IO | SWDIO |
   | 3 | GND | GND |
   | 4 | CLK | SWDCLK |

3. Verify your bootloader's nRF52840 target, reset pin, voltage configuration and flash layout, including the SoftDevice if required. The [pyOCD helper](flash_bootloader.sh) is **untested** and performs a **full chip erase**. Only with a verified combined image and the intended target connected, run `./pcb/flash_bootloader.sh --erase /path/to/bootloader.hex` from the repository root.
4. With a compatible UF2 bootloader installed, connect a USB **data** cable, double-tap SW70 (`RST`) and copy the FatBee `.uf2` to the mounted drive. The keyboard should restart. Use SWD again if the bootloader needs recovery.

## ZMK bring-up

Use a **custom board definition**. Stock `nice_nano_v2` assigns external power control to P0.13, which FatBee uses for row 4. The following is a hardware map for the **5 × 15 matrix**, not a working firmware port. The six dots are unused positions.

- `diode-direction = "col2row"`.
- Rows 0-4: P0.22, P0.20, P0.17, P0.15, P0.13.
- Cols 0-14: P0.09, P1.02, P0.25, P1.00, P0.23, P0.21, P0.19, P0.16, P0.14, P0.12, P0.11, P1.08, P0.07, P0.05, P0.26.
- LED P0.27 (active high). Reset P0.18.
- `CONFIG_NFCT_PINS_AS_GPIOS=y` (COL0 is on NFC1).
- VDDH mode: REGOUT0 = 3.3 V, `CONFIG_BOARD_ENABLE_DCDC_HV=y` (L1 fitted). Battery: `zmk,battery-nrf-vddh`.
- 32.768 kHz crystal fitted.

| | C0 | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 | C10 | C11 | C12 | C13 | C14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **R0** | ESC | GRV | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 0 | MINS | EQL | BSPC |
| **R1** | FN | TAB | Q | W | E | R | T | Y | U | I | O | P | LBRC | RBRC | BSLS |
| **R2** | VOL | CAPS | A | S | D | F | G | H | J | K | L | SCLN | QUOT | · | ENT |
| **R3** | BRT | LSFT | Z | X | C | V | · | B | N | M | COMM | DOT | SLSH | UP | RSFT |
| **R4** | MOD | LCTL | LALT | LCODE | · | LSPC | · | · | RSPC | · | RCODE | RALT | LEFT | DOWN | RGHT |
