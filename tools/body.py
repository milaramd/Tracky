"""Coupé shell -> E46 sedan, split into one node per clickable zone. Output assets/body.glb"""
import bpy, sys, json, math, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
import shapely
ROOT='/home/claude/e46/'; TEX='/home/claude/model/source/x/'
bpy.ops.wm.open_mainfile(filepath=ROOT+'tools/norm.blend')
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((np.asarray(x,float)-a)/(b-a),0,1))

# ---------- triangle soup: columns x y z nx ny nz u v ----------
def soup(o):
    me=o.data; me.calc_loop_triangles()
    co=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get('co',co); co=co.reshape(-1,3)
    cn=np.empty(len(me.loops)*3,np.float32); me.corner_normals.foreach_get('vector',cn); cn=cn.reshape(-1,3)
    uv=np.zeros((len(me.loops),2),np.float32)
    if me.uv_layers: a=uv.ravel().copy(); me.uv_layers[0].data.foreach_get('uv',a); uv=a.reshape(-1,2)
    lt=np.empty(len(me.loop_triangles)*3,np.int64); me.loop_triangles.foreach_get('loops',lt)
    vt=np.empty(len(me.loop_triangles)*3,np.int64); me.loop_triangles.foreach_get('vertices',vt)
    mi=np.empty(len(me.loop_triangles),np.int64); me.loop_triangles.foreach_get('material_index',mi)
    T=np.hstack([co[vt],cn[lt],uv[lt]]).reshape(-1,3,8).astype(float)
    return T,vt.reshape(-1,3),mi
def deform(T):
    P=T[...,:3]; y=P[...,1].copy(); z=P[...,2].copy()
    t=ss(.95,1.34,z)
    P[...,1]+=.105*t*ss(.25,1.2,y)*(1-ss(1.9,2.1,y))
    P[...,2]+=.022*t*ss(-.1,.5,y)*(1-ss(1.5,1.95,y))
    P[...,2]-=.024*ss(1.98,2.2,y)*ss(.97,1.04,z)      # lower boot lip than the coupé
    return T
