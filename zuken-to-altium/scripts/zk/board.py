"""Padstacks, placed pads/vias, tracks and copper areas."""
from .geometry import *
PAD0=by[0x2ef0][0]-1 if by[0x2ef0] else 0      # padstacks number the pad shapes from 1
def padref(v):
    r=v+PAD0
    if typ(r)!=0x2ef0: raise ConvertError('padstack points to object %x, which is not a pad shape'%r)
    return r
def padstack(i):
    x=body(i); a,o=attrs(x); o+=16
    st=u16(x,o+4); o+=12; o+=16; h=u16(x,o); o+=4
    nl=u16(x,o); o+=20
    hole=None
    if h:
        cnt=u32(x,o); code=u32(x,o+4)
        if cnt!=1 or code!=0x65: raise ConvertError('padstack %x: hole is not one circle (count %d, shape %x)'%(i,cnt,code))
        hole=(u32(x,o+20),(u16(x,o+24),u16(x,o+26))); o+=28
    lay={}
    for k in range(nl):
        c=u32(x,o)
        if c==0: o+=4; continue
        if c!=1 or u16(x,o+20)!=k: raise ConvertError('padstack %x layer %d: unexpected layout'%(i,k))
        lay[k]=(padref(u32(x,o+4)),padref(u32(x,o+8)))
        o+=24
    ext=[]
    while o+8<=len(x):
        if u32(x,o+4)==0: break
        ext.append((u16(x,o),padref(u32(x,o+4)))); o+=8
    return dict(hole=hole,layers=lay,ext=ext,attr=a)
_ps={}
def PS(i):
    if i not in _ps: _ps[i]=padstack(i)
    return _ps[i]
_pd={}
def PD(i):
    if i not in _pd: _pd[i]=padshape(i)
    return _pd[i]
def virtual(i): return PD(i)[2].get(0xffb4)=='YES'
_pp={}
def padpoly(i):
    if i in _pp: return _pp[i]
    g=[]
    for s in PD(i)[0]:
        if s[0]=='C': g.append(Polygon(arc_pts(s[1]+s[3],s[2],s[1]+s[3],s[2],s[1],s[2],s[3],0,True)))
        elif s[0]=='R':
            f=s[1]; w,h=f[3]/2,f[4]/2; p=Polygon([(-w,-h),(w,-h),(w,h),(-w,h)]); p=affinity.rotate(p,s[2],origin=(0,0),use_radians=True); g.append(affinity.translate(p,f[1],f[2]))
        elif s[0]=='S': g.append(LineString([(s[1],s[2]),(s[3],s[4])]).buffer(s[5]/2,quad_segs=8))
        elif s[0]=='?': raise ConvertError('unknown pad shape %s in object %x'%(s[1],i))
        elif s[0]=='G':
            p=mkpoly(s[2],s[3]); 
            if s[1]: p=p.buffer(s[1]/2)
            g.append(p)
    _pp[i]=unary_union(g); return _pp[i]
# pins
pin={}
for i in by[0x2b0a]:
    w=words(i); pin[i]=dict(fig=w[0],net=w[2] if w[2] in netname else None,comp=w[5])
def place(poly,x,y,a):
    if a: poly=affinity.rotate(poly,a,origin=(0,0))
    return affinity.translate(poly,x,y)
insts=[]
for i in by[0x2f13]:
    w=words(i); p=w[2]; x=body(i)
    if p!=BOARD and typ(p) not in (0x2b0a,0x2b0b): continue
    net=net_of_conn(u32(x,42)); kind='via'
    if typ(p)==0x2b0a: kind='pin'; pn=pin[p]['net']
    elif p!=BOARD: kind='comp'
    f,t=u16(x,58),u16(x,60)
    fl={f+k:u16(x,66+2*k) for k in range(t-f+1)} if len(x)>=68+2*(t-f) else {}
    insts.append(dict(id=i,kind=kind,parent=p,x=i32(x,34),y=i32(x,38),ps=u32(x,46),ang=f32(x,54),f=f,t=t,net=net,pinnet=pin[p]['net'] if kind=='pin' else None,flags=fl))
shapes=[] # (layer,net,poly,tag,id)
for v in insts:
    if v['kind']=='pin' and v['net']!=v['pinnet']: v['mism']=1
    for k,(c,u) in PS(v['ps'])['layers'].items():
        if not v['f']<=k<=v['t']: continue
        ref=u if v['flags'].get(k) else c
        v.setdefault('pads',{})[k]=ref
        if virtual(ref): continue
        net=v['pinnet'] if v['kind']=='pin' else v['net']
        shapes.append((k,net,place(padpoly(ref),v['x'],v['y'],v['ang']),v['kind'],v['id']))
lines=[];surfs=[]
def line_poly(f):
    g=[];cur=None
    for it in f['items']:
        s=(it[1],it[2])
        w=it[4] if it[0]=='P' else it[10]
        w=w or f['w']
        if cur is not None and s!=cur: g.append(LineString([cur,s]).buffer(w/2,quad_segs=6))
        if it[0]=='A':
            g.append(LineString(arc_pts(*it[1:10])).buffer(w/2,quad_segs=6)); cur=(it[3],it[4])
        else: cur=s
    if not g: g=[Point(cur).buffer(w/2)]
    return unary_union(g)
for i in by[0x2f1f]:
    w=words(i)
    if w[2]==BOARD and w[5] in COP:
        f=fig_line(i); f['net']=net_of_conn(f['conn']); lines.append(f); f['poly']=line_poly(f)
        shapes.append((COP[w[5]],f['net'],f['poly'],'line',i))
for i in by[0x2f20]:
    w=words(i)
    if w[2]==BOARD and w[5] in COP:
        f=fig_surf(i); f['net']=net_of_conn(f['conn']); surfs.append(f)
        f['poly0']=mkpoly(f['items'],f['holes']); f['poly']=f['poly0']
        shapes.append((COP[w[5]],f['net'],f['poly'],'surf',i))

# ---- copper that exists in the file but is not converted: report it, never drop it silently
for t,l in sorted(by.items(),key=lambda z:z[0] or 0):
    if t is None or not 0x2f10<=t<=0x2f2f: continue
    for i in l:
        W=words(i)
        if len(W)<6 or W[5] not in COP: continue
        if (t in (0x2f1f,0x2f20) and W[2]==BOARD) or (t==0x2f12 and typ(W[2])==0x2b0b): continue
        z=re.findall(rb'[\x20-\x7e]{4,}',body(i))
        warn('Copper figure NOT converted: type %04X on layer %s%s (object %x)'%(t,layers[W[5]][1],' text '+z[-1].decode() if z else '',i))
