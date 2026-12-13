"""Write the board as an Altium ASCII PcbDoc (config.OUT)."""
from .components import *
import hashlib,os
for r in config.PROFILE['required_layers']:
    if not ROLE.get(r): raise ConvertError('no layer found for "%s". Run inspect, then add the layer name to a copy of assets/profile.json'%r)
REF=open(config.TEMPLATE,'rb').read().decode('latin1').split('\r\n')
outl=[path(wl(body(i),44,u32(body(i),38))) for i in by[0x2f20] if words(i)[2]==BOARD and words(i)[5] in ROLE['outline']]
if len(outl)!=1: raise ConvertError('expected one board outline, found %d on layer(s) %s'%(len(outl),[layers[i][1] for i in ROLE['outline']]))
outl=outl[0]; _pts=poly_pts(outl); XMIN,YMIN=min(p[0] for p in _pts),min(p[1] for p in _pts); XMAX,YMAX=max(p[0] for p in _pts),max(p[1] for p in _pts)
OX=1000.0-XMIN/2540.0; OY=1000.0-YMIN/2540.0         # mil; the outline's lower-left corner goes to (1000,1000)
X=lambda v: '%.4fmil'%(v/2540.0+OX)
Y=lambda v: '%.4fmil'%(v/2540.0+OY)
M=lambda v: '%.4fmil'%(v/2540.0)
IX=lambda v: '%.6f'%((v/2540.0+OX)*10000); IY=lambda v:'%.6f'%((v/2540.0+OY)*10000)
E14=lambda a: (' ' if a>=0 else '')+re.sub(r'E([+-])(\d\d)$',r'E\g<1>00\2','%.14E'%a)
LAY=lambda k: 'TOP' if k==0 else 'BOTTOM' if k==LAST else 'MID%d'%k
cnt=collections.Counter(); out=collections.defaultdict(list)
def uid(s): 
    h=hashlib.md5(s.encode()).digest(); return ''.join(chr(65+c%25) for c in h[:8])
def rec(kind,head,lay,body,lead='|'):
    i=cnt[kind]; cnt[kind]+=1
    out[kind].append('%sRECORD=%s|%sINDEXFORSAVE=%d|SELECTION=FALSE|LAYER=%s|LOCKED=FALSE|POLYGONOUTLINE=FALSE|USERROUTED=TRUE|UNIONINDEX=0|%s'%(lead,kind,head,i,lay,body))
# nets
nets=[n for n in by[0x2b07] if netname[n] not in config.PROFILE['ignore_nets']]
nid={n:i for i,n in enumerate(nets)}
for n in nets: out['Net'].append('|RECORD=Net|ID=%d|INDEXFORSAVE=%d|SELECTION=FALSE|LAYER=TOP|LOCKED=FALSE|POLYGONOUTLINE=FALSE|USERROUTED=TRUE|UNIONINDEX=0|PRIMITIVELOCK=FALSE|NAME=%s|VISIBLE=TRUE|COLOR=7709086|LOOPREMOVAL=TRUE|OVERRIDECOLORFORDRAW=FALSE|UNIQUEID=%s|JUMPERSVISIBLE=TRUE'%(nid[n],nid[n],netname[n],uid('n'+netname[n])))
H=lambda net=None,comp=None: ('NET=%d|'%nid[net] if net in nid else '')+('COMPONENT=%d|'%comp if comp is not None else '')
NM='SOLDERMASKEXPANSIONMODE=None|PASTEMASKEXPANSIONMODE=None|'
def region(lay,poly,net=None,comp=None,mask=NM):
    if poly.geom_type!='Polygon':
        for g in getattr(poly,'geoms',[]):
            if g.geom_type=='Polygon' and g.area>1e4: region(lay,g,net,comp,mask)
        return
    c=list(poly.exterior.coords)[:-1]
    s=mask+'NAME= |KIND=0|SUBPOLYINDEX=-1|ARCRESOLUTION=0.5mil|MAINCONTOURVERTEXCOUNT=%d'%len(c)
    s+=''.join('|MVX%d=%s|MVY%d=%s'%(k,IX(a),k,IY(b)) for k,(a,b) in enumerate(c))
    s+='|HOLECOUNT=%d'%len(poly.interiors)
    for h,r in enumerate(poly.interiors):
        c=list(r.coords)[:-1]; s+='|HOLE%dVERTEXCOUNT=%d'%(h,len(c))+''.join('|H%dVX%d=%s|H%dVY%d=%s'%(h,k,IX(a),h,k,IY(b)) for k,(a,b) in enumerate(c))
    rec('Region',H(net,comp),lay,s,lead='')