def comps(vt,T):
    # loose components on welded positions
    k=np.round(T[...,:3].reshape(-1,3),4); _,inv=np.unique(k,axis=0,return_inverse=True); inv=inv.reshape(-1,3)
    par=np.arange(inv.max()+1)
    def f(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    for a,b,c in inv:
        ra=f(a); par[f(b)]=ra; par[f(c)]=ra
    return np.array([f(a) for a in inv[:,0]])
def cut(T,fn):
    """split triangles where fn(P)=0; returns (positive, negative)"""
    if not len(T): return T,T
    d=fn(T[...,:3].reshape(-1,3)).reshape(-1,3); d=np.where(np.abs(d)<1e-6,1e-6,d)
    s=d>0; n=s.sum(1); pos=[T[n==3]]; neg=[T[n==0]]
    for want,A,B in((1,pos,neg),(2,neg,pos)):
        m=n==want
        if not m.any(): continue
        t=T[m]; dd=d[m]; lone=(s[m]==(want==1)).argmax(1); r=np.arange(len(t))
        a,b,c=[t[r,(lone+i)%3] for i in range(3)]; da,db,dc=[dd[r,(lone+i)%3] for i in range(3)]
        ab=a+(b-a)*(da/(da-db))[:,None]; ac=a+(c-a)*(da/(da-dc))[:,None]
        A.append(np.stack([a,ab,ac],1)); B.append(np.stack([ab,b,c],1)); B.append(np.stack([ab,c,ac],1))
    return np.concatenate(pos),np.concatenate(neg)
def refine(T,mx,sel):
    for _ in range(7):
        P=T[...,:3]; L=np.stack([np.linalg.norm(P[:,(i+1)%3]-P[:,i],axis=1) for i in range(3)],1)
        m=(L.max(1)>mx)&sel(P)
        if not m.any(): break
        t=T[m]; i=L[m].argmax(1); r=np.arange(len(t)); a,b,c=t[r,i],t[r,(i+1)%3],t[r,(i+2)%3]; h=(a+b)/2
        T=np.concatenate([T[~m],np.stack([a,h,c],1),np.stack([h,b,c],1)])
    return T
def sdf(poly):
    b=poly.boundary; shapely.prepare(poly)
    def f(yz):
        p=shapely.points(yz); d=shapely.distance(b,p); return np.where(shapely.contains(poly,p),d,-d)
    return f

src={}
for o in list(bpy.data.objects):
    if o.type=='MESH': T,vt,mi=soup(o); src[o.name.replace('BMW:','')]=(T,vt,mi,[m.name.replace('BMW:','') for m in o.data.materials])
def find(s): return next(v for k,v in src.items() if s in k)

out={}  # (node, material) -> list of soups
def put(node,mat,T):
    if len(T): out.setdefault((node,mat),[]).append(T)
LR=lambda x:'l' if x>0 else 'r'

# ---------- paint ----------
T,vt,_,_=find('Carpaint'); T=deform(T.copy()); cid=comps(vt,T)
parts=[T[cid==c] for c in np.unique(cid)]; parts.sort(key=lambda p:-len(p)); main,hood,rest=parts[0],parts[1],parts[2:]
put('hood__panel','paint',hood)

def smooth_poly(pts,r=.03): # round convex and concave corners
    p=Polygon(pts); return p.buffer(-r,quad_segs=12).buffer(2*r,quad_segs=12).buffer(-r,quad_segs=12)
def spline(pts,n=60):
    p=np.array(pts,float); t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; q=np.linspace(0,t[-1],n)
    m=np.gradient(p,t,axis=0); i=np.clip(np.searchsorted(t,q,side='right')-1,0,len(t)-2); h=(t[i+1]-t[i])[:,None]; u=((q-t[i])[:,None])/h
    return (2*u**3-3*u**2+1)*p[i]+(u**3-2*u**2+u)*h*m[i]+(-2*u**3+3*u**2)*p[i+1]+(u**3-u**2)*h*m[i+1]
# outlines in side view (y,z)
BP=.335                                            # front/rear door shut line
belt=lambda y:np.interp(y,[-.80,-.66,-.3,.3,.8,1.2,1.3,1.45],[BELT[0]-.004,*BELT,BELT[-1]+.006])
trimT=deform(find('TrafficOpaque')[0].copy())
def tree(T): 
    P=T[...,:3].reshape(-1,3); return BVHTree.FromPolygons([tuple(p) for p in P],[(i,i+1,i+2) for i in range(0,len(P),3)])
opq,ovt,omi,_=find('TrafficOpaque'); ocid=comps(ovt,opq); opq=deform(opq.copy())
ocomp=[(opq[ocid==c],omi[ocid==c][0]) for c in np.unique(ocid)]
wintrim=[p for p,_ in ocomp if len(p)>200 and abs(p[...,0]).min()>.5 and p[...,1].min()<-.5 and p[...,1].max()>1.2]
assert len(wintrim)==2
# belt line = lower edge of the window trim
wl=next(p for p in wintrim if p[...,0].mean()>0)[...,:3].reshape(-1,3)
BELT=[]
for y in [-.66,-.3,.3,.8,1.2,1.3]:
    hits=[]
    P=next(p for p in wintrim if p[...,0].mean()>0)[...,:3]
    for t in P:
        for i in range(3):
            a,b=t[i],t[(i+1)%3]
            if (a[1]-y)*(b[1]-y)<0: hits.append(a[2]+(b[2]-a[2])*(y-a[1])/(b[1]-a[1]))
    BELT.append(min(hits)-.004)
print('belt',np.round(BELT,3))

rear_edge=spline([(1.300,float(belt(1.300))),(1.262,.86),(1.180,.755),(1.055,.655),(.955,.56),(.895,.45),(.872,.319)])
front_edge=spline([(-.731,.319),(-.731,.55),(-.730,.73),(-.720,.79),(-.700,.845),(-.664,float(belt(-.655))-.004)])
topy=np.linspace(-.664,1.300,60)
full=Polygon(np.r_[front_edge,np.c_[topy,belt(topy)][1:-1],rear_edge]).buffer(0)
G=.0022
fdoor=full.intersection(Polygon([(-2,0),(BP-G,0),(BP-G,2),(-2,2)])); rdoor=full.intersection(Polygon([(BP+G,0),(3,0),(3,2),(BP+G,2)]))
hole=full.buffer(.0035,join_style='mitre')

mT=tree(main)
Y=np.arange(-.80,1.36,.0125); Z=np.arange(.29,1.0,.0115)
def height(tr,Y,Z,sg):
    H=np.full((len(Y),len(Z)),np.nan)
    for i,y in enumerate(Y):
        for j,z in enumerate(Z):
            h=tr.ray_cast(Vector((sg*1.3,y,z)),Vector((-sg,0,0)))
            if h[0] is not None and h[0].x*sg>.45: H[i,j]=h[0].x*sg
    return H
def inpaint(H,mask):
    H=H.copy(); H[mask]=np.nan
    for j in range(H.shape[1]):
        c=H[:,j]; ok=~np.isnan(c)
        if ok.sum()>3: H[:,j]=np.interp(np.arange(len(c)),np.flatnonzero(ok),c[ok])
    for i in range(H.shape[0]):
        c=H[i]; ok=~np.isnan(c)
        if ok.any(): H[i]=np.interp(np.arange(len(c)),np.flatnonzero(ok),c[ok])
    return H
def grid(H,Y,Z,sg,off=0):
    gy,gz=np.gradient(H,Y,Z); N=np.stack([np.ones_like(H),-gy,-gz],-1); N/=np.linalg.norm(N,axis=-1,keepdims=True)
    P=np.stack([H,*np.meshgrid(Y,Z,indexing='ij')],-1)-N*off
    V=np.concatenate([P,N,np.zeros(H.shape+(2,))],-1); V[...,0]*=sg; V[...,3]*=sg
    a,b,c,d=V[:-1,:-1],V[1:,:-1],V[1:,1:],V[:-1,1:]
    q=np.concatenate([np.stack([a,b,c],-2).reshape(-1,3,8),np.stack([a,c,d],-2).reshape(-1,3,8)])
    return q if sg>0 else q[:,::-1]
def clip(T,poly):
    f=sdf(poly); return cut(T,lambda P:f(P[:,1:]))
def rim(poly,H,Y,Z,sg,depth=.012):
    """short inward return along a panel edge so gaps read as gaps"""
    from numpy import interp
    c=np.array(poly.exterior.coords); L=LineString(c); s=np.linspace(0,L.length,int(L.length/.012)); q=np.array([L.interpolate(v).coords[0] for v in s])
    iy=np.clip((q[:,0]-Y[0])/(Y[1]-Y[0]),0,len(Y)-1.001); iz=np.clip((q[:,1]-Z[0])/(Z[1]-Z[0]),0,len(Z)-1.001); a,b=iy.astype(int),iz.astype(int); u,v=iy-a,iz-b
    x=H[a,b]*(1-u)*(1-v)+H[a+1,b]*u*(1-v)+H[a,b+1]*(1-u)*v+H[a+1,b+1]*u*v
    cc=np.array(poly.centroid.coords[0]); n=q-cc; n/=np.linalg.norm(n,axis=1,keepdims=True)
    o=np.c_[x*sg,q,np.zeros(len(q)),n,np.zeros((len(q),2))]; i=o.copy(); i[:,0]-=sg*depth
    A,B,C,D=o[:-1],o[1:],i[1:],i[:-1]; return np.concatenate([np.stack([A,B,C],1),np.stack([A,C,D],1)])
zz=np.meshgrid(Y,Z,indexing='ij'); Hs={}
body=refine(main,.035,lambda P:(np.abs(P[...,0]).min(1)>.6)&(P[...,1].max(1)>-.95)&(P[...,1].min(1)<1.3)&(P[...,2].min(1)<1.0))
for sg in(1,-1):
    H=height(mT,Y,Z,sg)
    m=(zz[0]>.27)&(zz[0]<.66)                       # coupé door edge + handle recess
    m|=(zz[0]>-.745)&(zz[0]<-.688)&(zz[1]<.80); m|=(zz[0]>-.735)&(zz[0]<-.60)&(zz[1]>=.80); m|=(zz[1]<.325)
    m|=np.abs(np.gradient(H,axis=0))>.006
    H=inpaint(H,m)
    for _ in range(2):  H[1:-1]=(H[:-2]+2*H[1:-1]+H[2:])/4
    Hs[sg]=H; g=grid(H,Y,Z,sg); s=LR(sg)
    for n,p in(('f',fdoor),('r',rdoor)):
        put(f'door-{n}{s}__panel','paint',clip(g,p)[0]); put(f'door-{n}{s}__panel','gap',rim(p,H,Y,Z,sg))
    put(f'sill__backing-{s}','gap',clip(grid(H,Y,Z,sg,.013),full.buffer(.012))[0])
    for n,p in(('f',fdoor),('r',rdoor)):
        c=lambda y:.5835+.0265*y
        st_=Polygon([(-2,c(-2)-.019),(2,c(2)-.019),(2,c(2)+.019),(-2,c(-2)+.019)]).intersection(p.buffer(-.002))
        put(f'door-{n}{s}__strip','paint',clip(grid(H,Y,Z,sg,-.009),st_)[0]); put(f'door-{n}{s}__strip','paint',rim(st_,H+.009,Y,Z,sg,.011))
    side,other=cut(body,lambda P:P[:,0]*sg-.62)
    f=sdf(hole); near,far=cut(side,lambda P:f(P[:,1:]))
    body=np.concatenate([other,far])
hx=lambda sg,y,z:Hs[sg][int(round((y-Y[0])/.0125)),int(round((z-Z[0])/.0115))]
# loose paint pieces
for p in rest:
    c=p[...,:3].reshape(-1,3); lo,hi=c.min(0),c.max(0); m=(lo+hi)/2; s=LR(m[0]); sg=1 if m[0]>0 else -1
    if len(p)>400: pass
    elif m[1]>2.2 and abs(m[0])<.1 or m[1]>2.2: put('trunk__trim','paint',p)
    elif m[1]<-1.9:
        if m[2]>.6: put('hood__badge-seat','paint',p)
    elif m[2]>.8 and .3<m[1]<.6 and abs(m[0])>.8:
        for d,n in((-.265,'f'),(.575,'r')):
            q=p.copy(); q[...,1]+=d; q[...,0]+=hx(sg,m[1]+d,.86)*sg-hx(sg,m[1],.86)*sg; put(f'door-{n}{s}__handle','paint',q)
    elif lo[1]<-.7 and hi[2]-lo[2]>.4: 
        # skirt below the doors: keep only what lies outside the new doors
        put(f'sill__panel-{s}','paint',clip(refine(p,.03,lambda P:np.ones(len(P),bool)),hole)[1])
    elif m[2]>.66 and m[1]>1.5: put('quarter-r__fuel-flap','paint',p)
    elif .5<m[2]<.65:
        q=refine(p,.03,lambda P:np.ones(len(P),bool)); q=clip(q,hole)[1]
        a,b=cut(q,lambda P:-.6-P[:,1]); put(f'fender-f{s}__strip','paint',a); put(f'quarter-{s}__strip','paint',b)
    else: put(f'fender-f{s}__trim' if m[1]<0 else f'quarter-{s}__trim','paint',p)
# main shell by seams
b,body=cut(body,lambda P:np.minimum(.538-P[:,2],-1.40-P[:,1])); put('bumper-front__cover','paint',b)
b,body=cut(body,lambda P:np.minimum(.672-P[:,2],P[:,1]-1.42)); put('bumper-rear__cover','paint',b)
tw=lambda z:np.interp(z,[.69,.72,.96,1.06],[.445,.462,.578,.615])
b,body=cut(body,lambda P:np.minimum.reduce([tw(P[:,2])-np.abs(P[:,0]),P[:,1]-1.70,P[:,2]-.692])); put('trunk__lid','paint',b)
for sg in(1,-1):
    s=LR(sg)
    h,body=cut(body,lambda P:P[:,0]*sg)
    f,h=cut(h,lambda P:np.minimum(-.69-P[:,1],1.0-P[:,2])); put(f'fender-f{s}__panel','paint',f)
    lo,h=cut(h,lambda P:np.minimum(.335-P[:,2],.93-P[:,1])); put(f'sill__panel-{s}','paint',lo)
    q,h=cut(h,lambda P:np.maximum(np.minimum(P[:,1]-.70,.94-P[:,2]),P[:,1]-(1.36+(1.36-P[:,2])*.35))); put(f'quarter-{s}__panel','paint',q)
    put('roof__panel','paint',h)

# ---------- greenhouse sides: coupé opening replaced by the sedan's (door windows, fixed quarter light, Hofmeister kink) ----------
from scipy.sparse import lil_matrix; from scipy.sparse.linalg import spsolve
T3,v3,_,_=find('TrafficGlassOpaque'); c3=comps(v3,T3); T3=deform(T3.copy())
Tg,vg,mg,_=find('TrafficLightGlass'); cg=comps(vg,Tg); Tg=deform(Tg.copy())
def isside(p): return abs(p[...,0]).min()>.5 and p[...,2].min()>.88 and p[...,1].max()>.5
op=[T3[c3==c] for c in np.unique(c3)]; cl=[(Tg[cg==c],mg[cg==c][0]) for c in np.unique(cg)]
def smooth_fill(H,known,it=2):
    """membrane+plate fill of unknown cells from known ones"""
    n,m=H.shape; idx=-np.ones(H.shape,int); u=np.argwhere(~known); idx[~known]=np.arange(len(u)); A=lil_matrix((len(u),len(u))); B=np.zeros(len(u))
    st=[(0,0,20),(1,0,-8),(-1,0,-8),(0,1,-8),(0,-1,-8),(1,1,2),(1,-1,2),(-1,1,2),(-1,-1,2),(2,0,1),(-2,0,1),(0,2,1),(0,-2,1)]
    for r,(i,j) in enumerate(u):
        for di,dj,w in st:
            a,b=min(max(i+di,0),n-1),min(max(j+dj,0),m-1)
            if known[a,b]: B[r]-=w*H[a,b]
            else: A[r,idx[a,b]]+=w
    R=H.copy(); R[~known]=spsolve(A.tocsr(),B); return R
def big(p): return max(getattr(p,'geoms',[p]),key=lambda g:g.area)
mainD,mainPaint=tree(np.concatenate(list(out[('roof__panel','paint')])+list(out[('quarter-l__panel','paint')])+list(out[('quarter-r__panel','paint')])+list(out[('fender-fl__panel','paint')])+list(out[('fender-fr__panel','paint')]))),None
KINK=1.322
TOPZ=lambda y:float(np.interp(y,[.10,.35,.60,.82,1.05,1.16],[1.348,1.352,1.350,1.340,1.306,1.265]))
for sg in(1,-1):
    S=np.concatenate([p for p in op+[q for q,_ in cl] if isside(p) and p[...,0].mean()*sg>0]); s=LR(sg)
    old=Polygon(big(unary_union([Polygon(t[:,1:3]).buffer(.001) for t in S]).buffer(.03,join_style='mitre').buffer(-.031,join_style='mitre')).exterior)
    # old outline is kept ahead of the B-pillar, the rest is the sedan's
    top=lambda y:max(q[1] for q in old.intersection(LineString([(y,0),(y,2)])).coords)
    bot=lambda y:float(belt(y))+.012
    y1=.10
    tail=spline([(y1,top(y1)),(.35,TOPZ(.35)),(.60,TOPZ(.60)),(.82,TOPZ(.82)),(1.05,TOPZ(1.05)),(1.16,TOPZ(1.16)-.002)],40)
    rear=spline([(1.16,TOPZ(1.16)-.002),(1.245,1.212),(1.315,1.150),(1.358,1.090)],24)
    kink=spline([(1.358,1.090),(1.366,1.060),(1.355,1.026),(KINK,bot(KINK))],20)
    low=[(y,bot(y)) for y in np.linspace(KINK,y1,30)[1:]]
    front=old.intersection(Polygon([(-2,0),(y1,0),(y1,2),(-2,2)])); front=front.intersection(Polygon([(-2,2)]+[(y,bot(y)) for y in np.linspace(-1,.4,30)]+[(.4,2)]))
    dlo=big(unary_union([front.buffer(1e-4),Polygon(np.r_[tail,rear[1:],kink[1:],low]).buffer(1e-4)])); dlo=dlo.buffer(-.008,quad_segs=8).buffer(.008,quad_segs=8)
    Yg=np.arange(-.62,1.62,.0125); Zg=np.arange(.90,1.41,.011); yy,zg=np.meshgrid(Yg,Zg,indexing='ij')
    Hb=height(mainD,Yg,Zg,sg); Hgl=height(tree(S),Yg,Zg,sg); ok=~np.isnan(Hgl)
    B=lambda y,z:np.stack([np.ones_like(y),y,z,y*y,y*z,z*z,y**3,z**3],-1)
    k=np.linalg.lstsq(B(yy[ok],zg[ok]),Hgl[ok],rcond=None)[0]; fit=B(yy,zg)@k
    fo=sdf(old); d=fo(np.c_[yy.ravel(),zg.ravel()]).reshape(yy.shape)
    m_=np.where(yy>1.0,.045,.022); body_ok=(d<-m_)&~np.isnan(Hb); inner=(d>.05)&(sdf(dlo)(np.c_[yy.ravel(),zg.ravel()]).reshape(yy.shape)>.02)
    H=np.where(body_ok,Hb,np.where(inner,fit+.004,np.nan)); known=~np.isnan(H)
    roofz=np.array([max([zv for zv,h in zip(Zg,Hb[i]) if not np.isnan(h)] or [0]) for i in range(len(Yg))])
    solve=(d>-m_)|np.isnan(Hb); H[solve&~inner]=np.nan; known=~np.isnan(H); known|=(d<-.075)
    H=np.where(np.isnan(H),np.where(np.isnan(Hb),fit,Hb),H) if known.all() else smooth_fill(np.nan_to_num(H,nan=.6),known)
    # region of the shell that is swapped
    zone=unary_union([old.buffer(.018),dlo.buffer(.018),old.intersection(Polygon([(1.0,0),(2,0),(2,2),(1.0,2)])).buffer(.052)]).intersection(Polygon([(-.40,0),(2,0),(2,2),(-.40,2)]))
    lowcut=Polygon([(-2,2)]+[(y,float(belt(min(y,1.44)))-.004) for y in np.linspace(-.66,1.6,60)]+[(2,2)]); zone=big(zone.intersection(lowcut))
    fz=sdf(zone)
    for key in list(out):
        if key[1]!='paint' or key[0] not in('roof__panel',f'quarter-{s}__panel',f'fender-f{s}__panel',f'sill__panel-{s}'): continue
        L=[]
        for t in out[key]:
            a_,b_=cut(t,lambda P:P[:,0]*sg-.40); b1,b2=cut(b_,lambda P:P[:,0]*sg*1.0+10) if len(b_) else (b_,b_)
            a_=refine(a_,.03,lambda P:np.ones(len(P),bool)); keep=cut(a_,lambda P:fz(P[:,1:]))[1]; L+= [keep,b_]
        out[key]=L
    g=grid(H,Yg,Zg,sg)
    ring=dlo.buffer(.011,quad_segs=8)
    pp=clip(g,zone)[0]; pp=clip(pp,dlo.buffer(.004))[1]
    # borrow the shell's own normals towards the join so the patch disappears under reflections
    W=np.concatenate([t for key in out if key[1]=='paint' and key[0] in('roof__panel',f'quarter-{s}__panel',f'fender-f{s}__panel') for t in out[key]]).reshape(-1,8); W=W[W[:,0]*sg>.4]
    from scipy.spatial import cKDTree
    q=pp.reshape(-1,8); dd,ii=cKDTree(W[:,:3]).query(q[:,:3],k=6); w=1/(dd+1e-3); nn=(W[ii,3:6]*w[...,None]).sum(1); nn/=np.linalg.norm(nn,axis=1,keepdims=True)
    e=np.exp(-(np.maximum(fz(q[:,1:3]),0)/.030)**2)[:,None]*((nn*q[:,3:6]).sum(1)>.6)[:,None]; n_=q[:,3:6]*(1-e)+nn*e; q[:,3:6]=n_/np.linalg.norm(n_,axis=1,keepdims=True); pp=q.reshape(-1,3,8)
    put('roof__panel','paint',clip(clip(grid(H,Yg,Zg,sg,.005),zone.buffer(.016))[0],dlo.buffer(.004))[1])
    a_,b_=cut(pp,lambda P:np.maximum(1.362-P[:,1],P[:,2]-1.20)); put('roof__panel','paint',a_); put(f'quarter-{s}__panel','paint',b_)
    tr=clip(clip(grid(H,Yg,Zg,sg,-.003),ring)[0],dlo)[1]; put('glass-side__trim-'+s,'chrome',tr); put('glass-side__trim-'+s,'trim',rim(ring,H+.003,Yg,Zg,sg,.010))
    inn=dlo.buffer(-.017,join_style='mitre'); st=lambda c,w,l=.055:Polygon([(c-w,.8),(c+w,.8),(c+w+l,1.5),(c-w+l,1.5)])
    pillar=st(.365,.046,.075); div=st(1.033,.012,.012)
    gl=sorted([q for q in inn.difference(pillar).difference(div).geoms if q.area>.004],key=lambda q:q.centroid.x)
    print('glass panes',s,np.round(dlo.bounds,3),[round(q.area,3) for q in gl]); assert len(gl)==3
    gl=[q.buffer(-.012,quad_segs=8).buffer(.012,quad_segs=8) for q in gl]
    gg=grid(H,Yg,Zg,sg,.005)
    for q,n in zip(gl,('f','r','q')): put(f'glass-side__{n}{s}','glass',clip(gg,q)[0])
    fr=clip(grid(H,Yg,Zg,sg,.001),dlo)[0]
    for q in gl: fr=clip(fr,q)[1]
    low_=Polygon([(-.43,0),(1.34,0),(1.34,float(belt(1.34))+.013),*[(y,float(belt(y))+.013) for y in np.linspace(1.30,-.43,30)]]).intersection(dlo.buffer(.012))
    lo_=Polygon([(-.43,0),*[(y,float(belt(y))+.002) for y in np.linspace(-.43,1.34,30)],(1.34,0)]); put('glass-side__trim-'+s,'chrome',clip(grid(H,Yg,Zg,sg,-.004),low_.difference(lo_).buffer(0))[0])
    split=st(.339,.0025,.085); put('glass-side__frame-'+s,'trim',clip(fr,split)[1]); put('glass-side__frame-'+s,'gap',clip(grid(H,Yg,Zg,sg,.007),split.intersection(dlo))[0])
    # what is left of the old trim: the mirror triangle
    DLOK=globals().setdefault('KEEP',{}); DLOK[sg]=-.40
for p in op:
    c=p[...,:3].reshape(-1,3).mean(0); s=LR(c[0])
    if isside(p): continue
    if len(p)<10: put('lighting-int__mirror-glass','trim',p)
    elif abs(c[0])>.7: pass
    elif c[1]<0: put('windscreen__surround','trim',p)
    else: put('rear-window__surround','trim',p)
for p,mi in cl:
    c=p[...,:3].reshape(-1,3); lo,hi=c.min(0),c.max(0); m=(lo+hi)/2; s=LR(m[0])
    if isside(p): continue
    if m[1]>1.9: put('trunk__plate-light' if m[2]>.87 and abs(m[0])<.2 else (f'taillight-{s}__lens' if m[2]>.6 else 'bumper-rear__reflector'),'tail' if m[2]<.87 else 'glass',p) if m[2]<.6 or m[2]>.87 else [put(f'taillight-{s}__lens',mm,q) for mm,q in zip(('tailamber','tail'),cut(p,lambda P:P[:,2]-.878))]
    elif m[1]<-1.7 and m[2]>.5:
        a,b=cut(p,lambda P:.625-np.abs(P[:,0])); put(f'headlight-{s}__lens','lens',a); put('indicator__front-'+s,'amber',b)
    elif m[1]<-1.7: pass
    elif abs(m[0])>.8: put('indicator__side-'+s,'amber',p)
    elif m[1]<0: put('windscreen__glass','glass',p)
    else: put('rear-window__glass','glass',p)
# ---------- lights, trims, badges ----------
T,vt,_,_=find('M_TrafficLight_Max'); c=comps(vt,T); T=deform(T.copy())
for k in np.unique(c):
    p=T[c==k]; m=p[...,:3].reshape(-1,3).mean(0); s=LR(m[0])
    n='taillight-'+s if m[1]>1.9 and m[2]>.6 else 'bumper-rear' if m[1]>1.9 else 'headlight-'+s if m[1]<-1.7 and m[2]>.5 else 'fog-'+s if m[1]<-1.7 else 'indicator' if abs(m[0])>.8 else 'lighting-int'
    if n.startswith('fog'): continue
    if m[1]>1.9 and m[2]>.87 and abs(m[0])<.2: n='trunk'
    put(n+'__inner','lighttex',p)
for p,mi in ocomp:
    c=p[...,:3].reshape(-1,3); lo,hi=c.min(0),c.max(0); m=(lo+hi)/2; s=LR(m[0])
    if any(p is w for w in wintrim):
        q=refine(p,.02,lambda P:np.ones(len(P),bool)); put('glass-side__trim-'+s,'chrome',cut(q,lambda P:-.40-P[:,1])[0]); continue
    if .30<m[1]<.62 and .78<m[2]<.93 and abs(m[0])>.78: continue   # coupé lock and latch outline
    if abs(m[0])>.75 and -.55<m[1]<-.35 and m[2]>.92: continue   # coupé mirror glass and foot gasket: the coupé mirror itself is not used, these stayed behind as floating fins
    if m[1]<-1.95 and m[2]>.55 and abs(m[0])<.3: put('grille__kidney-'+s,'chrome' if len(p)>200 else 'trim',p)
    elif len(p)>800:
        a,b=cut(p,lambda P:-1.4-P[:,1]); _c=b[...,:3].mean(1); b=b[~((_c[:,1]<-.955)&(abs(_c[:,0])<.74)&(_c[:,2]>.70))]; put('windscreen__cowl','trim',b)
    elif m[1]<-1.7 and len(p)>190: pass
    elif m[1]>1.9 and m[2]<.36 and abs(m[0])>.4 and len(p)>150: put('exhaust-rear__tips','chrome',p)
    elif m[1]>1.9 and m[2]<.7 or (hi[1]>2.2 and lo[1]<1.6 and hi[2]<.75): put('bumper-rear__trim','trim',p)
    elif hi[1]>2.2 and lo[1]<1.3: put('rear-window__seal','trim',p)
    elif m[1]>1.7: put('trunk__seal','trim',p)
    elif -1.1<m[1]<-.5 and m[2]>.85: put('wipers__arms','trim',p)
    elif m[1]<-1.4: pass
    else: put('windscreen__trim','trim',p)
pr=deform(find('LicensePlate')[0].copy())[...,:3].reshape(-1,3); PLATE_R=(pr.max(0)[1],(pr.min(0)[2]+pr.max(0)[2])/2)
for k,(T,_,_,_) in src.items():
    if 'Badge' in k and not k.startswith('w'):
        T=deform(T.copy()); m=T[...,:3].reshape(-1,3).mean(0); put('badges__'+('rear' if m[1]>1 else 'front') if abs(m[1])>1.5 else 'hood__washer-jets','badge',T)
# ---------- interior ----------
T,vt,_,_=find('Interior_Max'); c=comps(vt,T); T=deform(T.copy())
for k in np.unique(c):
    p=T[c==k]; q=p[...,:3].reshape(-1,3); lo,hi=q.min(0),q.max(0); m=(lo+hi)/2; s=LR(m[0])
    if len(p)>1000:
        a,b=cut(p,lambda P:-.32-P[:,1]); put('dash__panel','interior',a)
        a,b=cut(b,lambda P:np.abs(P[:,0])-.63); a,h=cut(a,lambda P:1.02-P[:,2]); put('door-panels__cards','interior',a)
        h=np.concatenate([h,b]); a,b=cut(h,lambda P:P[:,2]-.95); put('roof__headliner','interior',a); put('console__floor-trim','interior',b); continue
    n='steering-wheel__wheel' if .1<m[0]<.56 and m[1]<-.1 and len(p)>200 else 'cluster__gauges' if .1<m[0]<.56 and m[1]<-.38 else 'steering-wheel__stalks' if .1<m[0]<.66 and m[1]<-.12 and m[2]>.7 else 'radio__face' if abs(m[0])<.14 and m[1]<-.3 else 'door-panels__pockets' if abs(m[0])>.6 else 'lighting-int__roof' if m[2]>1.17 and abs(m[0])<.2 else 'handbrake__lever' if m[2]<.63 and abs(m[0])<.12 and len(p)<20 else 'console__centre' if abs(m[0])<.05 and m[2]<.6 else 'seats__'+('rear' if m[1]>.7 else 'front-'+s)
    put(n,'interior',p)
# ---------- sedan front bumper: plain face, rectangular fogs, slatted lower grille ----------
def quad(P,N,uv=None):
    P=np.array(P,float); N=np.array(N,float); uv=np.array(uv if uv is not None else [[0,0]]*4,float); V=np.concatenate([P,np.tile(N,(4,1)),uv],1); return np.stack([V[[0,1,2]],V[[0,2,3]]])
bump=np.concatenate(out[('bumper-front__cover','paint')]); bT=tree(bump)
Xf=np.arange(-.80,.8001,.0125); Zf=np.arange(.185,.545,.010); HF=np.full((len(Xf),len(Zf)),np.nan)
for i_,x in enumerate(Xf):
    for j_,z in enumerate(Zf):
        h_=bT.ray_cast(Vector((x,-2.6,z)),Vector((0,1,0)))
        if h_[0] is not None and h_[0].y<-1.62: HF[i_,j_]=-h_[0].y
xx,zf=np.meshgrid(Xf,Zf,indexing='ij'); hole_=(np.abs(xx)<.715)&(zf<.448); kn=~np.isnan(HF)&~hole_; kn|=np.abs(xx)>.77
HF=smooth_fill(np.where(np.isnan(HF),1.65,HF),kn); HF=(HF+HF[::-1])/2
def fgrid(off=0):
    gx,gz=np.gradient(HF,Xf,Zf); N=np.stack([-gx,-np.ones_like(HF),-gz],-1); N/=np.linalg.norm(N,axis=-1,keepdims=True)
    P=np.stack([xx,-HF,zf],-1)-N*off; V=np.concatenate([P,N,np.zeros(HF.shape+(2,))],-1)
    a,b,c,d=V[:-1,:-1],V[1:,:-1],V[1:,1:],V[:-1,1:]; return np.concatenate([np.stack([a,b,c],-2).reshape(-1,3,8),np.stack([a,c,d],-2).reshape(-1,3,8)])
def fclip(T,poly): f=sdf(poly); return cut(T,lambda P:f(P[:,[0,2]]))
box=lambda x0,z0,x1,z1,r=.012:Polygon([(x0,z0),(x1,z0),(x1,z1),(x0,z1)]).buffer(-r).buffer(r,quad_segs=8)
def frim(poly,depth):
    q=np.array([poly.exterior.interpolate(v).coords[0] for v in np.linspace(0,poly.length,int(poly.length/.012))]); ix=np.clip((q[:,0]-Xf[0])/.0125,0,len(Xf)-1.001); iz=np.clip((q[:,1]-Zf[0])/.010,0,len(Zf)-1.001); a,b=ix.astype(int),iz.astype(int); u,v=ix-a,iz-b
    y=-(HF[a,b]*(1-u)*(1-v)+HF[a+1,b]*u*(1-v)+HF[a,b+1]*(1-u)*v+HF[a+1,b+1]*u*v); n=np.array(poly.centroid.coords[0])-q; n/=np.linalg.norm(n,axis=1,keepdims=True)
    o=np.c_[q[:,0],y,q[:,1],n[:,0],np.zeros(len(q)),n[:,1],np.zeros((len(q),2))]; i=o.copy(); i[:,1]+=depth; A,B,C,D=o[:-1],o[1:],i[1:],i[:-1]; return np.concatenate([np.stack([A,B,C],1),np.stack([A,C,D],1)])
swap=box(-.705,.150,.705,.444,.004); face=refine(bump,.03,lambda P:P[...,1].min(1)<-1.7); f_,b_=cut(face,lambda P:-1.72-P[:,1]); f_=fclip(f_,swap)[1]
grl=box(-.47,.250,.47,.318,.022); fogs=[box(.435,.352,.615,.402,.014),box(-.615,.352,-.435,.402,.014)]
pf=fclip(fgrid(),swap.buffer(.004))[0]; pf=fclip(pf,Polygon([(-.9,.222),(-.66,.206),(.66,.206),(.9,.222),(.9,.6),(-.9,.6)]))[0]
for q in(grl,*fogs): pf=fclip(pf,q)[1]
out[('bumper-front__cover','paint')]=[f_,b_,pf]
put('bumper-front__lower-grille','trim',fclip(fgrid(.045),grl.buffer(.006))[0]); put('bumper-front__lower-grille','trim',frim(grl,.045))
for z in(.266,.284,.302): 
    bar=box(-.47,z-.0035,.47,z+.0035,.002).intersection(grl); put('bumper-front__lower-grille','trim',fclip(fgrid(.006),bar)[0]); put('bumper-front__lower-grille','trim',frim(bar,.03) if bar.geom_type=='Polygon' else np.zeros((0,3,8)))
for x in np.linspace(-.40,.40,9): put('bumper-front__lower-grille','trim',fclip(fgrid(.012),box(x-.002,.250,x+.002,.318,.0005).intersection(grl))[0])
for q in fogs:
    s_=LR(q.centroid.x); put(f'fog-{s_}__bezel','trim',frim(q,.03)); x0,z0,x1,z1=q.bounds; sg=1 if x0>0 else -1
    lens=box(min(sg*.475,sg*.606),.359,max(sg*.475,sg*.606),.395,.010); put(f'fog-{s_}__lens','lens',fclip(fgrid(.008),lens)[0]); put(f'fog-{s_}__inner','chrome',fclip(fgrid(.022),lens)[0]); put(f'fog-{s_}__bezel','trim',fclip(fclip(fgrid(.010),q)[0],lens)[1])
put('bumper-front__moulding','trim',fclip(fgrid(-.004),box(-.77,.470,.77,.516,.008))[0]); 
def plate(x0,x1,z0,z1,y,front):
    n=[0,-1 if front else 1,0]; c=[(x0,z0),(x1,z0),(x1,z1),(x0,z1)]; u=[(0,0),(1,0),(1,1),(0,1)] if front else [(1,0),(0,0),(0,1),(1,1)]
    return quad([(a,y,b) for a,b in c],n,u)
yp=-HF[len(Xf)//2-20:len(Xf)//2+20,int((.415-.185)/.010)].max()-.010; put('bumper-front__plate','plate',plate(-.26,.26,.36,.47,yp,True)); put('bumper-front__plate-holder','trim',quad([(-.265,yp+.003,.355),(.265,yp+.003,.355),(.265,yp+.003,.475),(-.265,yp+.003,.475)],[0,-1,0]))
put('trunk__plate','plate',plate(-.26,.26,PLATE_R[1]-.055,PLATE_R[1]+.055,PLATE_R[0]+.004,False))
# ---------- standard sedan mirrors ----------
def smoothn(T):
    """area-weighted vertex normals over welded positions (winding decides the side)"""
    P=T[...,:3]; f=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); _,iv=np.unique(np.round(P.reshape(-1,3),6),axis=0,return_inverse=True); iv=iv.reshape(-1); n=np.zeros((iv.max()+1,3)); np.add.at(n,iv,np.repeat(f,3,0))
    n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12); T=T.copy(); T[...,3:6]=n[iv].reshape(-1,3,3); return T
