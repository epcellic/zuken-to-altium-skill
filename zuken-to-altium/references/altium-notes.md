# Altium notes

Proven with Altium Designer 20.2.6.

## How the output is built

- Altium opens an ASCII PcbDoc directly. `altium.py` writes one; `assets/altium_template.txt` supplies generic board settings and rules.
- The board outline's lower-left corner goes to (1000, 1000) mil.
- Copper layers: `TOP`, `MID1`…, `BOTTOM`. Tracks and arcs stay editable; areas become solid regions.
- Round and rectangular pads become real pads. Other shapes become a small pad plus a region.
- Rounded corners and arcs inside areas become short straight segments.

## Traps

- **Mask mode `None` is ignored.** Altium turns it into `Rule`. Set the expansion manually on every pad, and use a large negative value to close an opening that a separate region supplies.
- **Vias** are tented with a -40 mil manual expansion.
- **Saving back to ASCII from a script** opens a dialog that blocks it. Save binary only.
- **The script object counter** misses some regions, arcs and tracks. Pads, vias, components and nets are reliable.
- **Starting `X2.EXE` while Altium is open** runs the script in that session.
- Keep the Altium script's paths short and plain English; `altium_save.ps1` uses its own temp folder for that.