def track(lay,x1,y1,x2,y2,w,net=None,comp=None):
    rec('Track',H(net,comp),lay,NM+'X1=%s|Y1=%s|X2=%s|Y2=%s|WIDTH=%s|SUBPOLYINDEX=0'%(X(x1),Y(y1),X(x2),Y(y2),M(w)))
def arc(lay,a,w,net=None,comp=None):
    x1,y1,x2,y2,cx,cy,r,cw,full=a[:9]
    r=math.hypot(x1-cx,y1-cy)
    a1=math.degrees(math.atan2(y1-cy,x1-cx))%360; a2=math.degrees(math.atan2(y2-cy,x2-cx))%360
    if cw: a1,a2=a2,a1
    if full: a1,a2=0.0,360.0
    elif a2<=a1 and a2==0: a2=360.0
    rec('Arc',H(net,comp),lay,NM+'LOCATION.X=%s|LOCATION.Y=%s|RADIUS=%s|STARTANGLE=%s|ENDANGLE=%s|WIDTH=%s|SUBPOLYINDEX=0'%(X(cx),Y(cy),M(r),E14(a1),E14(a2),M(w)))
def strokes(lay,items,dw,net=None,comp=None,closed=False,tf=lambda x,y:(x,y),rot=0,fixw=None):
    segs,first,last=ring(items)
    # widths per item are constant along a Zuken line; take the running one
    w=None; ws=[]
    for it in items:
        v=it[4] if it[0]=='P' else it[10]
        if v: w=v
    W=fixw or w or dw or 10000
    if closed and first!=last: segs=segs+[(last[0],last[1],first[0],first[1],None)]
    for s in segs:
        p=tf(s[0],s[1]); q=tf(s[2],s[3])
        if s[4] is None:
            if p!=q: track(lay,p[0],p[1],q[0],q[1],W,net,comp)
        else:
            c=tf(s[4][0],s[4][1]); arc(lay,(p[0],p[1],q[0],q[1],c[0],c[1],s[4][2],s[4][3],s[4][4]),W,net,comp)
# ---------------- components
clist=list(comps.values()); cidx={c['id']:k for k,c in enumerate(clist)}
def s1(i):
    z=re.findall(rb'[\x20-\x7e]{5,}',body(i)) if i in obj else []; return z[0].decode() if z else ''
def fpname(c):
    x=body(c['ids'][4]); m=re.search(rb'\x00([\x01-\x60])([A-Z][\x20-\x7e]{4,})\x00',x); return (m.group(2).decode() if m else s1(c['ids'][4])[1:])
def partno(c): 
    z=re.findall(rb'[\x20-\x7e]{6,}',body(c['ids'][2])) if c['ids'][2] in obj else []; return z[0].decode() if z else ''
clean=lambda s:s.replace('|','/').strip()
for c in clist:
    c['bot']=bool(c['flag']&2); c['lay']='BOTTOM' if c['bot'] else 'TOP'
    out['Component'].append('|RECORD=Component|ID=%d|INDEXFORSAVE=%d|SELECTION=FALSE|LAYER=%s|LOCKED=FALSE|POLYGONOUTLINE=FALSE|USERROUTED=TRUE|PRIMITIVELOCK=TRUE|X=%s|Y=%s|PATTERN=%s|NAMEON=TRUE|COMMENTON=FALSE|GROUPNUM=0|COUNT=0|ROTATION=%s|COMMENTAUTOPOSITION=3|UNIONINDEX=0|CHANNELOFFSET=0|SOURCEDESIGNATOR=%s|SOURCEUNIQUEID=\\%s|SOURCEHIERARCHICALPATH=|SOURCEFOOTPRINTLIBRARY=|SOURCECOMPONENTLIBRARY=|SOURCELIBREFERENCE=%s|SOURCEDESCRIPTION=%s|UNIQUEID=%s|JUMPERSVISIBLE=TRUE'%(cidx[c['id']],cidx[c['id']],c['lay'],X(c['x']),Y(c['y']),clean(fpname(c)),E14(c['ang']%360),c['name'],uid('s'+c['name']),clean(partno(c)),clean(partno(c)),uid('c'+c['name'])))
