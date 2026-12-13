# Zuken board database format

Worked out from one board (18 layers, 52,319 objects) and its panel file. "Known" means it decoded that board fully; it is not a vendor specification.

Contents: [Basics](#basics) · [Object types](#object-types) · [Layers](#layers) · [Pin names](#pin-names) · [Figures](#figures) · [Instruction lists](#instruction-lists) · [Pad shapes](#pad-shapes) · [Padstacks](#padstacks) · [Not decoded](#not-decoded)

## Basics

- Starts with `00 8F C3 90`. Big-endian. The word at byte 8 is the end of the data; a shorter file is truncated. One unit = 10 nm (100,000 = 1 mm; 2,540 = 1 mil).
- **Index:** 32-bit page addresses from `0xFC`, ended by 0 or `FFFFFFFF`. Each page: 4 bytes, then 256 object addresses. Object id = page × 256 + slot.
- **Object:** `41A0 tttt` (`tttt` = type). The 4 bytes before it hold the size; ignore the top bit. The body starts 4 bytes after the object address.
- Objects refer to each other by id. Ids differ between files; **never hard-code one**. Find things by type or by name.

## Object types

| Type | Meaning | Type | Meaning |
|---|---|---|---|
| `2AFE` | Board (exactly one) | `2F0C` | Use of a footprint graphic |
| `2B0C` | Layer | `2F12` | Placed pad shape |
| `32D0/1/2` | Layer definition: copper / paired / system | `2F13` | Placed via, pin or pad |
| `2B07` | Net (name length at byte 34) | `2F17` | Plain hole |
| `2AF9` → `2AF8` → `2B07` | Copper to net | `2F1D` | Component text |
| `2B0A` | Pin: figure, -, net, -, -, component | `2F1E` | Other text |
| `2B0B` | Component (name length at byte 26) | `2F1F` | Line or track |
| `2B02` | Pin definition; 5th word = pin-name index | `2F20`, `2F23` | Filled area |
| `2714` | String table | `2F28` | Slot |
| `2EF0` | Pad shape | `2EF1` | Padstack |

## Layers

The 3rd word of a `2B0C` is its definition. `32D0` = copper, in order from top to bottom. `32D1` = the other board layers, with a display name (any language, set by the company) and a key name such as `Symbol-A`, `Resist-A`, `MetalMask-A`. Match on either, through `assets/profile.json`.

## Pin names

The board object refers to one `2714` string table: a count, then length-prefixed names. The pin-name index is **1-based**. Names look like `8-PGND1` or `A1-LOL`; the part before the dash is the pin number.

## Figures

Common header: 3rd word = owner, 6th word = layer. At byte 32 there is a count of optional attributes (key, kind, length, text); strip them first or every later offset is wrong (`noattr` in `db.py`).

Offsets after stripping:

| Figure | Layout |
|---|---|
| `2F1F` line | 34 width, 46 word count, 52 instructions, then the net link |
| `2F20` area | 34 pen width, 38 word count, 44 instructions, 5 words (last = hole count), holes, net link |
| `2F13` placed pad | 34 x, 38 y, 42 net link, 46 padstack, 54 angle, 58 first layer, 60 last layer, 66+ flag per layer (0 = connected shape, else unconnected shape) |

Do **not** widen an area by its pen width; clearances then come out wrong and nets touch.

## Instruction lists

Each instruction word: high half = flags, low half = data.

| High half | Meaning |
|---|---|
| `0800`+`4000` | Run of points; low half = how many. x, y, then a width unless `2000` is set |
| `0800`+`0080` | One point with a corner radius |
| `0001` | Arc |
| `0008` without `0001` | Teardrop: end width, length. Low bit 1 = at the next segment's start, 0 = at its end. Each value absent if `0002`, `0004` set |
| `2000` | Widths left out |

Arc: centre direction x, y (÷ 2³⁰), radius unless low `2000`, x1 unless `0002`, y1 unless `0004`, width, x2 unless `0008`, y2 unless `0010`, width. Low bit 0 = clockwise, bit 1 = full circle.

## Pad shapes

`2EF0` body: attributes, shape count, shapes.

| Code | Shape |
|---|---|
| `65` | Circle: x, y, radius |
| `2F03` | Round-ended stroke: 0, x1, y1, x2, y2, width |
| `2F08` | Rectangle: 0, x, y, width, height, 0, angle (double) |
| `2F09` | Outline with holes |

Attribute `FFB4` = `YES` marks a virtual pad with no copper.

## Padstacks

`2EF1`: attributes, hole, one connected and one unconnected shape per copper layer, then extra shapes (mask, paste). Shapes are numbered from 1 in the order of the `2EF0` objects. Extra shapes name their layer by position in the `32D1` list: 1 = Resist-A, 2 = MetalMask-A, 7 = Resist-B, 8 = MetalMask-B.

## Not decoded

- Pad shape `2F02`; holes that are not circles (hole shape `2F0B`, seen in the panel file); one `2F23` instruction (`2000 0000`); text on copper (`2F1E`); teardrop geometry.
- Board stackup thickness and materials.
- `.rul` and `.mrl` files: same first bytes, different layout.
- Most of the other object types (notes, error markers, settings).
