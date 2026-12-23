# Ordering FatBee PCB 2.5 at JLCPCB

Pair this board with [faceplate 1.16 and tray 1.12](../3d_print/README.md). Order the board flat. **Start with bare boards.** Check the bend and a few sockets before spending money on assembly. This revision has not yet been tested in hardware.

## Files to upload

1. At [JLCPCB](https://jlcpcb.com/quote), upload [gerbers.zip](fab/gerbers.zip) **intact**. It contains nine Gerbers and separate plated and non-plated drill files. Don't upload GitHub's repository ZIP.
2. **For bare boards, stop here.** For a later assembly trial, select Standard PCBA, Bottom only. Upload [bom.csv](fab/bom.csv) and [cpl.csv](fab/cpl.csv) from the same commit without resaving them in a spreadsheet editor.
3. Review the factory's placement proof before approving assembly. The [schematic](fab/schematic.pdf) and [underside view](../images/pcb-bottom.png) are for reference, not uploads. Firmware, switches, keycaps, stabilizers, battery and enclosure aren't part of this order.

## Quote settings

| Field | Selection |
|---|---|
| Material and format | Rigid FR-4, 2 layers, one design, single PCB, not a customer panel |
| Finished board | 298.30 × 119.94 mm bounding box, **0.6 mm** thick; reject an automatic change to 0.8 or 1.6 mm |
| Copper and finish | 1 oz outer copper, ENIG, **green solder mask**, white silkscreen. Black/white mask needs a wider dam than the 0.12 mm at the sockets |
| Vias | Tented both sides; 0.30 mm drill / 0.60 mm diameter vias. Keep component holes and USB shell slots open |
| Outline | CNC route the supplied GM1 including internal cutouts and 1.10 mm relief slots with a tool no larger than Ø1.0 mm. No V-score across the board |
| Assembly | Standard, bottom only, lead-free; select matching PCB/assembly quantities for your run |
| Rails, tooling holes and fiducials | **Added by JLCPCB** on temporary rails. Request removal before delivery and confirmation of tab locations |
| Approvals | Request production-file review and **Confirm Parts Placement** before assembly |

The board exceeds the recommended 250 mm panel dimension; do not panelize it yourself. Economic PCBA starts at 0.8 mm. Do not change board thickness to get a cheaper assembly tier.

## Before payment

- **SW1–SW69:** [Kailh CPG135001S30 rev D](https://www.kailhswitch.com/uploads/15927/files/CPG135001S30.pdf?rnd=925) shows a 1.60 mm reference PCB with Ø3.00 holes. For this 0.60 mm prototype, use the supplied **138 × Ø3.10 mm finished plated holes**. Confirm finished size and positional tolerances, 1:1 solder-mask openings and retention of the 0.12 mm green mask dams. Do not resize to the library footprint. Test actual sockets and switch engagement on a formed sample before PCBA.
- **J1:** [HRO TYPE-C-31-M-12, C165948](https://datasheet.lcsc.com/datasheet/pdf/9e56b777c022540fcce7c7f67825f55e.pdf?productCode=C165948), drawing 2020-12-08. Check the exact connector lot on the bare board. The four plated shell stakes have no paste apertures: require secondary soldering and inspection of all four, with low-profile joints clear of the plate.
- **Battery switch:** Confirm [SW71, C221841](https://jlcpcb.com/partdetail/C221841), C&K **PCM12SMTR** ([side-actuated, 300 mA at 6 V DC](https://www.littelfuse.com/products/switches/slide-switches/pcm/pcm12smtr)). The charger remains at 100 mA nominal. Check the two Ø0.90 mm locating holes, four retaining tabs and rear-facing actuator. Do not substitute a 50 mA switch.
- **Sourcing:** Confirm stock for [69 Kailh sockets, C5333465](https://jlcpcb.com/partdetail/C5333465), [one EBYTE E73-2G4M08S1C, C356849](https://jlcpcb.com/partdetail/C356849) and [one JST battery connector, C295747](https://jlcpcb.com/partdetail/C295747) per board. Check quantities including attrition in Parts Manager. Use pre-order or [Global Sourcing](https://jlcpcb.com/features/global-sourcing-parts) for exact parts.
- **U1:** Require the ceramic antenna **S1C**, not S1CX. Compare the actual module lot with the [manufacturer drawing, §3](https://jlcpcb.com/api/file/downloadByFileSystemAccessId/8612736116701077504). Verify the 13 × 18 mm body, 28 castellations and 15 hidden pads on a 1.27 mm pitch. Confirm stencil apertures and X-ray inspection of the inner joints. Check that VDDH (23) and VDD (19) are separate for high-voltage operation.
- **Handling and size:** Obtain written acceptance of the 298.30 × 119.94 × 0.60 mm slotted board. The [0.6 mm FAQ](https://jlcpcb.com/resources/pcb-thickness) and [dimensions table](https://jlcpcb.com/help/article/pcb-dimensions) give different limits. Confirm fixture support for fabrication, assembly, rail removal and shipment. Keep flat throughout; no forming at the factory.

## Check the factory preview

- **23 part numbers, 166 placements, all bottom.** SW1–SW69 are 69 sockets, not switches. D1–D69 are 69 separate matrix diodes. J3 is an unpopulated SWD header pattern. No assembly parts are fitted at the mechanical supports.
- The placement file uses absolute millimetres with the same origin as the Gerbers. Negative Y is expected. The generator already converts KiCad angles to JLCPCB's bottom view and adjusts for part-specific zero orientations. Do not mirror coordinates or apply a second rotation. The socket pick points are offset from the switch centres. SW71 uses the centre of the fixed case, 0.30 mm toward the rear from the PCM12 footprint origin.
- Compare the [KiCad board](fatbee.kicad_pcb) with the **bottom view, USB at the top**. The [build script](../gen/README.md) also produces a mirrored `pcb/fab/fatbee-assembly-bottom.svg` locally. Check the [engineer's placement file](https://jlcpcb.com/help/article/how-to-check-and-confirm-parts-placement-before-assembly) before approval, especially after any part substitution. The automatic preview is not the production file.
- **Sockets and diodes:** Both socket collars must align with their holes. Check SW7 / SW8 / SW9 at 186.75° / 180° / 173.25°, respectively, and SW22 / SW23 at 183.2° / 176.8°. Each D1–D69 follows its socket angle with its cathode band on the right (row side). D72's cathode also faces right; D70 and D71 cathodes face left.
- **Connectors and ICs:** J1 opens upward, with its contact row below the shell. J2 opens left, with pin 1 at the upper right beside `+`. SW71's actuator points out of the rear edge and its three contacts point inward. U2 and U3 pin 1 are at the upper right, Q1 pin 1 at the lower left. Check the actual pads and markings, not the rotation of the reference text.
- Verify the `FatBee 2.5` silkscreen and H3 beside SW46 (left Shift). In the supplied absolute drill coordinates, the Ø4.1 mm hole is at X66.355 Y−111.734.
- U1's pick point is the body centre. The ceramic antenna must face toward Esc, away from USB, with pad 1 at the rear edge near the silkscreen dot. Keep tooling and metal clear of the antenna.
- **J1 placement:** The CPL already shifts C165948's reference point 1.40 mm inward relative to the KiCad housing centre (X 180.000, Y −49.335 mm, 180°) based on the JLCPCB preview. Do not apply the offset again. Before approval, confirm both pegs, all four shell stakes and the contact row line up in the engineer's file, with the mouth overhanging the board by 0.49 mm.
- J1: **two 0.60 × 1.40 mm** plated slots nearest the board edge, **two 0.60 × 1.70 mm** plated slots beside the contacts, 8.65 mm across and 4.18 mm between pairs. Two Ø0.60 mm non-plated locating holes are 5.78 mm apart and 5.79 mm from the board edge. Check all 12 physical lands for the 16 contacts, including the shared GND and VBUS pairs.
- The GM1 has one exterior and **eight internal contours**: two long slots incorporating the four wire-clip pockets, one short horizontal slot, four separate stabilizer stem openings and the Ø8.60 mm centre window. All three slots are 1.10 mm wide. The six **Ø2.00 mm circular ends are part of the routed contours**. Do not add drill hits, tabs, overcuts or webs there.
- Check the independent **7.00 mm overall** horizontal relief between SW8 (6) and SW22/SW23 (T/Y). Its end centres are at X177.00 and X182.00, both Y−79.65 in the supplied absolute Gerber coordinates. Do not connect it to the long slots.
- The two long slots stop 22 mm short of the rear edge and turn outward above the spacebars. Neither reaches any board edge. Confirm six Ø4.10 mm unplated boss holes and four Ø2.20 mm unplated pin holes (H2/H5/H9/H10). The narrowest pin-to-slot web is nominally 1.18 mm at H9; keep it intact.

## Suggested fabrication note

> One thin, slotted rigid PCB. Fabricate FLAT, 0.6 mm FR-4. Mill three separate internal slots including the six Ø2.00 mm circular ends per GM1. Do not extend to the perimeter, join to mounting holes, drill the ends separately or leave tabs across slots. Please send the routed outline and drill overlay for approval before cutting. Confirm 138 finished Ø3.10 mm plated socket holes and 0.12 mm green mask dams. Keep all four USB shell slots plated. For PCBA, support the centre, wings and spacebars during reflow and rail removal. Add tooling on removable rails only, avoid the antenna and bend areas, separately solder and inspect all four USB shell stakes and ship depanelized. Please send placement proof before assembly. No substitutions or omitted parts without approval.

## JLCPCB references

[PCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities) · [PCBA capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) · [Rails and fiducials](https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order) · [KiCad Gerber and drill export](https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-9) · [BOM](https://jlcpcb.com/help/article/bill-of-materials-for-pcb-assembly) · [CPL](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly) · [File preparation](https://jlcpcb.com/help/article/advice-for-bom-and-cpl-files-preparation)