# ---- designator text
def text(lay,x,y,h,w,ang,mir,t,comp,extra):
    rec('Text','COMPONENT=%d|'%comp if comp is not None else '',lay,'X1=%s|Y1=%s|X2=%s|Y2=%s|ROTATION=%s|X=%s|Y=%s|HEIGHT=%s|FONT=DEFAULT|ROTATION=%s|MIRROR=%s|TEXT=%s|WIDTH=%s|USETTFONTS=FALSE|%s'%(X(x),Y(y),X(x),Y(y),E14(ang),X(x),Y(y),M(h),E14(ang),'TRUE' if mir else 'FALSE',t,M(w),extra))
SILK=ROLE['TOPOVERLAY']+ROLE['BOTTOMOVERLAY']
rotd={}
for i in by[0x2f1d]:
    w=words(i)
    if w[2] in cidx and w[5] in SILK and comps[w[2]]['name'].encode() in noattr(body(i)): rotd.setdefault(w[2],math.degrees(dbl(noattr(body(i)),54))%360)
def centred(lay,c,t,extra):
    R=rotd.get(c['id'],0); bot=c['bot']; mn=min(c['bb'][2]-c['bb'][0],c['bb'][3]-c['bb'][1]); h=max(30000,min(60000,mn*0.45)); n=len(t)
    L=n*0.956*h; ra=math.radians(R); u=(math.cos(ra),math.sin(ra)); up=(-math.sin(ra),math.cos(ra))
    if bot: u=(-u[0],-u[1])
    cx=(c['bb'][0]+c['bb'][2])/2; cy=(c['bb'][1]+c['bb'][3])/2
    text(lay,cx-u[0]*L/2-up[0]*h/2,cy-u[1]*L/2-up[1]*h/2,h,max(6000,h*0.13),R,bot,t,cidx[c['id']],extra)
for c in clist:
    ol='BOTTOMOVERLAY' if c['bot'] else 'TOPOVERLAY'
    centred(ol,c,c['name'],'DESIGNATOR=True'); centred(ol,c,clean(partno(c)) or c['name'],'COMMENT=True')
# ---- pads
def is_rect(p):
    """return (cx,cy,w,h,ang) if polygon is a rectangle, else None"""
    if p.geom_type!='Polygon' or p.interiors: return None
    r=p.minimum_rotated_rectangle
    if r.geom_type!='Polygon' or p.area<r.area*0.9985: return None
    c=list(r.exterior.coords); w=math.hypot(c[1][0]-c[0][0],c[1][1]-c[0][1]); h=math.hypot(c[2][0]-c[1][0],c[2][1]-c[1][1])
    return ((c[0][0]+c[2][0])/2,(c[0][1]+c[2][1])/2,w,h,math.degrees(math.atan2(c[1][1]-c[0][1],c[1][0]-c[0][0]))%180)
def is_circ(p):
    if p.geom_type!='Polygon' or p.interiors: return None
    b=p.bounds; w,h=b[2]-b[0],b[3]-b[1]
    if abs(w-h)>w*0.01 or abs(p.area-math.pi*w*h/4)>0.006*w*h: return None
    return ((b[0]+b[2])/2,(b[1]+b[3])/2,w)