def loft(R):
    """closed rings (k,n,3) -> smooth triangles; outside is where ring direction x loft direction points"""
    R=np.asarray(R,float); R=np.concatenate([R,R[:,:1]],1); W=np.concatenate([R,np.zeros(R.shape[:2]+(5,))],-1); a,b,c,d=W[:-1,:-1],W[1:,:-1],W[1:,1:],W[:-1,1:]
    T=np.concatenate([np.stack([a,c,b],-2).reshape(-1,3,8),np.stack([a,d,c],-2).reshape(-1,3,8)]); g=np.linalg.norm(np.cross(T[:,1,:3]-T[:,0,:3],T[:,2,:3]-T[:,0,:3]),axis=1); return smoothn(T[g>1e-10])
def flipx(T): T=T.copy(); T[...,0]*=-1; T[...,3]*=-1; return T[:,::-1]
# housing frame: a across (-1 door side .. 1 tip), z up, f forward from the rim of the glass opening
MC,MW,MH,NV=(.884,-.402,.985),.104,.065,64
_t=np.linspace(-np.pi,np.pi,NV,endpoint=False); _p=lambda w,e:np.sign(w)*np.abs(w)**(2/e); _ca,_cz=_p(np.cos(_t),4.8),_p(np.sin(_t),4.8)
def mring(inset,f,k=1.):
    """outline of the opening, inset by a distance and scaled by k, pushed f*depth forward (f<=0: metres to the rear)"""
    a=_ca*(MW-inset)/MW*k; z=_cz*(MH-inset)*k; z=z*(1-.045*a); D=.116-.021*a-.006*a*a      # tip is a little lower and shallower
    fw=np.where(f>0,f*D,f); return np.stack([MC[0]+a*MW,MC[1]+.010*a-fw-.05*z*(f<=0)-.05*z*(f>0),MC[2]+z],-1)
