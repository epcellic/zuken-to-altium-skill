"""Geometry: arcs, outlines, pad shapes."""
from .db import *
import shapely
from shapely.geometry import Polygon,Point,LineString,MultiPolygon
from shapely.ops import unary_union
from shapely import affinity
def attrs(x):
    n=u16(x,0); o=2; a={}
    for _ in range(n):
        k=u16(x,o); L=u16(x,o+4); a[k]=x[o+6:o+6+L].decode('latin1'); o+=6+L
    return a,o
def arc_pts(x1,y1,x2,y2,cx,cy,r,cw,full,tol=200):
    a1=math.atan2(y1-cy,x1-cx); a2=math.atan2(y2-cy,x2-cx)
    if full: d=2*math.pi*(-1 if cw else 1)
    else:
        d=a2-a1
        if cw:
            while d>=0: d-=2*math.pi
        else:
            while d<=0: d+=2*math.pi
    st=max(2,int(abs(d)/(2*math.acos(max(0.0,1-tol/max(r,tol*2)))))+1)
    P=[(cx+r*math.cos(a1+d*k/st),cy+r*math.sin(a1+d*k/st)) for k in range(st+1)]
    P[0]=(x1,y1)
    if not full: P[-1]=(x2,y2)
    return P
def ring(items,tol=200):
    """closed contour -> list of ('L',p) / arcs as segments list: [(x1,y1,x2,y2,None|(cx,cy,r,cw))]"""
    # expand rounded corners first
    pts=items; segs=[]; n=len(items)
    # build vertex list: each item -> (x,y,r) or arc
    flat=[]
    for it in items:
        if it[0]=='P': flat.append(['P',it[1],it[2],it[3]])
        else: flat.append(['A']+list(it[1:10]))
    def start(it): return (it[1],it[2])
    def end(it): return (it[1],it[2]) if it[0]=='P' else (it[3],it[4])
    out=[]; n=len(flat)
    for k,it in enumerate(flat):
        if it[0]=='P' and it[3]>0 and n>2:
            p=(it[1],it[2]); a=end(flat[k-1]); c=start(flat[(k+1)%n])
            v1=(a[0]-p[0],a[1]-p[1]); v2=(c[0]-p[0],c[1]-p[1])
            l1=math.hypot(*v1); l2=math.hypot(*v2)
            if l1<1 or l2<1: out.append(('P',)+p); continue
            u1=(v1[0]/l1,v1[1]/l1); u2=(v2[0]/l2,v2[1]/l2)
            cosang=max(-1,min(1,u1[0]*u2[0]+u1[1]*u2[1])); ang=math.acos(cosang)
            if ang>math.pi-1e-3 or ang<1e-3: out.append(('P',)+p); continue
            t=it[3]/math.tan(ang/2)
            s=(p[0]+u1[0]*t,p[1]+u1[1]*t); e=(p[0]+u2[0]*t,p[1]+u2[1]*t)
            bl=math.hypot(u1[0]+u2[0],u1[1]+u2[1]); h=it[3]/math.sin(ang/2)
            cc=(p[0]+(u1[0]+u2[0])/bl*h,p[1]+(u1[1]+u2[1])/bl*h)
            cw=1 if (u1[0]*u2[1]-u1[1]*u2[0])>0 else 0
            out.append(('A',s[0],s[1],e[0],e[1],cc[0],cc[1],it[3],cw,False))
        elif it[0]=='P': out.append(('P',it[1],it[2]))
        else: out.append(tuple(it))
    segs=[]; cur=None; first=None
    for it in out:
        s=(it[1],it[2])
        if cur is None: first=s
        elif math.hypot(s[0]-cur[0],s[1]-cur[1])>0: segs.append((cur[0],cur[1],s[0],s[1],None))
        if it[0]=='A':
            segs.append((it[1],it[2],it[3],it[4],(it[5],it[6],it[7],it[8],it[9]))); cur=(it[3],it[4])
        else: cur=s
    return segs,first,cur
def poly_pts(items,tol=200,close=True):
    segs,first,cur=ring(items)
    P=[first]
    for s in segs:
        if s[4] is None: P.append((s[2],s[3]))
        else: P+=arc_pts(s[0],s[1],s[2],s[3],*s[4],tol=tol)[1:]
    return P
def mkpoly(items,holes=(),tol=200):
    p=Polygon(poly_pts(items,tol),[poly_pts(h,tol) for h in holes])
    if not p.is_valid: p=p.buffer(0)
    return p
# ---- pads
def padshape(i):
    """list of shapes: ('C',x,y,r) ('R',x,y,w,h,ang) ('G',items,holes)"""
    x=body(i); a,o=attrs(x); o0=o
    cnt=u32(x,o); o+=4; S=[]
    for _ in range(cnt):
        if u32(x,o) not in (0x65,0x2f02,0x2f03,0x2f08,0x2f09): o+=2
        code=u32(x,o); o+=4
        if code==0x65:
            w=u16(x,o); f=struct.unpack('>4iI',x[o:o+20]); o+=20   # zeros.., radius
            S.append(('C',f[1],f[2],f[3],f)); o-=4; 
        elif code==0x2f08:
            f=struct.unpack('>6i',x[o:o+24]); pass
            # u32 0, x, y, w, h, u32 0
            xx,yy,w,h=i32(x,o+4),i32(x,o+8),i32(x,o+12),i32(x,o+16)
            ang=dbl(x,o+24); S.append(('R',f,ang)); o+=24+8+8+8+4-4
        elif code==0x2f09:
            w=u32(x,o+4); n=u32(x,o+8); fl=u16(x,o+12); o+=14
            it=path(wl(x,o,n)); o+=4*n; nh=u32(x,o+16); o+=20; H=[]
            for h in range(nh):
                hn=u32(x,o+4); o+=10; H.append(path(wl(x,o,hn))); o+=4*hn
            S.append(('G',w,it,H))
        elif code==0x2f03:
            f=struct.unpack('>6i',x[o:o+24]); S.append(('S',)+f[1:]); o+=24
        else:
            S.append(('?',hex(code))); break
    return S,x[o:o+16],a
