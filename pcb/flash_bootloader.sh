#!/bin/sh
# One-time flash of a UF2 bootloader over SWD (J3).  UNTESTED on hardware.
# This erases the entire chip. Only use a bootloader image verified for this board.
# Needs pyocd and a probe that follows the target voltage: a blank module runs VDD at 1.8 V.
set -eu
if [ "$#" -ne 2 ] || [ "$1" != --erase ] || [ ! -f "$2" ] || [ ! -s "$2" ]; then
    echo "usage: $0 --erase <bootloader_with_softdevice.hex>" >&2
    exit 2
fi
HEX="$2"
command -v pyocd >/dev/null || { echo "pyocd not found (pipx install pyocd)" >&2; exit 2; }
echo "Erasing the connected nRF52840 and installing $HEX" >&2
pyocd erase --chip -t nrf52840
pyocd flash -t nrf52840 "$HEX"
pyocd reset -t nrf52840
echo "done: double-tap RESET, a UF2 drive should mount over USB"