ps=np.linspace(np.pi/2,0,19); front=[mring(0,max(float(np.sin(q))**(2/3.7),1e-9),float(np.cos(q))**(2/3.7) if q<1.57 else 0.) for q in ps]
lip=[mring(.004*(1-np.cos(q)),-.004*np.sin(q)) for q in np.linspace(0,np.pi,6)[1:]]
fwd=lambda R,d:np.stack([R[:,0],R[:,1]-d,R[:,2]],-1)
r0=mring(.008,0); well=[r0,fwd(mring(.0095,0),.005),fwd(mring(.0125,0),.010)]; glass_=[fwd(mring(.0115,0),.0085)]+[fwd(mring(.0115,0,k),.0085-.0015*(1-k*k)) for k in(.8,.5,0.)]
# arm: from inside the sail panel into the lower inner corner of the housing
arm=[]
for q in np.linspace(0,1,11):
    e=(1-q)**2.2; hy=.036+.022*e; hz=.022+.010*e; t_=np.linspace(-np.pi,np.pi,28,endpoint=False)
    arm.append(np.stack([np.full(28,.715+.100*q),-.468-.012*(1-q)+hy*_p(np.cos(t_),2.8),.951+.004*q+hz*_p(np.sin(t_),2.8)],-1))
# sail panel: tucked under the chrome in front, proud of the glass behind, with a plinth that closes the shelf down to the door skin
_F=np.array([(-.64,.930,.750),(-.62,.940,.749),(-.60,.945,.749),(-.56,.980,.733),(-.50,1.020,.715),(-.45,1.050,.702),(-.43,1.070,.693),(-.41,1.085,.687),(-.40,1.06,.698),(-.40,1.04,.706),(-.40,1.0,.721),(-.40,.96,.736),(-.40,.94,.742),(-.43,.95,.744),(-.43,.96,.738),(-.43,.98,.730),(-.43,1.0,.722)])
_B=lambda y,z:np.stack([np.ones_like(y),y+.5,z-1,(y+.5)**2,(y+.5)*(z-1),(z-1)**2],-1); _k=np.linalg.lstsq(_B(_F[:,0],_F[:,1]),_F[:,2],rcond=None)[0]; print('sail fit',np.round(np.abs(_B(_F[:,0],_F[:,1])@_k-_F[:,2]).max(),4))
XB=lambda y,z:_B(np.asarray(y,float),np.asarray(z,float))@_k
_ch=next(p for p in wintrim if p[...,0].mean()>0); _ch=refine(cut(_ch,lambda P:-.385-P[:,1])[0],.02,lambda P:np.ones(len(P),bool)); CH=unary_union([Polygon(t[:,1:3]).buffer(.0004) for t in _ch if t[:,2].max()>.927])      # chrome strip along the A-pillar
cols=[]
for y in np.linspace(-.633,-.399,28):
    top=CH.intersection(LineString([(y,.926),(y,1.2)])).bounds[1]+.003; zc=.922+.007*float(ss(-.637,-.585,y)); zf=zc+min(.027,(top-zc)*.8); xb=float(XB(y,zf)); xo=xb+(.7985-xb)*float(ss(-.637,-.600,y)); q=np.linspace(0,np.pi/2,9)
    prof=[(xo,.9115),(xo,zc-.006),(xo-.0008,zc-.003)]+[(xb+(xo-.003-xb)*(1-np.sin(v)),zc+(zf-zc)*(1-np.cos(v))) for v in q]+[(float(XB(y,z)),z) for z in np.linspace(zf,top,11)[1:]]; prof.append((prof[-1][0]-.012,prof[-1][1]+.001))
    cols.append([(x,y,z) for x,z in prof])
