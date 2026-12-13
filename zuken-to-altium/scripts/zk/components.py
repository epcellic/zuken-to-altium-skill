"""Components, pin names and footprint graphics."""
from .board import *
def parse_comp(i):
    x=body(i); o=26
    L=u16(x,o); name=x[o+2:o+2+L].split(b'\0')[0].decode(); o+=2+L
    L=u16(x,o); o+=2+L; flag=u16(x,o); o+=2
    ids=None
    ids=struct.unpack('>5I',x[o+2:o+22]); o+=22; L=u16(x,o); var=x[o+2:o+2+L].split(b'\0')[0].decode(); o+=2+L
    if x[o]==0 and False: pass
    return dict(id=i,name=name,flag=flag,var=var,ids=ids,rest=x[o:],o=o)
def tryrest(c):
    x=c['rest']
    n=u32(x,0); 
    if not 0<=n<500: return None
    o=4; pins=[u32(x,o+4*k) for k in range(n)]; o+=4*n
    m=u32(x,o); o+=4
    if m>50: return None
    t=[u32(x,o+4*k) for k in range(m)]; o+=4*m
    X,Y=i32(x,o),i32(x,o+4); o+=16; bb=struct.unpack('>4i',x[o:o+16]); o+=16; ang=f32(x,o)
    return pins,t,X,Y,bb,ang
comps={}
for i in by[0x2b0b]:
    c=parse_comp(i); r=None
    for sh in (0,1,2,3):
        try:
            r=tryrest(dict(rest=c['rest'][sh:]))
            if r and all(p in pin for p in r[0]) and all(t in obj for t in r[1]): break
        except struct.error: pass
        r=None
    if not r: raise ConvertError('component %s (object %x) could not be decoded'%(c['name'],i))
    c.update(pins=r[0],texts=r[1],x=r[2],y=r[3],bb=r[4],ang=r[5]); comps[i]=c
# ---- pin names
def pinname(p):
    r=words(p)[7]; k=words(r)[4] if typ(r)==0x2b02 else 0
    return PINNAMES[k-1] if 0<k<=len(PINNAMES) else None
pname={}; _seq=[]
for c in comps.values():
    full=[pinname(p) for p in c['pins']]; n=[]
    for s in full:
        m=re.match(r'([A-Za-z]{0,2}\d+)-',s or '')               # '8-PGND1' -> 8, 'A1-LOL' -> A1
        n.append(config.PROFILE['pin_aliases'].get(s,m.group(1) if m else s))
    if None in n or len(set(n))!=len(n) or any('[' in z for z in n):
        n=[str(k+1) for k in range(len(n))]; _seq.append(c['name'])
    pname.update(zip(c['pins'],n)); c['pinfull']=full
if _seq: warn('Pin names missing or repeated, numbered in order instead: '+', '.join(sorted(_seq)))

def libfig(r):
    t=typ(r)
    if t in (0x2f20,0x2f23): f=fig_surf(r); return mkpoly(f['items'],f['holes']),f
    if t==0x2f1f: f=fig_line(r); return line_poly(f),f
    raise ConvertError('footprint graphic %x has type %s, which is not decoded'%(r,hex(t) if t else t))
def xfp(g,c): return affinity.translate(affinity.rotate(g,c['ang'],origin=(0,0)),c['x'],c['y'])
libs=[] # (layerobj,compid,pinid or None,libid)
for i in by[0x2f0c]:
    w=words(i); p=w[2]; pi=None; c=p
    if typ(p)==0x2b0a: pi=p; c=pin[p]['comp']
    libs.append((w[5],c,pi,u32(noattr(body(i)),34),i))
copfigs=[]
for L,c,pi,r,i in libs:
    if L in COP:
        g,f=libfig(r); g=xfp(g,comps[c]); P=comps[c]['pins']
        net=pin[pi]['net'] if pi else (pin[P[0]]['net'] if len(P)==1 else None)
        copfigs.append(dict(layer=L,comp=c,pin=pi,lib=r,f=f,poly=g,net=net,id=i))
        shapes.append((COP[L],net,g,'fpc',pi or i))
