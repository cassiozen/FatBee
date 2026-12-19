# <picture><source media="(prefers-color-scheme: dark)" srcset="images/logo-dark.png"><img src="images/logo.png" width="80" valign="middle" alt="" /></picture> Fat Bee

**Fat Bee** is a compact mechanical keyboard that takes a gentle, scientific approach to ergonomics without making you relearn how to type.

<p align="center" width="100%">
  <img src="./fatbee.png" width="900" alt="Matte black FatBee from the typist’s viewpoint, showing the shallow V layout, split spacebars and full-width palm rest" />
</p>

## What?

Ergonomic keyboards work. Yet, most people won't use them because they look and feel intimidating.

Fat Bee goes after four causes of strain, each with a small change:

- **Bent wrists** (ulnar deviation) → a gentle 15° split
- **Twisted forearms** (pronation) → progressive tenting up to 5° per side
- **Wrists bent upward** (extension) → a built-in palm rest and low rear angle
- **Hunched shoulders** → alphas centered in front of you, not off to the left

None of these changes is big enough to make you relearn how to type. But together, they add up to a keyboard that delivers meaningful ergonomic benefits.

https://github.com/user-attachments/assets/dfc12399-5ba2-4ae7-ae2f-eb82c90d32e5


## A bigger B. Not a bigger learning curve.

<img align="left" src="images/which-hand-types-b.svg" width="28%" alt="A wider orange B key bridges the split between V and N above the two spacebars." />

You're technically supposed to type `B` with your left hand.<br />But habits are habits.

A slightly wider B key bridges the two halves of FatBee, making room for the split without leaving a gap (or asking you to change which hand you&nbsp;type&nbsp;B&nbsp;with.)

<br clear="all" />

## Specs

| Feature | Details |
|---|---|
| Compact Layout | 69 keys, with a five-key function cluster on the left instead of a full function row |
| Key pitch | 18.50 mm along each row, 18.05 mm between rows, measured on the curved plate |
| Low-profile Switches | Kailh Choc V1, hot-swappable |
| Connectivity | USB-C and Bluetooth Low Energy |
| Battery | Protected single-cell LiPo, onboard USB charging |
| Controller | Raytac MDBT50Q-1MV2 (nRF52840) |

## Building your own

1. [Print the case and test the fit](3d_print/README.md). Try the switch clip and spacebar samples before printing the two full-size parts.
2. [Plan the first flash](pcb/README.md#first-flash) before closing the case. A blank module needs an SWD programmer. USB updates require a compatible bootloader.
3. [Assemble the keyboard](3d_print/README.md#assembly). The plate screws into the tray, not into the thin PCB.

Want to change the layout? Open [keyboard-layout.json](keyboard-layout.json) in [Keyboard Layout Editor](https://www.keyboard-layout-editor.com/), then [rebuild the design](gen/README.md). The same layout drives both the PCB and the faceplate.

## Name and images

The "FatBee" name, logo and all images in this repo are free to use, including commercially. No permission or attribution needed.

## License

[CERN Open Hardware Licence Version 2 – Permissive (CERN-OHL-P v2)](LICENSE).