PADTAIL='|PLATED=%s|DAISYCHAIN=Load|CCSV=0|CPLV=0|CCWV=1|CENV=1|CAGV=1|CPEV=1|CSEV=1|CPCV=1|CPRV=1|CCW=14mil|CEN=4|CAG=10mil|CPE=0mil|CSE=0mil|CPC=20mil|CPR=20mil|PADMODE=0|SWAPID_PAD=|SWAPID_GATE=|&|0|SWAPPEDPADNAME=|GATEID=0|OVERRIDEWITHV6_6SHAPES=FALSE|DRILLTYPE=0|HOLETYPE=0|HOLEWIDTH=0mil|HOLEROTATION= 0.00000000000000E+0000|PADJUMPERID=0|UNIQUEID=%s'
npad=0
def pad(lay,x,y,xs,ys,shape,rot,name,net,comp,hole=0,plated=True,sm='None',pm='None'):
    global npad; npad+=1
    closed=-(max(xs,ys)/2+2540)            # expansion that closes the opening completely (mask then comes from an explicit region)
    sv=closed if sm=='None' else sm; pv_=closed if pm=='None' else pm
    f=lambda n,v: '%sEXPANSIONMODE=Manual|%sEXPANSION_MANUAL=%s|'%(n,n,M(v))
    tail=PADTAIL.replace('CPEV=1','CPEV=2').replace('CSEV=1','CSEV=2').replace('CPE=0mil','CPE='+M(pv_)).replace('CSE=0mil','CSE='+M(sv))
    rec('Pad',H(net,comp),lay,f('SOLDERMASK',sv)+f('PASTEMASK',pv_)+'NAME=%s|X=%s|Y=%s|XSIZE=%s|YSIZE=%s|SHAPE=%s|HOLESIZE=%s|ROTATION=%s'%(name,X(x),Y(y),M(xs),M(ys),shape,M(hole),E14(rot%360))+tail%('TRUE' if plated else 'FALSE',uid('p%d'%npad)))
st=collections.Counter()
def expansion(p,m):
    """uniform expansion value making pad polygon p into mask polygon m, else None"""
    a=is_circ(p) ; b=is_circ(m)
    if a and b: return (b[2]-a[2])/2 if math.hypot(a[0]-b[0],a[1]-b[1])<300 else None
    a=is_rect(p); b=is_rect(m)
    if a and b and math.hypot(a[0]-b[0],a[1]-b[1])<300:
        w,h=b[2],b[3]
        if abs((a[4]-b[4]+45)%90-45)>0.5: return None
        if abs((a[4]-b[4]+90)%180-90)>45: w,h=h,w
        dx,dy=(w-a[2])/2,(h-a[3])/2
        if abs(dx-dy)<300: return dx
    return None
def smd(k,poly,name,net,comp,resist,paste):
    lay=LAY(k); side='TOP' if k==0 else 'BOTTOM'
    c=is_circ(poly); r=None if c else is_rect(poly)
    sm=pm='None'
    if (c or r):
        if resist is not None:
            e=expansion(poly,resist)
            if e is not None: sm=e
        if paste is not None:
            e=expansion(poly,paste)
            if e is not None: pm=e
    if c: pad(lay,c[0],c[1],c[2],c[2],'ROUND',0,name,net,comp,sm=sm,pm=pm); st['round']+=1
    elif r: pad(lay,r[0],r[1],r[2],r[3],'RECTANGLE',r[4],name,net,comp,sm=sm,pm=pm); st['rect']+=1
    else:
        g=max(poly.geoms,key=lambda q:q.area) if poly.geom_type!='Polygon' else poly
        a=g.centroid
        if not g.contains(a): a=g.representative_point()
        b=g.bounds; hx=min(a.x-b[0],b[2]-a.x); hy=min(a.y-b[1],b[3]-a.y); lo,hi=0,1
        for _ in range(16):
            m=(lo+hi)/2
            if g.contains(shapely.box(a.x-hx*m,a.y-hy*m,a.x+hx*m,a.y+hy*m)): lo=m
            else: hi=m
        pad(lay,a.x,a.y,max(2*hx*lo,2000),max(2*hy*lo,2000),'RECTANGLE',0,name,net,comp); st['poly']+=1
        region(lay,poly,net,comp)
    if resist is not None and sm=='None': region(side+'SOLDER',resist,None,comp); st['maskreg']+=1
    if paste is not None and pm=='None': region(side+'PASTE',paste,None,comp); st['pastereg']+=1
