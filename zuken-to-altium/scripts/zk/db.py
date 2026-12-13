"""Container: object index, nets, layers, pin names, line/area decoding."""
import struct, re, collections, math
from . import config
from .config import ConvertError, warn
b = open(config.SRC, 'rb').read()
if b[:4] != bytes.fromhex('008fc390'):
    raise ConvertError('not a Zuken database: the first bytes are %s, expected 00 8f c3 90' % b[:4].hex(' '))
U = lambda o: struct.unpack('>I', b[o:o+4])[0]
if U(8) > len(b): raise ConvertError('the file is incomplete: it should hold at least %d bytes but has %d' % (U(8), len(b)))
obj = {}; pages = []; o = 0xfc
while o + 4 <= len(b):
    p = U(o)
    if p in (0xffffffff, 0) or p > len(b): break
    pages.append(p); o += 4
for pi, p in enumerate(pages):
    for i in range(256):
        a = p + 4 + 4*i
        q = U(a) if a + 4 <= len(b) else 0xffffffff
        if 0 < q < len(b)-4 and q % 4 == 0 and (U(q) >> 16) == 0x41a0: obj[pi*256+i] = q
if not obj:
    raise ConvertError('no objects found: same file family but a different layout (.rul and .mrl files look like this)')
def typ(i): return U(obj[i]) & 0xffff if i in obj else None
def size(i): return U(obj[i]-4) & 0x7fffffff
def body(i): return b[obj[i]+4:obj[i]-8+size(i)]
def words(i):
    x = body(i); n = len(x)//4; return struct.unpack('>%dI' % n, x[:4*n])
by = collections.defaultdict(list)
for i in sorted(obj): by[typ(i)].append(i)
S32 = lambda v: v-0x100000000 if v & 0x80000000 else v
def i32(x, o): return struct.unpack('>i', x[o:o+4])[0]
def u32(x, o): return struct.unpack('>I', x[o:o+4])[0]
def u16(x, o): return struct.unpack('>H', x[o:o+2])[0]
def f32(x, o): return struct.unpack('>f', x[o:o+4])[0]
def dbl(x, o): return struct.unpack('>d', x[o:o+8])[0]
def wl(x, o, n): return struct.unpack('>%dI' % n, x[o:o+4*n])
cstr = lambda z: z.split(b'\0')[0].decode('latin1')

# ---- board object (exactly one)
if len(by[0x2afe]) != 1: raise ConvertError('expected one board object (2AFE), found %d' % len(by[0x2afe]))
BOARD = by[0x2afe][0]

# ---- layers, found by name. A 2B0C object points (3rd word) to its definition.
def deftext(i):
    """(display name, key name) of a layer definition; either may be ''"""
    x = body(i); n = u16(x, 0); o = 2; name = ''
    for _ in range(n):
        t = u16(x, o+2)
        if t == 0x0100:
            L = u16(x, o+4); s = cstr(x[o+6:o+6+L]); o += 6+L; name = name or s
        else: o += 8
    key = ''
    if typ(i) == 0x32d1 and o+14 <= len(x):
        L = u16(x, o+12)
        if L < 64: key = cstr(x[o+14:o+14+L])
    return name, key
layers = {}                                   # layer id -> (kind, display, key)
for i in by[0x2b0c]:
    d = words(i)[2]
    if typ(d) in (0x32d0, 0x32d1, 0x32d2): layers[i] = (typ(d),) + deftext(d)
COP = {i: k for k, i in enumerate(i for i in sorted(layers) if layers[i][0] == 0x32d0)}   # copper layer id -> 0..n-1, top first
NL = len(COP); LAST = NL-1
if not 2 <= NL <= 32: raise ConvertError('found %d copper layers; Altium supports 2 to 32' % NL)
AUX = [i for i in sorted(layers) if layers[i][0] == 0x32d1]   # padstack extra-shape index -> layer
def role(r):
    want = [n.lower() for n in config.PROFILE['layers'].get(r, [])]
    return [i for i in layers if i not in COP and any(n.lower() in want for n in layers[i][1:] if n)]
ROLE = {r: role(r) for r in config.PROFILE['layers']}
EXT = {r: AUX.index(l[0]) for r, l in ROLE.items() if l and l[0] in AUX}

