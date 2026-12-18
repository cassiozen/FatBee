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
| [board.py](board.py) | PCB boundary, internal slots, stabilizer openings and mounting datums. |
| [routes.py](routes.py), [router.py](router.py) | Component placement, hand-routed paths, grid routing and copper exclusions. |
| [build_plate.py](build_plate.py), [build_tray.py](build_tray.py), [soft_arc.py](soft_arc.py) | Switch seats, case, palm rest, support geometry and rear openings. |

KLE coordinates are in key units with Y down. Here X points right, V points toward the USB port, and distances are in millimetres. Key 6 is at `(0, 30.646)`. The plate pitch is 18.05 mm **along the surface**. Switch centres on the flat PCB are developed at a depth of 3.15 mm (2.85 mm assumed gap plus half the 0.6 mm board). Copying the plate's top-view X coordinates into KiCad would misalign the keys.

This is a generator for this 69-key design, not an arbitrary KLE converter. Changing row lengths, widths, column assignments or the splay may also require changes to the mapping, routing and mechanical clearances.

## Build order and checks

1. `build_plate.py` exports the faceplate and spacebar sample, reopens the STEP and meshes, and probes the seats and countersinks.
2. `build_sch.py` generates the schematic. `build_pcb.py` reads its fields and net names, places the parts, routes the board and fills the pours.
3. `checks.py` compares the board with the plate seats, mounting holes and intended nets, then runs KiCad ERC, DRC and schematic parity. The project disables the library-footprint mismatch check because the generator adjusts silkscreen. Other checks include paste, via and copper clearances.
4. `build_fab.py` exports and checks the Gerber ZIP, BOM and component placement file. It also generates the schematic PDF, underside preview and flat board STEP.
5. `build_tray.py` uses that STEP and the faceplate to check support bores, screws, ports and socket envelopes. It probes the exported 3MF for the plate contacts and separate PCB stops. In `tray.json`, `pcb_rev` identifies the mounting pattern, `tray_rev` the print revision.
6. `check_reliefs.py` checks the stops and screw necks against the KiCad back courtyards and the **actual Gerber ZIP**. It matches via centres to the plated drills and requires 1 mm from each support edge to the full via copper ring, even under solder mask. It checks the routed slots, circular ends, drills and continuous end bands with two cutter diameters. `battery_fit.py` checks a nominal cell, connector and lead envelope.

If a switch or via moves, recheck `ALTERNATES`, `SHARED_LANDS` and `PIN_KEYS` in `build_tray.py`. Shared offsets are relative to the first key in each group. No socket's path to its assigned stop may cross a relief. The generator checks at least 12 mm between PCB stop centres and a socket-to-stop distance under 13 mm. Only `K` is exempt: the cell is directly underneath, so the nearest stop must be within 21 mm. These are layout limits, not a load test.

Tray 1.4 centres the 40 × 34 mm bay on the reference pack at `(49.5, −1)`. The column and foot solids must clear the bay and its rail by at least 0.5 mm. The 9 mm rear opening is centred at X = 64, beside SW26 (`O`). `battery_fit.py` checks at least 1 mm of clearance around the swept lead envelope as it loops around SW12 (`0`) to J2.

The local seat and tray JSON, intermediate meshes, flat PCB STEP/DXF, assembly drawing and battery clearance model are build products, not separate designs. They are ignored by Git. The layout and assembly illustrations are static; refresh them separately if geometry changes. Timestamps and KiCad identifiers can differ between runs, so compare dimensions, netlists and manufacturing geometry rather than archive hashes alone.

For an optional travel check, download [the reference Choc stabilizer STEP](https://github.com/koktoh/keyswitch_model/blob/2b6bcfac0032f1547e27b18b9a897e065e544b37/stabilizer/choc/step/stabilizer_2u.step) and run this after the main build:

```sh
uv run --python 3.11 gen/check_stabilizers.py /path/to/stabilizer_2u.step
```

The community model is not bundled. These are nominal clearance checks, not measurements of actual switch fit, solder strain or reliability.

## PCB bearing angles

Use the stop's own **flat PCB X** after rotating the key-local offset, not the switch centre or world X. The 0.6 mm board's neutral radius is 201.113 mm. The first 10 mm on either side of the ridge are flat. Beyond that, divide the remaining developed distance by the neutral radius to get the tilt in radians, capped at the wing angle (5.610°). Left is negative, right positive.

| Bearing on tray 1.4 | Flat X (mm) | Normal tilt at centre |
|---|---:|---:|
| Left spacebar | −28.522 | −5.277° |
| F / V | −26.763 | −4.776° |
| 5 | −25.205 | −4.332° |
| H9 shoulder | −23.532 | −3.855° |
| T / G | −13.431 | −0.977° |
| N | 13.231 | 0.921° |
| Right spacebar | 17.599 | 2.165° |
| 7 | 19.494 | 2.705° |
| H10 shoulder | 20.802 | 3.077° |
| J | 26.100 | 4.587° |

These ten faces follow the offset curve across their width. The outer edge of the left spacebar stop reaches the straight wing. The four locating pins above their shoulders remain vertical. `PCB_GAP` is 0.25 mm along the normal, plus clearance for the deepest assigned seat. The flatter spacebar planes need an additional `R × (1 − cos(Δangle))` (about 0.023 mm) beyond their recess, where `R` is the plate radius.

The bend across a 3.7 mm stop is only about 0.009 mm deep. The generator refines these surfaces before exporting and checks the 3MF against the section to within 0.001 mm. That is a file check, not a printing tolerance or a prediction of how the slotted board will bend. Don't increase stop height to force the board into shape.