for v in insts:
    P=PS(v['ps'])
    if v['kind']=='via':
        ks=sorted(v['pads']); r=[padpoly(v['pads'][k]).bounds[2] for k in (ks[0],ks[-1])]
        rec('Via',H(v['net']),'MULTILAYER','SOLDERMASKEXPANSIONMODE=Manual|PASTEMASKEXPANSIONMODE=None|X=%s|Y=%s|DIAMETER=%s|HOLESIZE=%s|STARTLAYER=%s|ENDLAYER=%s|CCSV=0|CPLV=0|CCWV=1|CENV=1|CAGV=1|CPEV=0|CSEV=2|CPCV=1|CPRV=1|CCW=14mil|CEN=4|CAG=10mil|CSE=-40mil|CPC=20mil|CPR=20mil'%(X(v['x']),Y(v['y']),M(2*max(r)),M(2*P['hole'][0]),LAY(v['f']),LAY(v['t'])))
        continue
    comp=pin[v['parent']]['comp'] if v['kind']=='pin' else v['parent']; ci=cidx[comp]
    net=v['pinnet'] if v['kind']=='pin' else v['net']; name=pname.get(v['parent'],'0')
    ext=dict(P['ext'])
    g=lambda r:place(padpoly(r),v['x'],v['y'],v['ang'])
    if P['hole']:
        ks=sorted(v['pads']); rr=max(padpoly(v['pads'][k]).bounds[2] for k in (0,LAST)); sm='None'
        if EXT['TOPSOLDER'] in ext: sm=padpoly(ext[EXT['TOPSOLDER']]).bounds[2]-rr
        pad('MULTILAYER',v['x'],v['y'],2*rr,2*rr,'ROUND',0,name,net,ci,hole=2*P['hole'][0],sm=sm); st['tht']+=1
    else:
        ks=sorted(v['pads'])
        for k in ks:
            if k in (0,LAST):
                if k==0: rs,ps=ext.get(EXT['TOPSOLDER']),ext.get(EXT['TOPPASTE'])
                else: rs,ps=ext.get(EXT['BOTTOMSOLDER']),ext.get(EXT['BOTTOMPASTE'])
                nm=name
                smd(k,g(v['pads'][k]),nm,net,ci,g(rs) if rs else None,g(ps) if ps else None)
            else: region(LAY(k),g(v['pads'][k]),net,ci); st['innerpadreg']+=1
for f in copfigs:
    if f['pin']: smd(COP[f['layer']],f['poly'],pname[f['pin']],f['net'],cidx[f['comp']],None,None); st['fpc']+=1
    else: region(LAY(COP[f['layer']]),f['poly'],None,cidx[f['comp']])
for i in by[0x2f12]:
    w=words(i); x=body(i)
    if typ(w[2])==0x2b0b and w[5] in COP: region(LAY(COP[w[5]]),place(padpoly(u32(x,46)),i32(x,34),i32(x,38),f32(x,50)),net_of_conn(u32(x,42)),cidx[w[2]])
# ---- footprint graphics
LM={i:r for r,l in ROLE.items() if r not in('outline','cutout') for i in l}
for L,c,pi,r,i in libs:
    if L not in LM: continue
    C=comps[c]; a=math.radians(C['ang']); ca,sa=math.cos(a),math.sin(a)
    tf=lambda x,y:(C['x']+x*ca-y*sa,C['y']+x*sa+y*ca)
    g,f=libfig(r)
    if 'SOLDER' in LM[L] or 'PASTE' in LM[L]: region(LM[L],xfp(g,C),None,cidx[c])
    elif typ(r)==0x2f1f: strokes(LM[L],f['items'],f['w'],None,cidx[c],tf=tf)
    else: strokes(LM[L],f['items'],5000,None,cidx[c],closed=True,tf=tf,fixw=5000)
for i in by[0x2f20]:
    w=words(i)
    if w[5] in SILK and w[2] in cidx:
        f=fig_surf(i); strokes(LM[w[5]],f['items'],f['w'],None,cidx[w[2]],closed=True,fixw=f['w'])
# ---- copper
for f in lines: strokes(LAY(COP[f['layer']]),f['items'],f['w'],f['net'])
for f in surfs: region(LAY(COP[f['layer']]),mkpoly(f['items'],f['holes'],tol=300),f['net'])
# ---- mechanical
def cutout(items=None,poly=None):
    P=poly_pts(items,100) if items else list(poly.exterior.coords)
    if P[0]==P[-1]: P=P[:-1]
    rec('Region','','KEEPOUT',NM+'NAME= |KEEPOUT=TRUE|ISBOARDCUTOUT=TRUE|KIND=0|SUBPOLYINDEX=-1|ARCRESOLUTION=0.5mil|ISSHAPEBASED=TRUE|MAINCONTOURVERTEXCOUNT=%d'%len(P)+''.join('|KIND%d=0|VX%d=%s|VY%d=%s|CX%d=0mil|CY%d=0mil|SA%d= 0.00000000000000E+0000|EA%d= 0.00000000000000E+0000|R%d=0mil'%(k,k,X(a),k,Y(b),k,k,k,k,k) for k,(a,b) in enumerate(P))+'|HOLECOUNT=0',lead='')