# ---- nets
netname = {}
for i in by[0x2b07]:
    x = body(i); L = u16(x, 34); netname[i] = cstr(x[36:36+L])
def net_of_conn(c):
    if typ(c) != 0x2af9: return None
    g = words(c)[0]
    if typ(g) != 0x2af8: return None
    n = words(g)[0]
    return n if n in netname else None

# ---- pin names: string table (2714) referenced by the board object, 1-based
def strtab(i):
    x = body(i); n = u32(x, 0); o = 4; L = []
    for _ in range(n):
        l = u16(x, o); L.append(cstr(x[o+2:o+2+l])); o += 2+l
    return L
_x = body(BOARD)
_t = [r for r in (u16(_x, o) for o in range(0, len(_x)-1, 2)) if typ(r) == 0x2714]
PINNAMES = strtab(_t[-1]) if _t else []

# ---- line / outline instruction lists
def q30(v): return S32(v)/float(1 << 30)
def path(ws):
    """list of ('P',x,y,corner radius,width) and ('A',x1,y1,x2,y2,cx,cy,r,clockwise,full,width)"""
    out = []; k = 0; n = len(ws); r = 0; w = None; rr = 0; px = py = 0
    while k < n:
        hi = ws[k] >> 16; lo = ws[k] & 0xffff; k += 1
        if hi & 0x0001:                                     # arc
            vx = q30(ws[k]); vy = q30(ws[k+1]); k += 2
            if not lo & 0x2000: r = ws[k]; k += 1
            if hi & 0x0002: x1 = px
            else: x1 = S32(ws[k]); k += 1
            if hi & 0x0004: y1 = py
            else: y1 = S32(ws[k]); k += 1
            if not hi & 0x2000: w = ws[k]; k += 1
            if hi & 0x0008: x2 = x1
            else: x2 = S32(ws[k]); k += 1
            if hi & 0x0010: y2 = y1
            else: y2 = S32(ws[k]); k += 1
            if not hi & 0x2000: w = ws[k]; k += 1
            out.append(('A', x1, y1, x2, y2, x1+vx*r, y1+vy*r, r, lo & 1, bool(lo & 2) or (x1 == x2 and y1 == y2), w)); px, py = x2, y2
        elif hi & 0x0008:                                   # teardrop: end width, length; low bit 0 = at the start of the next segment
            if not hi & 2: k += 1
            if not hi & 4: k += 1
            if not hi & 0x2000: k += 1
            warn('Teardrops are present and are NOT reproduced. Altium can add its own with Tools > Teardrops.')
        elif hi & 0x0800 and hi & 0x4000:                   # run of points
            for j in range(lo):
                x = S32(ws[k]); y = S32(ws[k+1]); k += 2
                if not hi & 0x2000: w = ws[k]; k += 1
                out.append(('P', x, y, 0, w)); px, py = x, y
        elif hi & 0x0800 and hi & 0x0080:                   # one point with a rounded corner
            x = S32(ws[k]); y = S32(ws[k+1]); k += 2
            if not hi & 0x2000: rr = ws[k]; k += 1
            out.append(('P', x, y, rr, w)); px, py = x, y
        else: raise ConvertError('unknown line instruction %04x %04x' % (hi, lo))
    return out
def noattr(x):
    """figure body with the optional attributes at byte 32 removed"""
    n = u16(x, 32); o = 34
    for _ in range(n): o += 6+u16(x, o+4)
    return x[:32]+b'\0\0'+x[o:]
def fig_line(i):
    x = noattr(body(i)); w = u32(x, 34); n = u32(x, 46)
    conn = u32(x, 52+4*n) if len(x) >= 56+4*n else 0xffffffff
    return dict(id=i, layer=u32(x, 20), w=w, items=path(wl(x, 52, n)), conn=conn)
def fig_surf(i):
    x = noattr(body(i)); w = u32(x, 34); n = u32(x, 38); o = 44
    it = path(wl(x, o, n)); o += 4*n
    nh = wl(x, o, 5)[4]; o += 20; holes = []
    for h in range(nh):
        hn = u32(x, o+4); o += 10
        holes.append(path(wl(x, o, hn))); o += 4*hn
    conn = u32(x, o) if len(x) >= o+4 else 0xffffffff
    return dict(id=i, layer=u32(x, 20), w=w, items=it, holes=holes, conn=conn)
