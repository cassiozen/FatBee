# Printing and assembling FatBee

There are **two parts**. The switches clip into the curved faceplate. The palm rest, battery bay, locating pins and screw bosses are all part of the lower tray.

| Part | Print mesh | CAD | Overall size in mm |
|---|---|---|---|
| Faceplate 1.17 | [3MF](faceplate.3mf) | [STEP](faceplate.step) | 305.6 × 131.01 × 18.73 |
| Tray 1.13 | [3MF](tray.3mf) | [STEP](tray.step) | 315 × 211.72 × 29.08 |
| Switch clip sample | [STL](switch-fit-test.stl) | | 22 × 22 × 2.4 |
| Optional spacebar sample | [STL](spacebar-fit-test.stl) | | 40 × 22 × 1.1 |

Use **faceplate 1.17 and tray 1.13** with [PCB 2.5](../pcb/README.md). The [assembly STEP](assembly.step) shows the two printed solids together for inspection, not a third part to print.

**Reprint both parts together.** The flange is now 6.0 mm deep instead of 3.8 mm. Tray 1.13 lowers the matching ledge by 2.2 mm without moving the switches, PCB stops or screw bosses. The new faceplate won't seat on tray 1.12. Don't use screws to pull it down.

Tray 1.13 retains the raised palm rest from 1.12. At 80 mm either side of centre, the surface slopes up 8.3° toward the keys and ends about 6.6 mm above the faceplate. The gap to the key tops depends on your caps. The footprint, 2.19° front tilt per wing and 8 mm rear lift are unchanged.

![Earlier case profile with a lower palm rest](../images/profile.png)

## Before the full print

Print the [switch clip sample](switch-fit-test.stl) at 100% in millimetres, **recess up**. The 13.8 × 13.9 mm opening widens by 1.5 mm on each clip side underneath. Each recess is now 12.7 mm long, stopping 0.6 mm short of each end of the opening. Look for two flat **1.10 mm thick** shelves, with the full 2.4 mm rib at the top and bottom of the opening. Only the spacebars have a surrounding recess for the stabilizers.

Use 0.10 mm layers for the flat sample and check the preview: coarser layers may round the shelves back to 1.20 mm. Insert a Choc V1 switch from the flat side with its clips facing the shelves. Check that it seats flush, both clips snap under the lip and a gentle pull on the housing doesn't lift it out.

If printing the full plate at an angle, repeat the sample at that angle with the same layer height and supports. Check the slicer's layer preview for unsupported overhangs or support material filling the step. Don't force the switch or scale the keyboard to correct the fit.

For the [spacebar sample](spacebar-fit-test.stl), print flat with the wire channel up. The switch and stabilizers share a 1.10 mm seat. Only the separate wire channel is thinner, at 1.00 mm. Fit a switch and a pair of Choc stabilizers on 24 mm centres with the wire toward the rear, then install your 2.25U keycap. Check that the key returns after a press at either end. The stabilizer housings have only 0.05 mm nominal clearance per side across their width.

The pitch measured along the plate is **18.50 mm along each row and 18.05 mm between rows**. A 16.50 × 16.50 mm CFX cap leaves a nominal 2.00 mm side gap and 1.55 mm front-to-back gap on a regular 1U grid. Projecting rectangular CFX skirts 1 mm above the seats gives minimum gaps of about 1.41 mm at R/T, 1.64 mm at Y/U, 1.72 mm at F/G and H/J, and **0.75 mm at T/Y**, the tightest pair.

Rectangular 17.5 × 16.5 mm skirts overlap in projection at T/Y. Check both keys through their full travel before fitting the rest of the caps. Actual taper and corner radii matter. Two 40.06 × 16.5 mm spacebars leave about 3.49 mm between them. The sample doesn't test spacing between keys.

## Slicing

The 3MF files contain full-scale meshes in assembly coordinates. They don't include a printer profile, supports or toolpaths. Import each part separately and use your own printer and material settings. The contrasting colours in the illustrations distinguish the parts; both can be printed in black.

- **Check usable build volume**, including height, clamps, excluded areas, brim and supports. Keep scale at 100%. If a part won't fit, try standing it on the rear edge with the long axis diagonal across the bed. In that orientation the tray needs about 212 mm of vertical travel before any extra clearance. If it still doesn't fit, use a larger printer or a print service.
- **Choose orientation for the surfaces that matter.** If the tray fits flat, print it inside up so the PCB stops grow from the floor. Preview the overhangs, first-layer contact and support removal. A rear-edge-down print starts on small separated patches and needs good adhesion and lateral support, including under the posts. The plate's curved top and underside aren't flat bed faces.
- Keep seams and support scars off the palm surface and bearing ledge. Keep supports removable from the switch shoulders, stabilizer slots, blind pilots and rear ports. The plate has 2.4 mm ribs and a 6.0 mm perimeter flange below the smooth top, except at the port openings.
- Check for warping before assembly. The tray sits directly on a flat desk without feet. The rear rises under the USB port, but the front and the area beneath the battery should not rock.

## Hardware

