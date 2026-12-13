---
name: zuken-to-altium
description: Convert a Zuken board database (binary .pcb from CR-5000, CR-8000 or Board Designer) into an Altium Designer PcbDoc, or inspect what such a file contains, without a Zuken licence. Use whenever the user wants to open, view, edit, convert or import a Zuken PCB in Altium (AD), has a .pcb that only Zuken Board Viewer opens, or asks to parse or reverse-engineer a Zuken file, even if they do not name the format. Not for CADSTAR, PADS, Protel or P-CAD .pcb files, Gerber viewing, or Altium-to-Zuken.
metadata:
  short-description: Convert Zuken PCB files to Altium Designer
---

# Zuken to Altium

Turn a binary Zuken `.pcb` into a PcbDoc, and be honest about what did not convert.

The format is private. The decoder was worked out from **one** 18-layer board and its panel file, so expect a new board to contain something it has not seen. The main danger is a board that looks right but is not: one unknown pad shape once dropped 68 solder-paste openings and passed every check. So when the scripts stop on something unknown, decode it; do not bypass the error.

## Before converting

- **Is there an easier way?** If the user can reach whoever designed the board, Altium's CR-5000 importer reads Zuken ASCII exports (`.pcf` + `.ftf`). That is more reliable than this skill. Mention it once, then carry on.
- **Is it this format?** A Zuken database starts with bytes `00 8F C3 90`. Other `.pcb` files (PADS, Protel, P-CAD) do not. The `.rul` and `.mrl` files share those bytes but are not supported.
- The user's files are the only source. Work on copies and never overwrite them.

Needs Python 3.9+ with `shapely` (`pip install shapely`). Altium Designer on Windows is needed only for step 3.

## Steps

### 1. Inspect

```
python scripts/zuken2altium.py inspect board.pcb
```

Check that the copper layers are complete and in order. If a role shows `MISSING`, the company uses different layer names: copy `assets/profile.json`, add the name, and pass `--profile`. Look at "other layers holding graphics" for anything that sounds like milling, slots or cut-outs, because an unmapped one means a missing hole in the board.

### 2. Convert and check

```
python scripts/zuken2altium.py convert board.pcb out_ascii.PcbDoc --report report.json
```

Exit code 2 means something is not understood. Read [references/extending.md](references/extending.md) and fix the decoder.

Judge each part of the output:

| Output | What it means |
|---|---|
| open nets | Should be none. Unused corner or thermal pads are the usual innocent cause; confirm each one. |
| different nets touching | A net tie (transformer winding, kelvin source pad) or a decoding error. Ask: is it deliberate in this circuit? Altium reports these as shorts. |
| pads with no paste opening | Test points and fiducials are normal. Component pads are not: check the decoder before blaming the source. |
| `NOT converted` | Copper missing from the result. Tell the user. |
| `numbered in order` | Those pin names are invented. Tell the user. |

### 3. Save as a normal PcbDoc

```
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/altium_save.ps1 -Ascii out_ascii.PcbDoc -Out board.PcbDoc -Altium "<path to X2.EXE>"
```

Find `X2.EXE` in the Altium install folder. The script stops if Altium is already running, because starting it again would act inside the user's own session; do not close their Altium. The fallback is for the user to open the ASCII file and save it, which works directly.

Afterwards only close the Altium process the script reports, never every `X2.EXE`.

Compare the log with step 2: vias, pads, components and nets should match. Altium's unrouted total should be explained by the open nets. It counts regions, arcs and tracks low, so do not use those.

### 4. Look at it

Counts cannot show a rotated footprint. View both sides in Altium (a screenshot is enough) and compare with Zuken Board Viewer, Gerbers or a photo if any exist.

## Reporting to the user

Say what was verified, what was not, and what did not convert. Include every `WARNING` line. These always apply:

- Copper areas are fixed shapes and do not repour.
- Layer thickness, dielectric and design rules are placeholders.
- Each via has one diameter on every layer.
- No 3D bodies and no documentation layers.
- Fit for viewing, probing and debugging. Not for ordering boards or a stencil until compared with Gerbers.

## More detail

- [references/zuken-format.md](references/zuken-format.md): the file format as far as it is known. Read before changing the decoder.
- [references/extending.md](references/extending.md): what to do when a file does not decode.
- [references/altium-notes.md](references/altium-notes.md): how the Altium output is built, and Altium's traps. Read before changing the writer.