cols=np.array(cols); W=np.concatenate([cols,np.zeros(cols.shape[:2]+(5,))],-1); a,b,c,d=W[:-1,:-1],W[1:,:-1],W[1:,1:],W[:-1,1:]; sail=smoothn(np.concatenate([np.stack([a,b,c],-2).reshape(-1,3,8),np.stack([a,c,d],-2).reshape(-1,3,8)]))
o_=np.c_[cols[-1,:-1],np.tile([0,1.,0,0,0],(len(cols[-1])-1,1))]; i_=o_.copy(); i_[:,0]=np.interp(o_[:,2],[.930,.945,1.04,1.08],[.700,.694,.690,.674]); sail=np.concatenate([sail,np.stack([i_[:-1],o_[:-1],o_[1:]],1),np.stack([i_[:-1],o_[1:],i_[1:]],1)])      # rear edge, closed against the window frame
flip_=lambda T,out_:T if (np.cross(T[:,1,:3]-T[:,0,:3],T[:,2,:3]-T[:,0,:3])*(T[...,:3].mean(1)-np.array(out_))).sum()>0 else smoothn(T[:,::-1])
C_=(MC[0],MC[1]-.05,MC[2]); H_=flip_(loft(front+lip),C_); W_=loft(well); W_=W_ if (W_[...,3:6].mean(1)[:,1]).mean()>0 else smoothn(W_[:,::-1]); G_=loft(glass_); G_=G_ if G_[...,4].mean()>0 else smoothn(G_[:,::-1]); A_=flip_(loft(arm),(.765,-.47,.953))
for sg in(1,-1):
    s_=LR(sg); fx=(lambda T:T) if sg>0 else flipx
    put(f'mirror-{s_}__housing','paint',fx(H_)); put(f'mirror-{s_}__housing','trim',fx(W_)); put(f'mirror-{s_}__glass','mirror',fx(G_)); put(f'mirror-{s_}__foot','trim',fx(np.concatenate([A_,sail])))