cuts=0
for i in by[0x2f20]:
    w=words(i)
    if w[2]==BOARD and w[5] in ROLE['cutout']: f=fig_surf(i); cutout(items=f['items']); strokes('MECHANICAL1',f['items'],10000,closed=True,fixw=10000); cuts+=1
for i in by[0x2f28]:
    x=noattr(body(i)); xx,yy=i32(x,34),i32(x,38); vx,vy=q30(u32(x,42)),q30(u32(x,46)); L,W=u32(x,50),u32(x,54)
    p=affinity.translate(affinity.rotate(shapely.box(-L/2,-W/2,L/2,W/2),math.degrees(math.atan2(vy,vx)),origin=(0,0)),xx,yy); cutout(poly=p); cuts+=1
    cc=list(p.exterior.coords); [track('MECHANICAL1',*cc[k],*cc[k+1],10000) for k in range(4)]
    warn('Slot at (%.2f, %.2f) mm, %.2f x %.2f mm: assumed rectangular.'%(xx/1e5,yy/1e5,L/1e5,W/1e5))
for i in by[0x2f17]:
    x=noattr(body(i)); pad('MULTILAYER',i32(x,34),i32(x,38),2*u32(x,42),2*u32(x,42),'ROUND',0,'0',None,None,hole=2*u32(x,42),plated=False)
strokes('MECHANICAL1',outl,10000,closed=True,fixw=10000)
# ---- board record
segs,first,last=ring(outl)
if first!=last: segs.append((last[0],last[1],first[0],first[1],None))
def vtx(k,s,x,y):
    if s is None or s[4] is None: return 'KIND%d=0|VX%d=%s|VY%d=%s|CX%d=0mil|CY%d=0mil|SA%d= 0.00000000000000E+0000|EA%d= 0.00000000000000E+0000|R%d=0mil'%(k,k,X(x),k,Y(y),k,k,k,k,k)
    cx,cy,r,cw,full=s[4]; a1=math.degrees(math.atan2(s[1]-cy,s[0]-cx))%360; a2=math.degrees(math.atan2(s[3]-cy,s[2]-cx))%360
    if cw: a1,a2=a2,a1
    if a2<=a1: a2+=360
    if a2>360 : a1-=0
    return 'KIND%d=1|VX%d=%s|VY%d=%s|CX%d=%s|CY%d=%s|SA%d=%s|EA%d=%s|R%d=%s'%(k,k,X(x),k,Y(y),k,X(cx),k,Y(cy),k,E14(a1),k,E14(a2),k,M(r))
V=[vtx(k,s,s[0],s[1]) for k,s in enumerate(segs)]+[vtx(len(segs),None,segs[0][0],segs[0][1])]
b=REF[0].split('|RECORD=Board|')
s0='|RECORD=Board|'+b[1]
s0=re.sub(r'\|KIND0=.*?\|SHELVED',lambda m:'|'+'|'.join(V)+'|SHELVED',s0)
s0=re.sub(r'FILENAME=[^|]*','FILENAME='+os.path.basename(config.OUT),s0)
s0=s0.replace('ORIGINX=0mil','ORIGINX=1000mil').replace('ORIGINY=0mil','ORIGINY=1000mil').replace('SHEETX=1000mil','SHEETX=0mil').replace('SHEETY=1000mil','SHEETY=0mil').replace('SHEETWIDTH=10000mil','SHEETWIDTH=%dmil'%max(8000,int((XMAX-XMIN)/2540+2000))).replace('SHEETHEIGHT=8000mil','SHEETHEIGHT=%dmil'%max(5000,int((YMAX-YMIN)/2540+2000))).replace('DISPLAYUNIT=0','DISPLAYUNIT=1')
names={1:'Side A',32:'Side B',33:'Top Overlay',34:'Bottom Overlay',35:'Top Paste',36:'Bottom Paste',37:'Top Solder',38:'Bottom Solder',55:'Drill Guide',56:'Keep-Out Layer',73:'Drill Drawing',74:'Multi-Layer',75:'Connections',76:'Background',77:'DRC Error Markers',78:'Selections',79:'Visible Grid 1',80:'Visible Grid 2',81:'Pad Holes',82:'Via Holes'}
for k in range(1,31): names[k+1]='Inner %d'%k
for k in range(1,17): names[38+k]='Internal Plane %d'%k; names[56+k]='Mechanical %d'%k
for i,k in COP.items(): names[32 if k==LAST else k+1]=layers[i][1]
chain=list(range(1,NL))+[32]; nx={a:b_ for a,b_ in zip(chain,chain[1:])}; pv={b_:a for a,b_ in nx.items()}
ls=[]
for k in range(1,83):
    ls.append('LAYER%dNAME=%s|LAYER%dPREV=%d|LAYER%dNEXT=%d|LAYER%dMECHENABLED=%s|LAYER%dCOPTHICK=1.4mil|LAYER%dDIELTYPE=0|LAYER%dDIELCONST=4.200|LAYER%dDIELHEIGHT=4mil|LAYER%dDIELMATERIAL=FR-4'%(k,names[k],k,pv.get(k,0),k,nx.get(k,0),k,'TRUE' if k in(57,69,70) else 'FALSE',k,k,k,k,k))
