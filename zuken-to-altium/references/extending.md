# When a file does not decode

Decode the new thing properly. Skipping it produces a board that looks right and is not.

## Method

1. **Locate it.** The error names the object, type or code. List every object of that type.
2. **Compare many.** Print the bodies as 4-byte words side by side. Columns that never change are structure; columns that change are data.
3. **Anchor on known values.** Look for numbers you can confirm: the board size (mm × 100,000), a pad pitch from a datasheet, net names, a bounding box stored in the same object.
4. **Predict, then test.** A correct reading explains *all* instances, ends exactly at the object's end, and gives plausible geometry.
5. **Confirm independently.** Mask and paste should sit on their pad; a via on its track; a net should stay in one piece.

Worked example: pad shape `2F03` held `0, 0, -33500, 0, 10500, 23000`. Read as a stroke from y = -0.335 to 0.105 mm, 0.23 mm wide, with round ends, its lower end lands at -0.45 mm: exactly the edge of the pad it belongs to. All 68 uses then fell inside their pads.

## Where to change what

| Symptom | File |
|---|---|
| No objects, layer or net problem, unknown line instruction | `scripts/zk/db.py` |
| Unknown pad shape | `padshape` in `geometry.py`, then `padpoly` in `board.py` |
| Padstack or placed-pad problem | `board.py` |
| Component, pin name or footprint graphic | `components.py` |
| Wrong result in Altium | `altium.py` |

Keep raising `ConvertError` for anything unknown.

## After a change

- Re-run every board that worked before and compare the ASCII output line by line. Only the intended lines should differ.
- Record the finding in `zuken-format.md`, so it is learned once.