print('mirror triangles per side',len(H_)+len(W_)+len(G_)+len(A_)+len(sail))
# ---------- the car's own 15" ten-hole alloys, 195/65 R15 ----------
def lathe(prof,n=72):
    p=np.array(prof,float); d=np.gradient(p,axis=0); a=np.linspace(0,2*np.pi,n+1); C,S_=np.cos(a),np.sin(a); nr=d[:,1]; nx=-d[:,0]; L=np.hypot(nr,nx); nr,nx=nr/L,nx/L   # prof: (radius, outward x)
    W=np.stack([np.repeat(p[:,1:],n+1,1),p[:,:1]*C,p[:,:1]*S_,np.repeat(-nx[:,None],n+1,1)*-1,-nr[:,None]*C*-1,-nr[:,None]*S_*-1,np.zeros((len(p),n+1)),np.zeros((len(p),n+1))],-1)
    a_,b,c,d_=W[:-1,:-1],W[1:,:-1],W[1:,1:],W[:-1,1:]; return np.concatenate([np.stack([a_,b,c],-2).reshape(-1,3,8),np.stack([a_,c,d_],-2).reshape(-1,3,8)])
def fixn(T,centre=None): # make normals agree with the outside of a closed-ish shape
    g=np.cross(T[:,1,:3]-T[:,0,:3],T[:,2,:3]-T[:,0,:3]); return T