lp=[('TOP','BOTTOM')]+[(LAY(f),LAY(t)) for f,t in sorted({(v['f'],v['t']) for v in insts if v['kind']=='via'}) if (f,t)!=(0,LAST)]
pairs='|'.join('LAYERPAIR%dLOW=%s|LAYERPAIR%dHIGH=%s|LAYERPAIR%dDRILLGUIDE=FALSE|LAYERPAIR%dDRILLDRAWING=FALSE'%(k,a,k,c,k,k) for k,(a,c) in enumerate(lp))
board=s0+'|RECORD=Board|TOPTYPE=3|TOPCONST=3.500|TOPHEIGHT=0.4mil|TOPMATERIAL=Solder Resist|BOTTOMTYPE=3|BOTTOMCONST=3.500|BOTTOMHEIGHT=0.4mil|BOTTOMMATERIAL=Solder Resist|LAYERSTACKSTYLE=0|SHOWTOPDIELECTRIC=FALSE|SHOWBOTTOMDIELECTRIC=FALSE|'+'|'.join(ls)+'|'+pairs
# rules
def rule(kind,**k):
    l=[l for l in REF if l.startswith('|RECORD=DXPRule') and 'RULEKIND=%s|'%kind in l][0]
    for a,v in k.items(): l=re.sub(r'\|%s=[^|]*'%a,lambda m:'|%s=%s'%(a,v),l)
    l=re.sub(r'UNIQUEID=[^|]*','UNIQUEID='+uid(kind+str(k)),l); l=re.sub(r'INDEXFORSAVE=\d+','INDEXFORSAVE=%d'%len(out['Rule']),l); out['Rule'].append(l)
rule('Clearance',GAP='4mil',GENERICCLEARANCE='4mil',PRIORITY='1')
rule('ShortCircuit'); rule('UnRoutedNet'); rule('Width',MINLIMIT='1mil',MAXLIMIT='400mil',PREFEREDWIDTH='10mil')
rule('SolderMaskExpansion',SCOPE1EXPRESSION='IsVia',NAME='SolderMask_Via_Tented',PRIORITY='1',EXPANSION='0mil'); out['Rule'][-1]=out['Rule'][-1].replace('ISTENTINGTOP=FALSE','ISTENTINGTOP=TRUE|ISTENTINGBOTTOM=TRUE')
rule('SolderMaskExpansion',PRIORITY='2',EXPANSION='0mil'); rule('PasteMaskExpansion'); rule('HoleSize'); rule('PolygonConnect'); rule('MinimumSolderMaskSliver'); rule('RoutingVias')
L=[board]+[l for l in REF if re.match(r'\|RECORD=(EngineeringChange|OutputOptions|GerberOptions|AdvancedPlacer|DesignRuleChecker|PinSwap|Testpoint)',l)]
for k in ('Net','Component','Arc','Pad','Via','Track','Text','Region','Rule'): L+=out[k]
open(config.OUT,'wb').write(('\r\n'.join(L)+'\r\n').encode('latin1','replace'))
COUNTS={k:len(v) for k,v in out.items()}; COUNTS['BoardCutout']=cuts
