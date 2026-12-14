# Fat Bee 🐝

## A familiar keyboard with unfamiliar comfort

<p align="center" width="100%">
  <img src="./fatbee.png" width="930" alt="Matte black FatBee seen from the typist’s perspective, with orange Escape and arrow keys, a shallow V layout, split spacebars and a full-width palm rest" />
</p>

**Fat Bee** is a compact mechanical keyboard that takes a gentle approach to ergonomics without making you relearn how to type.

> **Prototype status:** The earlier soldered 0.6 mm PCB was built and bent successfully. This hot-swap revision with an onboard controller has passed design checks but hasn't been built or tested yet. The desk images are visualizations, not photos of a working unit. ZMK firmware isn't included yet.

## What?

The keyboard layout we use today dates back to the typewriters of the 1800s. That's a long time to build up muscle memory.

Modern ergonomic keyboards try to fix that, but many go too far. Curved key wells, columnar layouts, and deep splits can help *if* you’re willing to adapt. Most people aren't.

**Fat Bee bridges the gap between comfort and familiarity.**
It's the kind of keyboard you can sit down at and just start using — whether you hunt and peck, type with two fingers, or mastered touch typing in high school.

## Gallery

<p align="center" width="100%">
  <img src="images/morning.jpg" width="930" alt="Visualization of FatBee on a felt desk mat in morning light" />
</p>

![The 69-key layout seen from above, showing the angles of the wings and centre keys](images/layout.png)

## Building your own

Use **PCB 1.9, faceplate 1.3 and tray 1.2** together. The mounting pattern is unchanged from tray 1.2, but the four inner switch seats have moved.

1. [Review the electronics and parts](pcb/README.md). Start with a [bare-board order](pcb/JLCPCB.md) to test the bend before paying for assembly.
2. [Print the case and test the fit](3d_print/README.md). Try the small spacebar sample before printing the two full-size parts.
3. [Plan the first flash](pcb/README.md#first-flash) before closing the case. A blank module needs an SWD programmer. USB updates require a compatible bootloader.
4. [Assemble the keyboard](3d_print/README.md#assembly). The plate screws into the tray, not into the thin PCB.

Want to change the layout? Open [keyboard-layout.json](keyboard-layout.json) in [Keyboard Layout Editor](https://www.keyboard-layout-editor.com/), then [rebuild the design](gen/README.md). The same layout drives both the PCB and the faceplate.

## FatBee's Characteristics

### 👐 Gently split layout

The two sides turn out by 6.75° each, so your hands can follow the angle of your forearms. T/G and Y/H turn by just 3.2°, with 6 and B straight down the middle.

### 🏕️ Progressive tenting

The centre sits 12.7 mm higher than the outer edges. A gentle curve takes you from the level centre to a 5.61° slope on each wing, so your palms don't have to turn quite as far down.

### 🛏️ Built-in palm rest

The palm rest follows the tent of the keys and slopes down toward the desk. It's part of the lower tray, so there's no separate piece to slide away from you.

### 🧲 Centralized alphas

Centre the keyboard in front of you and the letters are centred too. You don't have to scoot the whole thing over to make room for the arrow keys.

## The control cluster you didn’t know you needed

While redesigning the layout, something unexpected happened.

By centering the keys and adjusting row spacing, we created a weird little negative space on the left. Instead of ignoring it, we gave it five keys. Here's the idea for the keymap:

- **Escape**, aligned with the number row, leaving room for a dedicated grave/tilde key
- **Fn key + 3 utility buttons**:
  - Volume up (tap), volume down (Fn+tap)
  - Brightness up/down
  - App switcher (like Cmd+Tab / Shift+Cmd+Tab)

## Specs

| | Current design |
|---|---|
| Layout | 69 keys, number row, arrow cluster, two 2.5u spacebars |
| Switches | Low-profile Kailh Choc V1, hot-swappable |
| Controller | Onboard Raytac MDBT50Q-1MV2 (nRF52840) |
| Connectivity | USB-C and Bluetooth Low Energy |
| Battery | Protected single-cell LiPo, onboard USB charging |
| PCB | One 0.6 mm, two-layer FR-4 board, formed once during assembly |
| Case | Two printed parts, about 303 × 210 mm overall |
| Firmware | ZMK planned; requires a FatBee-specific board definition |

## Inspiration

- **Apple keyboards** – Subtly decreasing row stagger (between rows R2 and R3) since forever. Probably for style. Still, it adds up – used on FatBee.
- **[Jones layout](https://github.com/jpskenn/Jones)** – Combines centralized alphanumerics with non-staggered rows R2-R3.
- **[Logitech Wave](https://www.logitech.com/en-us/products/keyboards/wave-keys.html)** - Despite feeling mushy and cheap, it does deliver great ergonomic improvements while still looking familiar.

## License

[CERN Open Hardware Licence Version 2 – Weakly Reciprocal (CERN-OHL-W v2)](LICENSE).
