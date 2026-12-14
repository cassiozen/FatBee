"""Locate the KiCad installation (libraries and kicad-cli)."""
import os
import shutil

_APP = "KiCad/KiCad.app/Contents"


def share():
    """Directory holding symbols/, footprints/ and 3dmodels/."""
    for d in (os.environ.get("KICAD_SHARE"), os.path.expanduser(f"~/Applications/{_APP}/SharedSupport"),
              f"/Applications/{_APP}/SharedSupport", "/usr/share/kicad"):
        if d and os.path.isdir(os.path.join(d, "symbols")):
            return d
    raise SystemExit("KiCad libraries not found; set KICAD_SHARE to the directory holding symbols/ and footprints/")


def cli():
    exe = shutil.which("kicad-cli") or os.path.join(os.path.dirname(share()), "MacOS", "kicad-cli")
    if not os.path.exists(exe):
        raise SystemExit("kicad-cli not found; put it on PATH")
    return exe