RP=np.array([(.0,.047),(.030,.047),(.034,.044),(.037,.036),(.045,.030),(.075,.036),(.090,.040),(.110,.038),(.135,.031),(.158,.021),(.169,.015),(.174,.024),(.180,.026),(.184,.044),(.191,.050),(.195,.066),(.200,.070),(.203,.084),(.2065,.090),(.208,.087)])
def disc(prof,holes,n=140):
    r=np.concatenate([np.linspace(prof[i,0],prof[i+1,0],max(2,int((prof[i+1,0]-prof[i,0])/.006)+1))[:-1] for i in range(len(prof)-1)]+[[prof[-1,0]]]); x=np.interp(r,prof[:,0],prof[:,1]); x[1:-1]=(x[:-2]+2*x[1:-1]+x[2:])/4; T=lathe(np.c_[np.maximum(r,1e-4),x],n)
    f=sdf(unary_union(holes)) if holes else None
    return (refine(T,.012,lambda P:(np.hypot(P[...,1],P[...,2]).min(1)<.175)&(np.hypot(P[...,1],P[...,2]).max(1)>.09)),r,x)
def polar(cx,cy,ang): c,s1=np.cos(ang),np.sin(ang); return lambda q:[(a*c-b*s1,a*s1+b*c) for a,b in q]
holes=[]
for k in range(10):
    an=k*2*np.pi/10+np.pi/10; b_=[(.100,-.021),(.166,-.030),(.166,.030),(.100,.021)]; holes.append(Polygon(polar(0,0,an)(b_)).buffer(-.012).buffer(.0125,quad_segs=8))
face,rr,xr=disc(RP,holes); hs=sdf(unary_union(holes)); face=cut(face,lambda P:hs(P[:,1:]))[1]
X_=lambda r:np.interp(r,rr,xr); parts_=[face]
for h_ in holes:
    q=np.array([h_.exterior.interpolate(v).coords[0] for v in np.linspace(0,h_.length,36)]); x=X_(np.hypot(*q.T)); n=np.array(h_.centroid.coords[0])-q; n/=np.linalg.norm(n,axis=1,keepdims=True); o=np.c_[x,q,np.zeros(36),n,np.zeros((36,2))]; i_=o.copy(); i_[:,0]-=.022; A,B,C,D=o[:-1],o[1:],i_[1:],i_[:-1]; parts_+=[np.stack([A,B,C],1),np.stack([A,C,D],1)]