- 69 Choc V1 switches and matching caps, including two 2.25U spacebars with stabilizer mounts 12 mm either side of the switch. Left Ctrl and Alt are 1.25U, left Cmd is 1.5U, right Cmd is 1.25U and Opt is 1U. The PCB BOM includes **sockets**, not switches.
- Two sets of Choc V1 stabilizers with 24 mm stem spacing. The sample and clearance checks use [this community reference model](https://github.com/koktoh/keyswitch_model/blob/2b6bcfac0032f1547e27b18b9a897e065e544b37/stabilizer/choc/step/stabilizer_2u.step), not a manufacturer tolerance drawing.
- Six **1.6 × 8 mm self-tapping screws for plastic**, 90° countersunk flat heads, 3.0 mm head diameter. Length includes the head. Check your fastener drawing against the 2.0 mm through holes, 3.3 mm countersinks and 1.25 × 7 mm pilots. Confirm the recommended pilot for the filament. No inserts.
- For wireless use, a protected single-cell LiPo. See below.

![Faceplate underside and tray with plate supports, PCB stops and battery bay](../images/supports.png)

## PCB support and switch changes

The six screw bosses and five tall tips support the **faceplate**. The 38 shorter posts and the shoulders on the four pins and centre post limit **downward PCB flex**. The stops follow the [nominal curve of the PCB](../gen/README.md#pcb-bearing-angles) at each support, with a 0.25 mm gap plus allowance for recessed seats. Keep the faces clean. Don't sand them level or fill the gap with shims.

Most short posts serve one or two sockets. Check fit and flex especially where three sockets share a post: `1`, `2` and `Q` on the left, and right bracket, backslash and Enter on the right.

The stop faces bear on laminate beside the sockets, clear of solder joints and the full copper rings of tented vias. The layout reserves at least 1 mm to the nearest via ring on PCB 2.5. Recheck this clearance before using a rerouted board.

Stops beside `0`, `O`, `P`, `L` and `J` surround the battery bay. **K is directly over the cell and has no local stop.** Never use the cell as backing.

The stops don't restrain upward movement or directly support socket housings. **Remove the tray for switch changes** on this prototype. Disconnect USB and the battery, release both clips and pull along the switch axis. Replace one switch at a time, supporting the socket back by hand during insertion.

## Battery

The reference pack is the [Adafruit 1578](https://www.adafruit.com/product/1578), a protected 500 mAh 3.7 V LiPo, 36 × 29 × 4.75 mm, with a two-pin JST-PH plug. The pack isn't part of the PCB assembly order.

![Battery location and lead path through the rear gap of the bay](../images/battery.png)

1. With USB and the cell disconnected, centre the reference pack flat in the **40 × 34 mm** bay. With the rear ports at the top, leave 2 mm on each side and 2.5 mm front and rear. Use removable battery adhesive up to 0.5 mm thick. Don't clamp or compress the cell.
2. Pass the leads through the **9 mm opening** to the right of the `O` stop (SW26). Let them rise with the tray floor as they loop around the right of the `0` stop (SW12). Approach J2 from the right, parallel to the PCB. Keep clear of the posts, solder joints and charger. The model uses about 79 mm of the specified 102 mm lead. Check actual slack and leave room to unplug it.
3. **Check polarity with a meter before connecting.** J2 pin 1 (`+`, toward the rear) is battery positive; pin 2 is ground. Keyed JST-PH plugs are sold wired both ways. Don't connect a reversed or uncertain pack.

For a substitute, stay within **36 × 30 × 5 mm** including protection and wrap. Wider packs that fit tray 1.3 may not fit this tray. Use a protected 1S pack rated for at least 120 mA charging. Recheck lead routing, connector clearance and the cell maker's expansion allowance. The reference installation has about 3.30 mm of nominal space above the cell after reserving room for the sockets. This is a CAD estimate.

## Assembly

1. Clear support material. Test the empty plate and tray together. The perimeter ledge, six screw bosses and five support tips should meet without force. Check USB and power-switch access.
2. With the battery disconnected, [program and test the controller](../pcb/README.md#first-flash) before final assembly. The tray has underside openings for reset and SWD; the slide switch is accessible through the rear wall.
3. [Trial-form the PCB](../pcb/README.md#forming-and-fit) before installing it. The screws and switches are not forming tools. Fit the stabilizers with the wire toward the rear. Support the backs of the sockets during insertion so a bent pin cannot push a socket off its pads. Dry-fit the populated assembly without the battery or screws. The plate should settle fully without rocking or forcing the board down. Check for high spots, print debris and contact with components, especially near the slots and spacebars.
4. With USB unplugged and the switch off, install the battery if used. Check polarity, plug it in and lower the assembly straight onto the posts, keeping the leads clear. Six bosses go through the large holes, four pins through smaller holes, and the centre post through the round window between the spacebars.
5. Start all six screws from above, perpendicular to their local wing. Tighten gently by hand in alternating pairs. Stop when the heads seat. **Install H3 before fitting the left Shift cap.** The screws seat the plate on the bosses; they shouldn't clamp the PCB.
6. Fit the caps last. Check full travel and return, especially R/T/Y/U, G/H/B and both ends of each spacebar. To open the case, unplug USB, switch off, remove the obstructing keycaps and lift the plate only enough to disconnect the battery.

The solid and mesh checks don't account for printed tolerances or the stiffness of an assembled board. Treat this as a prototype fit test.
