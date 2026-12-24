# Rebuilding FatBee

You can [print the parts](../3d_print/README.md) or [order a board](../pcb/JLCPCB.md) without running any of this. Use these scripts if you want to change the design or check how the files were made.

The editable sources are [keyboard-layout.json](../keyboard-layout.json), the Python generators here, and the [project footprints](../pcb/fatbee.pretty/). The KiCad project is included so you can inspect it directly. Regeneration overwrites the schematic, board, project settings, fabrication files and printed parts. Save any manual edits first.

## Requirements

- KiCad **10** with the standard symbol, footprint and 3D model libraries, `kicad-cli`, and the KiCad Python bindings (`pcbnew` and NumPy). The reference build uses KiCad 10.0.8 on macOS.
- [uv](https://docs.astral.sh/uv/) for Python 3.11 and the mechanical scripts' inline dependencies, including CadQuery 2.6.1 and trimesh 5.2.4. The first run may download packages.
- A POSIX shell. Start from a clean checkout and close the KiCad project before rebuilding.

From the repository root:

```sh
./gen/build.sh
```

On macOS the script looks for `KiCad/KiCad.app/Contents` in `~/Applications` and `/Applications`. Set `KICAD` to that `Contents` directory for a custom install. On other systems, put `kicad-cli` on `PATH` and set `KICAD_PYTHON` and `KICAD_SHARE` if `python3` and `/usr/share/kicad` aren't the correct paths.

Unless `KICAD_CONFIG_HOME` is set, the build uses temporary library tables from the KiCad installation. If you supply your own configuration, make sure KiCad 10 can resolve the standard libraries. Don't disable assertions: the geometry checks use them.

## Where to make changes

| Source | Responsibility |
|---|---|
| [layout.py](layout.py) | Decode the root KLE file, map keys to row/column identities, and assign switch references. |
| [progressive.py](progressive.py) | Shared curved section, seat recesses and projection onto the PCB neutral layer. |
| [design.py](design.py) | Revision identifiers, pin assignments, netlist, BOM and part numbers. |
| [ebyte.py](ebyte.py) | Generates the project symbol and footprint for U1 from the [E73-2G4M08S1C manual, §3](https://jlcpcb.com/api/file/downloadByFileSystemAccessId/8612736116701077504). Edit this script and `design.py`, not the generated libraries. |
| [board.py](board.py) | PCB boundary, internal slots, stabilizer openings and mounting datums. |
| [routes.py](routes.py), [router.py](router.py) | Component placement, hand-routed paths, grid routing and copper exclusions. |
| [build_plate.py](build_plate.py), [build_tray.py](build_tray.py), [soft_arc.py](soft_arc.py) | Switch seats, case, palm rest, support geometry and rear openings. |

KLE coordinates are in key units with Y down. Here X points right, V points toward the USB port, and distances are in millimetres. Key 6 is at `(0, 30.646)`. The pitch **along the plate surface** is 18.50 mm along each row and 18.05 mm between rows. `layout.py` expands the original square KLE grid in each cluster's local X direction about `(0, 0)`. This preserves the splay, row heights, inner key angles and level 6/B spine. KLE's square-grid preview doesn't show the wider spacing.

The KLE offsets are along each splayed row (millimetres divided by 18.50). Tab through R move 0.50 mm right, U through backslash 1.45 mm left, and Caps through F and J through Enter 0.85 mm inward. Relative to PCB 2.3, that's 0.25 mm inward for all four groups plus another 0.25 mm for Tab through R. T, Y, G and H stay fixed. Y retains its earlier 1.20 mm leftward shift: its 3.2° yaw rather than 6.75° requires both local X and Y offsets. H's relative Y offset cancels that adjustment.

Left Shift through V, N through right Shift and the three bottom arrows move inward by 0.50 mm. B and the brightness key stay fixed. The arrow alignment check measures Up relative to Down in the right wing's local frame.

Switch centres on the flat PCB are developed at a depth of 3.15 mm (2.85 mm assumed gap plus half the 0.6 mm board). Copying the plate's top-view X coordinates into KiCad would misalign the keys.

This is a generator for this 69-key design, not an arbitrary KLE converter. Changing row lengths, widths, column assignments or the splay may also require changes to the mapping, routing and mechanical clearances.

## Build order and checks

1. `build_plate.py` exports the faceplate, switch clip sample and spacebar sample, reopens the STEP and meshes, and probes the seats, clip shoulders, pocket walls and countersinks.
2. `ebyte.py` generates the E73 libraries. `build_sch.py` generates the schematic. `build_pcb.py` reads its fields and net names, places the parts, verifies the mirrored pad rows, routes the board and fills the pours.
3. `checks.py` compares the board with the plate seats, mounting holes and intended nets, then runs KiCad ERC, DRC and schematic parity. The project disables the library-footprint mismatch check because the generator adjusts silkscreen. Other checks include paste, via and copper clearances.
4. `build_fab.py` exports and checks the Gerber ZIP, BOM and component placement file. It also generates the schematic PDF, underside preview and flat board STEP.
5. `build_tray.py` uses that STEP and the faceplate to check support bores, screws, ports, socket envelopes and U1 clearance. It probes the exported 3MF for the plate contacts and separate PCB stops. In `tray.json`, `pcb_rev` identifies the mounting pattern (still 2.4 for PCB 2.5), `tray_rev` the print revision.
6. `check_reliefs.py` checks the stops and screw necks against the KiCad back courtyards and the **actual Gerber ZIP**. It matches via centres to the plated drills and requires 1 mm from each support edge to the full via copper ring, even under solder mask. It checks the routed slots, circular ends, drills and continuous end bands with two cutter diameters. `battery_fit.py` checks a nominal cell, connector and lead envelope.

Faceplate 1.17 keeps the 13.8 × 13.9 mm switch opening (`layout.CUT`). The underside cutter for regular switches spans 16.8 × 12.7 mm (`CLIP_SPAN` × `CLIP_LENGTH`), restoring 0.6 mm of full web at each end of the two side recesses compared with 1.16. The shelves remain 1.10 mm thick (`STOCK`) and the upper spotface across the bend stays 16.8 × 16.0 mm. Each spacebar retains a shared recess for the switch and both stabilizers, with 1.00 mm left over the wire channel (`WIRE_SKIN`). The plate and both fit samples use the same switch cutter.

The 2.1 mm post contact depth (`CONTACT`) is independent of the 2.4 mm ribs (`WEB`). The 6.0 mm flange (`RIM`) extends down from the same curved top as the ribs. Tray 1.13 uses that depth only at the matching ledge, 2.2 mm deeper than tray 1.12. The PCB stops and screw bosses are unchanged. H3, H4 and H7 follow the Shift row. H9 moved 0.30 mm inward along the left wing to clear R.

If a switch or via moves, recheck `ALTERNATES`, `SHARED_LANDS` and `PIN_KEYS` in `build_tray.py`. Shared offsets are relative to the first key in each group. No socket's path to its assigned stop may cross a relief. The generator checks at least 12 mm between PCB stop centres and a socket-to-stop distance under 13 mm. Only `K` is exempt: the cell is directly underneath, so the nearest stop must be within 21 mm. These are layout limits, not a load test.

Tray 1.9 moves both `PALM` boundaries in `soft_arc.py` 2 mm towards the typist, preserving the 74.8 mm centre depth. `side_inset` is 2.4 mm per side at the corner tangency.

Tray 1.11 adds 2.5 mm per side to the tray and palm rest. `build_tray.HALF_WIDTH` includes the 4.7 mm side margin. `soft_arc.REAR_OFFSET` stays at 2.2 mm, and the rear corner radius grows with the side margin to preserve the overall depth.

Tray 1.12 increases `PALM["rise"]` from 2.6 to 7.6 mm above the tray lip and `nose_height` from 7.6 to 10.1 mm. Raising the front by half as much as the key side keeps the front-to-back slope at 8.26° at X = ±80 mm, up from 6.38°. The lip is 0.7 mm below the faceplate. Where the sloping palm surface meets the key-side roundover, it sits about 6.6 mm above the local faceplate.

The front V retains 40% of the faceplate height profile (`nose_tent`). Before rounding, its height above the desk is `nose_height` plus that share of the local tent rise: 15.18 mm at the centre and 12.88 mm at X = ±80 mm. Straight front-to-back sections gradually reduce the wing tilt from 5.46° at the keys to 2.19° at the front.

The rear underside follows the faceplate's flat centre, curved transitions and straight wings at a vertical offset of 14.6 mm. `ARCH["rise"]` sets the centre lift (8 mm). Each wing blends into the desk over a 20 mm landing. The lift starts behind the battery rail at Y = 20 and reaches full height at Y = 56. `build_tray.py` compares the exported meshes along the rear rim, before the landings.

The tray centres the 40 × 34 mm bay on the reference pack at `(50.7, −1)`. The column and foot solids must clear the bay and its rail by at least 0.5 mm. The 9 mm rear opening is centred at X = 65.2, beside SW26 (`O`). `battery_fit.py` checks at least 1 mm of clearance around the swept lead envelope as it loops around SW12 (`0`) to J2.

The local seat and tray JSON, intermediate meshes, flat PCB STEP/DXF, assembly drawing and battery clearance model are build products, not separate designs. They are ignored by Git. The layout and assembly illustrations are static; refresh them separately if geometry changes. Timestamps and KiCad identifiers can differ between runs, so compare dimensions, netlists and manufacturing geometry rather than archive hashes alone.

For an optional travel check, download [the reference Choc stabilizer STEP](https://github.com/koktoh/keyswitch_model/blob/2b6bcfac0032f1547e27b18b9a897e065e544b37/stabilizer/choc/step/stabilizer_2u.step) and run this after the main build:

```sh
uv run --python 3.11 gen/check_stabilizers.py /path/to/stabilizer_2u.step
```

The community model is not bundled. These are nominal clearance checks, not measurements of actual switch fit, solder strain or reliability.

## PCB bearing angles

Use the stop's own **flat PCB X** after rotating the key-local offset, not the switch centre or world X. The 0.6 mm board's neutral radius is 206.608 mm. The first 10 mm on either side of the ridge are flat. Beyond that, divide the remaining developed distance by the neutral radius to get the tilt in radians, capped at the wing angle (5.463°). Left is negative, right positive.

| Bearing on tray 1.13 | Flat X (mm) | Normal tilt at centre |
|---|---:|---:|
| Left spacebar | −28.946 | −5.254° |
| F / V | −26.630 | −4.612° |
| 5 | −25.756 | −4.369° |
| H9 shoulder | −23.830 | −3.835° |
| T / G | −13.735 | −1.036° |
| N | 13.195 | 0.886° |
| Right spacebar | 18.023 | 2.225° |
| 7 | 20.045 | 2.786° |
| H10 shoulder | 20.157 | 2.817° |
| J | 26.297 | 4.520° |

These ten faces follow the offset curve across their width. The outer edge of the left spacebar stop reaches the straight wing. The four locating pins above their shoulders remain vertical. `PCB_GAP` is 0.25 mm along the normal, plus clearance for the deepest assigned seat. The flatter spacebar planes need an additional `R × (1 − cos(Δangle))` (about 0.022 mm) beyond their recess, where `R` is the plate radius.

The bend across a 3.7 mm stop is only about 0.009 mm deep. The generator refines these surfaces before exporting and checks the 3MF against the section to within 0.001 mm. That is a file check, not a printing tolerance or a prediction of how the slotted board will bend. Don't increase stop height to force the board into shape.