parts_.append(lathe([(.208,.087),(.200,.078),(.186,.060),(.180,.020),(.180,-.070),(.200,-.088),(.208,-.090)],72))
bolts=[]
for k in range(5):
    an=k*2*np.pi/5+np.pi/2; c=np.array([np.cos(an),np.sin(an)])*.060
    b_=lathe([(.0001,.040),(.0075,.040),(.0085,.046),(.0105,.046),(.0105,.030),(.0155,.0335)],12); b_[...,1]+=c[0]; b_[...,2]+=c[1]; bolts.append(b_)
    d_=lathe([(.0001,.0362),(.0045,.0362)],10); an2=an+np.pi/5; d_[...,1]+=np.cos(an2)*.060; d_[...,2]+=np.sin(an2)*.060; bolts.append(d_)
rim_=np.concatenate(parts_); bolts=np.concatenate(bolts)
cap=lathe([(.0001,.0505),(.024,.0500),(.0325,.0485)],40); cap[...,6]=.5+cap[...,1]/.066; cap[...,7]=.5+cap[...,2]/.066
R=.317; tp=[(.200,.086),(.207,.094),(.222,.101),(.245,.105),(.268,.104),(.288,.098),(.300,.089),(.308,.078)]+[(R-.002*abs(t)**2,.072*t) for t in(1,.62)]+[(R-.009,.043),(R-.009,.036),(R,.034),(R,.006),(R-.009,.005),(R-.009,-.005),(R,-.006),(R,-.034),(R-.009,-.036),(R-.009,-.043),(R-.001,-.045),(R-.002,-.072),(.308,-.078),(.300,-.089),(.288,-.098),(.268,-.104),(.245,-.105),(.222,-.101),(.207,-.094),(.200,-.086)]
tyre=lathe(tp,72)
# badge texture island for the caps comes from the model's own cap quads
uvc=np.concatenate([v[0] for k,v in src.items() if k.startswith('w1') and v[3][0]=='phong1SG1'])[...,6:].reshape(-1,2); u0,u1=uvc.min(0),uvc.max(0); cap[...,6:]=u0+cap[...,6:]*(u1-u0)
def place(T,sg,y):
    T=T.copy(); T[...,0]*=sg; T[...,3]*=sg; T[...,1]*=1; T[...,0]+=sg*.735; T[...,1]+=y; T[...,2]+=R; return T if sg>0 else T[:,::-1]
for w,sg,y in(('fl',1,-1.3625),('fr',-1,-1.3625),('rl',1,1.3625),('rr',-1,1.3625)):
    put('wheel__'+w,'rim',place(rim_,sg,y)); put('wheel__bolts-'+w,'steelbolt',place(bolts,sg,y)); put('wheel__cap-'+w,'badge',place(cap,sg,y)); put('tyre__'+w,'tyre',place(tyre,sg,y))

# ---------- build ----------
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
M={}
def mat(n,col,metal=0,rough=.5,alpha=1,tex=None,nor=None):
    m=bpy.data.materials.new(n); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Metallic'].default_value=metal; b.inputs['Roughness'].default_value=rough; b.inputs['Alpha'].default_value=alpha
    def im(f):
        i=bpy.data.images.load(TEX+f); s=512; 
        if max(i.size)>s: r=s/max(i.size); i.scale(max(1,int(i.size[0]*r)),max(1,int(i.size[1]*r)))
        i.pack(); t=nt.nodes.new('ShaderNodeTexImage'); t.image=i; return t
    if tex: t=im(tex); nt.links.new(t.outputs[0],b.inputs['Base Color'])
    if nor: t=im(nor); t.image.colorspace_settings.name='Non-Color'; nm=nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0],nm.inputs[1]); nt.links.new(nm.outputs[0],b.inputs['Normal'])
    if alpha<1: m.surface_render_method='BLENDED'
    m.use_backface_culling=False; M[n]=m
mat('paint',(.012,.012,.014),.25,.22); mat('gap',(.006,.006,.007),0,.9); mat('glass',(.03,.04,.045),0,.05,.42); mat('trim',(.012,.012,.013),0,.55)
mat('mirror',(.6,.65,.7),1,.05); mat('chrome',(.75,.76,.78),1,.15); mat('lens',(.85,.9,.95),0,.05,.22); mat('amber',(.85,.20,.008),0,.15,.93); mat('tail',(.55,.015,.012),0,.12,.55); mat('tailamber',(.95,.30,.03),0,.12,.6)
mat('lighttex',(1,1,1),.2,.35,tex='Car_BMW_E46328i_1999_Light_D.png'); mat('plate',(.75,.75,.73),0,.5); mat('badge',(1,1,1),.3,.3,tex='Car_BMW_E46328i_1999_Badge_D.png')
mat('interior',(.05,.05,.055),0,.8,tex='Car_BMW_E46328i_1999_Interior_D.png'); mat('tyre',(.022,.022,.023),0,.88); mat('steelbolt',(.22,.21,.20),.8,.45); mat('rim',(.42,.43,.45),.75,.42)
nodes={}
for (n,m),L in out.items(): nodes.setdefault(n,[]).append((m,np.concatenate(L)))
tot=0; man={}
for n,L in sorted(nodes.items()):
    T=np.concatenate([t for _,t in L]); mi=np.concatenate([np.full(len(t),i) for i,(_,t) in enumerate(L)])
    fn_=np.cross(T[:,1,:3]-T[:,0,:3],T[:,2,:3]-T[:,0,:3]); fl_=(fn_*T[:,:,3:6].sum(1)).sum(1)<0; T[fl_]=T[fl_][:,::-1]
    a=np.linalg.norm(np.cross(T[:,1,:3]-T[:,0,:3],T[:,2,:3]-T[:,0,:3]),axis=1)>1e-9; T,mi=T[a],mi[a]
    V=T.reshape(-1,8); key=np.round(V[:,:3],5); U,ix,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); F=inv.reshape(-1,3)
    ok=(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2]); F,mi=F[ok],mi[ok]; C=V.reshape(-1,3,8)[ok].reshape(-1,8)
    me=bpy.data.meshes.new(n); me.from_pydata(V[ix,:3].tolist(),[],F.tolist())
    if len(me.polygons)!=len(F): print('!',n)
    for m,_ in L: me.materials.append(M[m])
    me.polygons.foreach_set('material_index',mi.astype(np.int32)); me.polygons.foreach_set('use_smooth',np.ones(len(F),bool))
    uv=me.uv_layers.new(); uv.data.foreach_set('uv',C[:,6:].astype(np.float32).ravel()); N=C[:,3:6]; N=N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
    me.normals_split_custom_set(N.tolist()); o=bpy.data.objects.new(n,me); sc.collection.objects.link(o); tot+=len(F)
    c=(T[...,:3].reshape(-1,3).min(0)+T[...,:3].reshape(-1,3).max(0))/2; z=n.split('__')[0]; man.setdefault(z,[]).append((n,c))
for n,L in nodes.items():
    P=np.concatenate([t for _,t in L])[...,:3]; m=P.mean(1); q=(m[:,1]>.36)&(m[:,1]<.62)&(m[:,2]>.8)&(m[:,2]<.9)&(abs(m[:,0])>.78)
    if q.any(): print('near old lock',n,q.sum())
print('nodes',len(nodes),'tris',tot,sorted(man))
bpy.ops.wm.save_as_mainfile(filepath=ROOT+'tools/body.blend')
bpy.ops.export_scene.gltf(filepath=ROOT+'assets/body.glb',export_format='GLB',export_image_format='JPEG',export_jpeg_quality=80)
json.dump({'zones':{z:{'nodes':[n for n,_ in l]} for z,l in man.items()}},open(ROOT+'assets/body_manifest.json','w'))
