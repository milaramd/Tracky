"""Coupé shell -> E46 sedan, split into one node per clickable zone. Output assets/body.glb"""
import bpy, sys, json, math, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
import shapely
import os, tempfile
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]) + '/'
OUT=os.environ.get('OUT')      # OUT=dir sends the result elsewhere for trial builds
# The normalized scene already carries the source maps. Keep builds portable.
maps = tempfile.TemporaryDirectory()
TEX = maps.name + '/'
sys.path.insert(0, ROOT+'tools')
bpy.ops.wm.open_mainfile(filepath=ROOT+'tools/norm.blend')
for short, key in [('Badge',1), ('Interior',6), ('Light',5)]:
    Path(TEX, 'Car_BMW_E46328i_1999_'+short+'_D.png').write_bytes(
        bpy.data.images[f'BMW:phong{key}SG1F'].packed_file.data)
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
from scipy.interpolate import PchipInterpolator; from scipy.ndimage import gaussian_filter
# the sedan's roof falls away earlier than the pushed-back coupé's (two side photos). SINK is a straight ramp over the rear window, so the
# coarse glass tilts and doesn't bend; RAIL is the top of the side window trim, which already sits right and stays
_pc=lambda x,v:(lambda f:lambda y:f(np.clip(y,x[0],x[-1])))(PchipInterpolator(x,v))
_y=np.arange(-.3,2.2,.005); SINK=_pc(_y,gaussian_filter(np.minimum(_pc([-.1,.3,.5,.72,.93,1.1,1.2,1.3,1.4],[0,.006,.008,.012,.017,.025,.0325,.043,.056])(_y),np.clip((1.93-_y)*.068,0,1)),5))
RAIL=_pc([-.4,-.2,0,.2,.4,.6,.8,1,1.1,1.2,1.3,1.4,1.5,1.65],[1.115,1.233,1.312,1.351,1.368,1.371,1.36,1.333,1.311,1.276,1.214,1.11,1.04,1.0])
def deform(T):
    P=T[...,:3]; y=P[...,1].copy(); z=P[...,2].copy()
    t=ss(.95,1.34,z)
    P[...,1]+=.105*t*ss(.25,1.2,y)*(1-ss(1.9,2.1,y))
    P[...,2]+=.022*t*ss(-.1,.5,y)*(1-ss(1.5,1.95,y))
    P[...,2]-=SINK(P[...,1])*ss(0,.15,P[...,2]-RAIL(P[...,1]))*(1-.5*ss(.2,.66,np.abs(P[...,0])))      # half of it at the pillars, or they buckle
    P[...,2]-=.033*ss(1.94,2.2,y)*ss(.97,1.04,z)      # lower boot lip than the coupé
    m=(y<-1.55)&(z>.49)&(z<.86)
    if m.any(): x=P[...,0][m]; a=np.abs(x); w=1-ss(-1.72,-1.56,y[m]); dx,dz=[f.ev(a,z[m])*w for f in NOSE]; P[...,0][m]+=np.sign(x)*dx; P[...,2][m]+=dz; P[...,1][m]+=plan(a+dx,z[m]+dz)-plan(a,z[m])      # slide along the nose, not through it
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
def refine(T,mx,sel,it=7):      # refine_it
    for _ in range(it):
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
# ---------- sedan nose: narrower kidneys, lamps that reach further in, higher indicators (mm the coupé's points move, read off two sedan photos unwrapped onto this surface) ----------
from scipy.ndimage import gaussian_filter
from scipy.interpolate import RectBivariateSpline
NX=[0,.007,.13,.24,.271,.31,.345,.40,.50,.58,.635,.67,.72,.77,.90]; NZ=[.49,.548,.590,.65,.70,.76,.86]
_dx=[[0]*15,[0,4,-18,-36,-37,-17,-13,-6,0,0,0,0,0,0,0],[0,4,-17,-36,-39,-24,-18,-9,0,0,0,0,0,0,0],[0,4,-14,-32,-35,-27,-24,-16,-3,0,0,0,0,0,0],[0,4,-14,-32,-35,-33,-33,-34,-12,0,-2,-8,0,0,0],[0,2,-7,-16,-18,-17,-16,-14,-5,0,-3,-6,-3,0,0],[0]*15]
_dz=[[0]*15,[0]*15,[0]*10+[12,12,12,10,0],[0]*10+[7,7,6,4,0],[3,3,3,3,3,4,6,6,6,6,6,5,3,0,0],[1,1,1,1,1,1,1,1,1,1,1,1,0,0,0],[0]*15]
def _table(t):      # bilinear, then rounded off so that the panels keep smooth reflections
    gx,gz=np.arange(0,.9001,.004),np.arange(.45,.9001,.004); q=np.array([np.interp(gx,NX,r) for r in t]); q=np.array([np.interp(gz,NZ,c,0,0) for c in q.T]); return RectBivariateSpline(gx,gz,gaussian_filter(q,2)/1000)
NOSE=[_table(_dx),_table(_dz)]
_n=find('Carpaint')[0][...,:3].reshape(-1,3); _n=_n[(_n[:,1]<-1.72)&(_n[:,2]>.52)&(_n[:,2]<.80)]; _pb=lambda a,z:np.stack([a**i*(z-.65)**j for i in(0,2,4,6,8) for j in(0,1,2)],-1); _pk=np.linalg.lstsq(_pb(np.abs(_n[:,0]),_n[:,2]),_n[:,1],rcond=None)[0]; plan=lambda a,z:_pb(a,z)@_pk

out={}  # (node, material) -> list of soups
def put(node,mat,T):
    if len(T): out.setdefault((node,mat),[]).append(T)
LR=lambda x:'l' if x>0 else 'r'

def bend(T):
    """deform() and take the normals along (the source normals belong to the undeformed shape)"""
    T=T.copy(); e=1e-4; P0=T[...,:3].copy(); D=[]
    for k in range(3):
        a=T.copy(); a[...,:3]=P0; a[...,k]+=e; b=T.copy(); b[...,:3]=P0; b[...,k]-=e; D.append((deform(a)[...,:3]-deform(b)[...,:3])/(2*e))
    J=np.stack(D,-1); n=np.linalg.solve(np.swapaxes(J,-1,-2),T[...,3:6,None])[...,0]; T=deform(T); T[...,3:6]=n/np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-9); return T
def tess(T,ang=7.,lmin=.010,lmax=9.,it=4,cap=.0022,sel=None):
    """round off a coarse smooth-shaded mesh: edges whose end normals differ are split at the curved (PN) midpoint. Both faces of an
    edge get the same point, so it stays closed; no point moves further than cap from the old facet edge. sel: only edges whose middle it picks"""
    cs=np.cos(np.radians(ang))
    for lv in range(it):
        P=T[...,:3]; N=T[...,3:6]; _,iv=np.unique(np.round(P.reshape(-1,3),5),axis=0,return_inverse=True); iv=iv.reshape(-1,3); m=iv.max()+1
        j=[1,2,0]; a,b=iv,iv[:,j]; ek=np.minimum(a,b)*m+np.maximum(a,b); uk,ei=np.unique(ek,return_inverse=True); ei=ei.reshape(-1,3)
        d=P[:,j]-P; L=np.linalg.norm(d,axis=-1); n0,n1=N,N[:,j]; w=((L>lmin)&((n0*n1).sum(-1)<cs))|(L>lmax)
        if sel: w&=sel((P+P[:,j])/2)
        fl=np.zeros(len(uk),bool); np.logical_or.at(fl,ei,w); s=fl[ei]
        if not s.any(): break
        o=-((d*n0).sum(-1,keepdims=True)*n0-(d*n1).sum(-1,keepdims=True)*n1)/8; ol=np.linalg.norm(o,axis=-1,keepdims=True); o*=np.minimum(1,cap/2**lv/np.maximum(ol,1e-9))
        acc=np.zeros((len(uk),3)); cnt=np.zeros(len(uk)); np.add.at(acc,ei,o); np.add.at(cnt,ei,1); o=(acc/cnt[:,None])[ei]
        M=(T+T[:,j])/2; M[...,:3]+=o; q=n0+n1; M[...,3:6]=q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-9)
        k=s.sum(1); out_=[T[k==0]]
        r=lambda A,i:A[np.arange(len(A)),i%3]
        t,mm=T[k==3],M[k==3]; out_+=[np.stack([t[:,0],mm[:,0],mm[:,2]],1),np.stack([mm[:,0],t[:,1],mm[:,1]],1),np.stack([mm[:,2],mm[:,1],t[:,2]],1),mm]
        t,mm,i=T[k==1],M[k==1],s[k==1].argmax(1); h=r(mm,i); out_+=[np.stack([r(t,i),h,r(t,i+2)],1),np.stack([h,r(t,i+1),r(t,i+2)],1)]
        t,mm,i=T[k==2],M[k==2],(~s[k==2]).argmax(1); A,B,C=r(t,i),r(t,i+1),r(t,i+2); h1,h2=r(mm,i+1),r(mm,i+2)      # A-B stays whole
        out_+=[np.stack([h1,C,h2],1),np.stack([A,B,h1],1),np.stack([A,h1,h2],1)]
        T=np.concatenate(out_)
    return T
def calm(T,sig=.035,gate=11.,only=None,S=None,keep=True):
    """replace corner normals by a local linear fit of the normal field (area samples within 2.2 sigma, neighbours that point elsewhere
    count little): facets of the coarse mesh disappear from reflections, creases and panel borders stay"""
    from scipy.spatial import cKDTree
    S=T if S is None else S; P=S[...,:3]; A=np.linalg.norm(np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]),axis=1)/2; st=(sig/3.2)**2; n=int(A.sum()/st); f=np.searchsorted(np.cumsum(A),(np.arange(n)+.5)/n*A.sum()).clip(0,len(S)-1)
    i=np.arange(n)-np.searchsorted(f,f); u=np.sqrt((.5+i*.7548777+f*.31)%1); v=(.5+i*.5698403+f*.17)%1; w=np.stack([1-u,u*(1-v),u*v],1)
    sp=(P[f]*w[...,None]).sum(1); sn=(S[f][...,3:6]*w[...,None]).sum(1); sn/=np.maximum(np.linalg.norm(sn,axis=1,keepdims=True),1e-9); sw=np.full(n,st)
    C=T.reshape(-1,8); key,ix,inv=np.unique(np.round(np.c_[C[:,:3]*2e4,C[:,3:6]*200]).astype(np.int64),axis=0,return_index=True,return_inverse=True); q=C[ix]; out_=q[:,3:6].copy(); tr=cKDTree(sp); inv=inv.reshape(-1)
    todo=np.arange(len(q)) if only is None else np.flatnonzero(only(q[:,:3]))
    for c in np.array_split(todo,max(1,len(todo)//1500)):
        d,j=tr.query(q[c,:3],k=128,distance_upper_bound=2.2*sig); ok=j<len(sp); j=np.where(ok,j,0); n0=q[c,3:6]; h=np.maximum(d[:,-1:],0); h=np.where(np.isfinite(h),h,2.2*sig)/2.2
        co=np.clip((sn[j]*n0[:,None]).sum(-1),-1,1); W0=np.where(ok,sw[j]*np.exp(-.5*(np.where(ok,d,0)/h)**2),0); W=W0*np.exp(-(np.degrees(np.arccos(co))/gate)**2); sh=ss(.10,.30,W.sum(1)/np.maximum(W0.sum(1),1e-12))[:,None] if keep else 1.      # sh: narrow fillets keep the normals they have
        a=np.where(np.abs(n0[:,:1])<.8,[[1.,0,0]],[[0,1.,0]]); t1=np.cross(n0,a); t1/=np.linalg.norm(t1,axis=1,keepdims=True); t2=np.cross(n0,t1); r=(sp[j]-q[c,None,:3])/sig
        X=np.stack([np.ones(j.shape),(r*t1[:,None]).sum(-1),(r*t2[:,None]).sum(-1)],-1); XtW=np.swapaxes(X*W[...,None],1,2); M=XtW@X; s=W.sum(1); M+=np.eye(3)*(s*np.array([[0],[.06],[.06]])).T[:,:,None]*np.eye(3)+np.eye(3)*1e-15
        b=np.linalg.solve(M,XtW@sn[j])[:,0]; l=np.linalg.norm(b,axis=1,keepdims=True); b=np.where((s[:,None]>1e-7)&(l>.5),b/np.maximum(l,1e-9),n0)*sh+n0*(1-sh); out_[c]=b/np.maximum(np.linalg.norm(b,axis=1,keepdims=True),1e-9)
    T=C.copy(); T[:,3:6]=out_[inv]; return T.reshape(-1,3,8)
# ---------- paint ----------
T,vt,_,_=find('Carpaint'); T=bend(T); cid=comps(vt,T)
parts=[T[cid==c] for c in np.unique(cid)]; parts.sort(key=lambda p:-len(p)); mainsrc,hood,rest=parts[0],parts[1],parts[2:]
_fold=lambda P:(np.abs(P[:,0])>.6)&(P[:,1]>1.25)&(P[:,1]<1.80)&(P[:,2]>.950)&(P[:,2]<.9795+(P[:,1]-1.3368)*.0247)      # the belt fold behind the windows is smooth in the source
fair=lambda T:calm(calm(T,.065,7.,only=lambda P:~_fold(P)),.050,7.,only=lambda P:~_fold(P))
main=fair(tess(mainsrc,12,.022,.055,3)); hood=fair(tess(hood,12,.022,.06,3)); print('paint',len(mainsrc),'->',len(main))
put('hood__panel','paint',hood)

def smooth_poly(pts,r=.03): # round convex and concave corners
    p=Polygon(pts); return p.buffer(-r,quad_segs=12).buffer(2*r,quad_segs=12).buffer(-r,quad_segs=12)
def spline(pts,n=60):
    p=np.array(pts,float); t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; q=np.linspace(0,t[-1],n)
    m=np.gradient(p,t,axis=0); i=np.clip(np.searchsorted(t,q,side='right')-1,0,len(t)-2); h=(t[i+1]-t[i])[:,None]; u=((q-t[i])[:,None])/h
    return (2*u**3-3*u**2+1)*p[i]+(u**3-2*u**2+u)*h*m[i]+(-2*u**3+3*u**2)*p[i+1]+(u**3-u**2)*h*m[i+1]
# outlines in side view (y,z)
BP=.337                                            # front/rear door shut line
opq,ovt,omi,_=find('TrafficOpaque'); ocid=comps(ovt,opq); opq=bend(opq)
ocomp=[(opq[ocid==c],omi[ocid==c][0]) for c in np.unique(ocid)]
wintrim=[p for p,_ in ocomp if len(p)>200 and abs(p[...,0]).min()>.5 and p[...,1].min()<-.5 and p[...,1].max()>1.2]
assert len(wintrim)==2
# ---------- door skins: lofted through the feature lines of the source cage ----------
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter
# IIHS side view: long diagonal into a radiused corner above the sill.
rear_edge=spline([(1.317,.990),(1.290,.940),(1.226,.835),(1.134,.706),
                  (1.030,.574),(.957,.466),(.899,.375),(.869,.343),
                  (.831,.325),(.787,.319)],90)
front_edge=spline([(-.731,.319),(-.744,.55),(-.739,.73),(-.720,.79),(-.700,.845),(-.664,.905),(-.652,.930)])
full=Polygon(np.r_[front_edge,rear_edge]).buffer(0)      # runs past the belt; the skin itself ends there
G=.0022; ROLL=.0014                                      # half the shut gap, radius of the folded panel edge
split_z=np.linspace(0,2,61)
split_y=BP-.021+.048*ss(.58,1.01,split_z)
fdoor=full.intersection(Polygon([(-2,0),*zip(split_y-G,split_z),(-2,2)]))
rdoor=full.intersection(Polygon([(3,0),*zip(split_y+G,split_z),(3,2)]))
hole=full.buffer(.0035,join_style='mitre')      # cut out of the shell, up to the belt line only
# the seven lines from the swage groove (0-3) over the shoulder (4,5) to the window trim (6): y, x, z, nx, nz at the stations of the cage
_Y=[-.709,-.2557,.2937,.593,.7032,.9132,1.1537,1.3514,1.5555]
LOOP=[(_Y,[.8323,.8365,.8382,.8360,.8344,.8292,.8213,.8068,.7885],[.7947,.8138,.8351,.8462,.8491,.8553,.8627,.8686,.8744],[.218,.188,.172,.189,.2035,.2016,.196,.235,.217]),
 (_Y,[.8306,.8348,.8365,.8342,.8329,.8278,.8201,.8050,.7859],[.8006,.8203,.8420,.8533,.8563,.8625,.8700,.8757,.8813],[-.026,-.095,-.122,-.166,-.172,-.1335,-.073,-.005,.027]),
 (_Y,[.8331,.8376,.8395,.83795,.8365,.8308,.8219,.8069,.7878],[.8047,.8245,.8460,.8572,.8602,.8664,.8738,.8796,.8853],[-.241,-.17,-.209,-.255,-.224,-.149,-.071,-.044,-.048]),
 (_Y,[.8317,.8361,.8380,.8364,.8347,.8291,.8203,.8053,.7863],[.8081,.8278,.8495,.8607,.8640,.8700,.8772,.8829,.8886],[.42,.428,.459,.491,.507,.511,.506,.497,.483]),
 ([-.6696,-.2556,.2921,.568,.7031,.9133,1.1537,1.3514,1.5569],[.7951,.7981,.7952,.7916,.7880,.7820,.7714,.7603,.7442],[.8820,.9017,.9247,.9361,.9422,.9493,.9570,.9615,.9655],[.488,.498,.524,.531,.536,.548,.555,.5375,.516]),
 ([-.6616,-.2556,.292,.563,.7032,.9134,1.1541,1.3519,1.5577],[.7872,.7894,.7863,.7829,.7791,.7728,.7621,.7512,.7355],[.8913,.9105,.9333,.9448,.9511,.9580,.9654,.9703,.9750],[.85,.901,.925,.93,.939,.934,.918,.867,.847]),
 ([-.6405,-.2677,.2904,.5508,.7038,.9132,1.1531,1.3061,1.5557],[.7575,.7601,.7642,.7640,.7607,.7542,.7443,.7385,.7260],[.9119,.9229,.9409,.9498,.9542,.9616,.9699,.9736,.9772],[.866,.905,.943,.948,.958,.9475,.928,.905,.851])]
def lin(xs,ys):
    c=CubicSpline(xs,ys,bc_type='natural'); a,b=xs[0],xs[-1]; return lambda y:np.where(y<a,c(a)+c(a,1)*(y-a),np.where(y>b,c(b)+c(b,1)*(y-b),c(np.clip(y,a,b))))
LX=[lin(l[0],l[1]) for l in LOOP]; LZ=[lin(l[0],l[2]) for l in LOOP]; LN=[lin(l[0],np.arcsin(l[3])) for l in LOOP]; beltz=LZ[6]; beltx=LX[6]
Y=np.arange(-.80,1.4501,.0125); NL=26; SUB=[2,2,2,4,5,2]
def tree(T):
    P=T[...,:3].reshape(-1,3); return BVHTree.FromPolygons([tuple(p) for p in P],[(i,i+1,i+2) for i in range(0,len(P),3)])
opad=lambda A,n:np.pad(A,n,mode='reflect',reflect_type='odd')
def skin_table(sg,src_):
    """x,z over (station, line) for the whole door side"""
    tr=tree(src_); v=np.linspace(0,1,NL); z0=.300; z1=LZ[0](Y); Zt=z0+(z1-z0)[:,None]*v; X=np.full(Zt.shape,np.nan)
    for i,y in enumerate(Y):
        for j in range(NL-1):
            h=tr.ray_cast(Vector((sg*1.3,float(y),float(Zt[i,j]))),Vector((-sg,0,0)))
            if h[0] is not None and h[0].x*sg>.70: X[i,j]=h[0].x*sg
    X[(Y>.545)&(Y<.625)]=np.nan; X[((Y>.50)&(Y<.70))[:,None]&(Zt<.57)]=np.nan;      # shut line of the coupé's door
    X[Y<-.712]=np.nan; X[:,-1]=LX[0](Y)
    arch=(Y[:,None]>.80)&(np.hypot(Y[:,None]-1.3625,Zt-.317)<.395); X[arch]=np.nan          # the wheel opening
    for j in range(NL-1):
        ok=~np.isnan(X[:,j]); X[~ok,j]=lin(Y[ok],X[ok,j])(Y[~ok]) if ok.sum()>8 else np.nan
    xb=lin([-.737,-.6,-.2,.1,.45,.7,.885],[.8375,.8390,.8437,.8470,.8500,.8525,.8550])(np.minimum(Y,.95)); za=.455      # foot of the door: one soft flare down to the sill
    K=np.array([np.polyfit(Zt[i,r]-za,X[i,r],1) for i in range(len(Y)) for r in [np.flatnonzero(Zt[i]>za)[:6]]]); K=gaussian_filter(np.pad(K,((9,9),(0,0)),mode='reflect',reflect_type='odd'),(3,0))[9:-9]
    for i in range(len(Y)):
        k=K[i]; m=Zt[i]<=za; t=Zt[i,m]-za; X[i,m]=k[1]+k[0]*t+(xb[i]-k[1]-k[0]*(.322-za))*(t/(.322-za))**2
    a=X-LX[0](Y)[:,None]; g=lambda A:gaussian_filter(opad(A,12),(2.8,1.1))[12:-12,12:-12]; b=g(a); b=b+g(a-b); X=b+LX[0](Y)[:,None]; X[:,-1]=LX[0](Y)
    # Pressed lower door reveal, fading into the wing and rear arch.
    X-=.009*np.exp(-((Zt-.365)/.043)**2)*ss(-.74,-.62,Y[:,None])*(1-ss(.79,.94,Y[:,None]))
    # Recess around the pulls. The grips stay proud of the skin.
    for y0 in (.19,1.077):
        rr=((Y[:,None]-y0)/.074)**2+((Zt-LZ[1](y0))/.050)**2
        X-=.005*(1-ss(.28,1.12,rr))*ss(.01,.018,LZ[0](Y)[:,None]-Zt)
    XX,ZZ,TX,TZ=[X],[Zt],[],[]; TX.append(np.gradient(X,axis=1)); TZ.append(np.gradient(Zt,axis=1))
    for k in range(6):
        x0,x1,zz0,zz1=LX[k](Y),LX[k+1](Y),LZ[k](Y),LZ[k+1](Y); L=np.hypot(x1-x0,zz1-zz0); a0,a1=LN[k](Y),LN[k+1](Y); t0=(-np.sin(a0)*L,np.cos(a0)*L); t1=(-np.sin(a1)*L,np.cos(a1)*L)
        for q in np.arange(1,SUB[k]+1)/SUB[k]:
            h=(2*q**3-3*q*q+1,q**3-2*q*q+q,-2*q**3+3*q*q,q**3-q*q); dh=(6*q*q-6*q,3*q*q-4*q+1,-6*q*q+6*q,3*q*q-2*q)
            XX.append((h[0]*x0+h[1]*t0[0]+h[2]*x1+h[3]*t1[0])[:,None]); ZZ.append((h[0]*zz0+h[1]*t0[1]+h[2]*zz1+h[3]*t1[1])[:,None]); TX.append((dh[0]*x0+dh[1]*t0[0]+dh[2]*x1+dh[3]*t1[0])[:,None]); TZ.append((dh[0]*zz0+dh[1]*t0[1]+dh[2]*zz1+dh[3]*t1[1])[:,None])
    X,Zt,TX,TZ=[np.concatenate(q,1) for q in(XX,ZZ,TX,TZ)]; TX[:,NL-1]=-np.sin(LN[0](Y)); TZ[:,NL-1]=np.cos(LN[0](Y))
    dx,dz=np.gradient(X,Y,axis=0),np.gradient(Zt,Y,axis=0); N=np.stack([TZ,-(dx*TZ-dz*TX),-TX],-1); N/=np.linalg.norm(N,axis=-1,keepdims=True)
    return X,Zt,N
class Skin:
    def __init__(s,sg,src_): s.sg=sg; s.X,s.Z,s.N=skin_table(sg,src_)
    def at(s,q):
        """point and normal of the door skin over (y,z)"""
        q=np.atleast_2d(np.asarray(q,float)); f=np.clip((q[:,0]-Y[0])/(Y[1]-Y[0]),0,len(Y)-1.001); i=f.astype(int); u=f-i; P=np.empty((len(q),3)); N=np.empty((len(q),3)); r=np.arange(s.Z.shape[1])
        for k in range(len(q)):
            z=s.Z[i[k]]*(1-u[k])+s.Z[i[k]+1]*u[k]; w=np.interp(q[k,1],z,r); j=min(int(w),len(r)-2); w-=j; c=[(1-u[k])*(1-w),u[k]*(1-w),(1-u[k])*w,u[k]*w]; ij=[(i[k],j),(i[k]+1,j),(i[k],j+1),(i[k]+1,j+1)]
            P[k]=(sum(a*s.X[b] for a,b in zip(c,ij)),*q[k]); N[k]=sum(a*s.N[b] for a,b in zip(c,ij))
        N/=np.linalg.norm(N,axis=1,keepdims=True); P[:,0]*=s.sg; N[:,0]*=s.sg; return P,N
    def patch(s,iy,iz,off=0.):
        iy=np.asarray(iy); iz=np.asarray(iz); X,Zt,N=s.X[np.ix_(iy,iz)],s.Z[np.ix_(iy,iz)],s.N[np.ix_(iy,iz)]; P=np.stack([X,np.repeat(Y[iy][:,None],len(iz),1),Zt],-1)-N*off
        V=np.concatenate([P,N,np.zeros(X.shape+(2,))],-1); V[...,0]*=s.sg; V[...,3]*=s.sg; return quads(V)
def quads(V):
    a,b,c,d=V[:-1,:-1],V[1:,:-1],V[1:,1:],V[:-1,1:]; return np.concatenate([np.stack([a,b,c],-2).reshape(-1,3,8),np.stack([a,c,d],-2).reshape(-1,3,8)])
unit=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def surf(V3,ref):
    """grid of points -> triangles with smooth normals on the side of ref"""
    a,b=np.gradient(V3,axis=0),np.gradient(V3,axis=1); N=unit(np.cross(a,b)); N*=np.sign((N*ref).sum()); return quads(np.concatenate([V3,N,np.zeros(V3.shape[:2]+(2,))],-1))
def clip(T,poly):
    """cut along an outline; at sharp corners the triangles are first split along both edges, or the corner would be lost"""
    f=sdf(poly); c=np.array(poly.exterior.coords)[:-1]; a,b=c-np.roll(c,1,0),np.roll(c,-1,0)-c
    for q,u,v in zip(c,a,b):
        if abs(np.arctan2(u[0]*v[1]-u[1]*v[0],u@v))<.45 or not len(T): continue
        P=T[...,1:3]; near=((P-q).min(1)<.03).all(1)&((P-q).max(1)>-.03).all(1); t=T[near]
        for w in(u,v): n=np.array([-w[1],w[0]])/np.hypot(*w); t=np.concatenate(cut(t,lambda X:(X[:,1:]-q)@n))
        T=np.concatenate([T[~near],t])
    return cut(T,lambda P:f(P[:,1:]))
def _split(a,b,l,st):
    n=max(1,int(np.ceil(l/st))); t=np.arange(n)/n; zb=float(beltz(.5*(a[0]+b[0])))      # finer where an edge runs out at the belt
    return np.unique(np.r_[t,[u for u in np.linspace(0,1,max(2,int(l/.0025)))[:-1] if -.016<a[1]+(b[1]-a[1])*u-zb<.004]]) if abs(b[1]-a[1])>.3*l else t
def outline(poly,st=.012):
    c=np.array(poly.exterior.coords)[:-1]; L=np.linalg.norm(np.roll(c,-1,0)-c,axis=1); q=[]      # keep the corners
    for a,b,l in zip(c,np.roll(c,-1,0),L): q+=[a+(b-a)*t for t in _split(a,b,l,st)]
    return np.array(q)
def fold(poly,skin,r,inward=False,keep=None,depth=.013):
    """folded sheet edge round a panel: small radius in paint, then a dark return into the gap. poly = where the flat skin ends"""
    ring=outline(poly); ring=np.r_[ring,ring[:1]]; P,N=skin.at(ring); t=np.gradient(P,axis=0); t[0]=t[-1]=P[1]-P[-2]; t/=np.maximum(np.linalg.norm(t,axis=1,keepdims=True),1e-9); o=np.cross(t,N); o/=np.linalg.norm(o,axis=1,keepdims=True)
    c=np.array(poly.centroid.coords[0]); g=(poly.exterior.is_ccw); s=1 if ((o[:,1:]*np.c_[t[:,2],-t[:,1]]).sum()>0)==g else -1; o*=s*(-1 if inward else 1)
    R=[np.c_[P+o*r*np.sin(a)-N*r*(1-np.cos(a)),N*np.cos(a)+o*np.sin(a),np.zeros((len(P),2))] for a in np.radians([0,30,60,90])]; e=R[-1].copy(); e[:,3:6]=o; f=e.copy(); f[:,:3]-=N*depth; g_=f.copy(); g_[:,:3]+=o*.0070-N*.0005; g_[:,3:6]=N; f2=f.copy(); f2[:,3:6]=N      # the return ends in a floor that closes the gap
    k=np.ones(len(P)-1,bool) if keep is None else keep(ring[:-1])&keep(ring[1:]); sel=lambda T:T.reshape(2,len(P)-1,-1,3,8)[:,k].reshape(-1,3,8)
    return sel(quads(np.stack(R,1))),np.concatenate([sel(quads(np.stack([e,f],1))),sel(quads(np.stack([f2,g_],1)))])
hole=hole.intersection(Polygon([(-2,0),(3,0)]+[(y,float(beltz(y))+.003) for y in np.linspace(3,-2,120)]))
SK={}; body=main; dskin={LR(p[...,0].mean()):p for p in rest if p[...,1].min()<-.7 and np.ptp(p[...,2])>.4}
assert len(dskin)==2
RZ=list(range(0,NL-2,2))+list(range(NL-2,NL+sum(SUB)))
for sg in(1,-1):
    s=LR(sg); sk=SK[sg]=Skin(sg,np.concatenate([main,dskin[s]])); below=lambda q:q[:,1]<beltz(q[:,0])+.0005
    for n,p in(('f',fdoor),('r',rdoor)):
        q=p.buffer(-ROLL,join_style='mitre'); y0,_,y1,_=q.bounds; iy=[i for i in range(len(Y)) if y0-.03<Y[i]<y1+.03]; iy=iy if n=='r' else iy[::2]+[iy[-1]]*(len(iy)%2==0)
        put(f'door-{n}{s}__panel','paint',clip(sk.patch(iy,RZ),q)[0]); a,b=fold(q,sk,ROLL,keep=below); put(f'door-{n}{s}__panel','paint',a); put(f'door-{n}{s}__panel','gap',b)
        # rubbing strip: a low bar with rounded edges and ends
        c=lambda y:.5835+.0265*y; ys=np.linspace(BP-.016 if n=="r" else -.735, .995 if n=="r" else BP-.026,34); ys=np.r_[ys[0],ys[0]+.004,ys[1:-1],ys[-1]-.004,ys[-1]]; pr=[(-.0190,-.001),(-.0188,.005),(-.0172,.0078),(-.013,.0090),(0,.0096),(.013,.0090),(.0172,.0078),(.0188,.005),(.0190,-.001)]
        V=np.zeros((len(ys),len(pr),8)); hgt=np.ones(len(ys)); hgt[[0,-1]]=.12
        for j,(w,h) in enumerate(pr): P,N=sk.at(np.c_[ys,c(ys)+w*np.where(hgt<1,.69,1)]); V[:,j,:3]=P+N*(h*hgt)[:,None]
        if n=="r":
            V[-2:, :, 1]+=np.array([.008,.012])[:,None] * np.linspace(-1,1,len(pr))
        put(f'door-{n}{s}__strip','trim',surf(V[...,:3],(sg,0,0)))
    put(f'sill__backing-{s}','gap',clip(sk.patch(range(4,len(Y)-6,6),[0,6,12,18,NL-1,NL+7,NL+12,NL+14,NL+16],.012),full.buffer(.012).intersection(Polygon([(-2,0),(3,0)]+[(y,float(beltz(y))+.004) for y in np.linspace(3,-2,90)])))[0])
    ys=np.linspace(-.7335,.62,28); x_=np.interp(ys,[-.737,-.6,-.2,.1,.45,.7],[.8375,.8390,.8437,.8470,.8500,.8525])-.0030      # top of the sill under the doors: the coupé's stood lower here
    put(f'sill__panel-{s}','paint',surf(np.stack([np.stack([(x_-dx)*sg,ys,np.full(28,z)],-1) for dx,z in((.012,.3172),(.0030,.3170),(.0008,.3160),(0,.3140),(0,.3060),(.0010,.2980))],1),np.array([sg*1.,0,.2])))
    side,other=cut(body,lambda P:P[:,0]*sg-.62); big_=hole.buffer(ROLL,join_style='mitre'); far=clip(refine(side,.05,lambda P:(P[...,1].max(1)>-.80)&(P[...,1].min(1)<1.36)&(P[...,2].min(1)<1.0)),big_)[1]
    r=far.reshape(-1,8); m=np.flatnonzero((r[:,1]>.86)&(r[:,1]<1.02)&(r[:,2]>.3225)&(r[:,2]<.455))      # what is left of the coupé's skirt bead in front of the rear wheel
    P,N=sk.at(r[m,1:3]); k=np.abs(P[:,0]-r[m,0])<.011; k&=r[m,3]*sg>.2; r[m[k],0]=P[k,0]; r[m[k],3:6]=N[k]
    body=np.concatenate([other,far]); far_=far[np.abs(sdf(big_)(far[...,1:3].reshape(-1,2)).reshape(-1,3)).max(1)<.02].reshape(-1,8); P,_=sk.at(far_[:,1:3]); e=np.abs(P[:,0]-far_[:,0]); print('skin vs shell at the shut line, mm',s,np.round(np.percentile(e,[50,90,99])*1000,2))
hx=lambda sg,y,z:SK[sg].at([(y,z)])[0][0,0]
# loose paint pieces
for p in rest:
    c=p[...,:3].reshape(-1,3); lo,hi=c.min(0),c.max(0); m=(lo+hi)/2; s=LR(m[0]); sg=1 if m[0]>0 else -1
    if len(p)>400: pass
    elif m[1]>2.2 and abs(m[0])<.1 or m[1]>2.2: put('trunk__trim','paint',p)
    elif m[1]<-1.9:
        if m[2]>.6: put('hood__badge-seat','paint',p)
    elif m[2]>.8 and .3<m[1]<.6 and abs(m[0])>.8:
        for d,n in((-.265,'f'),(.624,'r')):
            q=p.copy(); q[...,1]+=d; dz_=float(LZ[1](m[1]+d)-LZ[1](m[1])); q[...,2]+=dz_; q[...,0]+=hx(sg,m[1]+d,.85+dz_)-hx(sg,m[1],.85); put(f'door-{n}{s}__handle','paint',q)
    elif lo[1]<-.7 and hi[2]-lo[2]>.4: pass      # the coupé's door skin: the sedan doors are lofted from it
    elif m[2]>.66 and m[1]>1.5: put('quarter-r__fuel-flap','paint',p)
    elif .5<m[2]<.65:
        q=refine(p,.03,lambda P:np.ones(len(P),bool)); q=clip(q,hole)[1]
        a,b=cut(q,lambda P:-.6-P[:,1]); put(f'fender-f{s}__strip','trim',a); put(f'quarter-{s}__strip','trim',b)
    else: put(f'fender-f{s}__trim' if m[1]<0 else f'quarter-{s}__trim','paint',p)
# main shell by seams
b,body=cut(body,lambda P:np.minimum(.538-P[:,2],-1.40-P[:,1])); put('bumper-front__cover','paint',b)
b,body=cut(body,lambda P:np.minimum(.672-P[:,2],P[:,1]-1.42)); put('bumper-rear__cover','paint',b)
QUART=lambda P:np.maximum.reduce([np.minimum(P[:,1]-.70,.94-P[:,2]),P[:,1]-(1.36+(1.36-P[:,2])*.35),np.minimum(P[:,1]-1.24,1.20-P[:,2])])      # quarter panel with the lower C-pillar, the rest is roof
tw=lambda z:np.interp(z,[.69,.72,.96,1.06],[.445,.462,.578,.615])
b,body=cut(body,lambda P:np.minimum.reduce([tw(P[:,2])-np.abs(P[:,0]),P[:,1]-1.70,P[:,2]-.692])); put('trunk__lid','paint',b)
for sg in(1,-1):
    s=LR(sg)
    h,body=cut(body,lambda P:P[:,0]*sg)
    f,h=cut(h,lambda P:np.minimum(-.69-P[:,1],1.0-P[:,2])); put(f'fender-f{s}__panel','paint',f)
    lo,h=cut(h,lambda P:np.minimum(.335-P[:,2],.93-P[:,1])); put(f'sill__panel-{s}','paint',lo)
    q,h=cut(h,QUART); put(f'quarter-{s}__panel','paint',q)
    put('roof__panel','paint',h)

# ---------- greenhouse: one swept surround per side, black frame band, glass, pillar covers ----------
from scipy.interpolate import RBFInterpolator, splprep, splev
T3,v3,_,_=find('TrafficGlassOpaque'); c3=comps(v3,T3); T3=bend(T3)
Tg,vg,mg,_=find('TrafficLightGlass'); cg=comps(vg,Tg); Tg=bend(Tg)
def isside(p): return abs(p[...,0]).min()>.5 and p[...,2].min()>.88 and p[...,1].max()>.5
op=[T3[c3==c] for c in np.unique(c3)]; cl=[(Tg[cg==c],mg[cg==c][0]) for c in np.unique(cg)]
def smooth_fill(H,known,it=2):
    """membrane+plate fill of unknown cells from known ones"""
    from scipy.sparse import lil_matrix; from scipy.sparse.linalg import spsolve
    n,m=H.shape; idx=-np.ones(H.shape,int); u=np.argwhere(~known); idx[~known]=np.arange(len(u)); A=lil_matrix((len(u),len(u))); B=np.zeros(len(u))
    st=[(0,0,20),(1,0,-8),(-1,0,-8),(0,1,-8),(0,-1,-8),(1,1,2),(1,-1,2),(-1,1,2),(-1,-1,2),(2,0,1),(-2,0,1),(0,2,1),(0,-2,1)]
    for r,(i,j) in enumerate(u):
        for di,dj,w in st:
            a,b=min(max(i+di,0),n-1),min(max(j+dj,0),m-1)
            if known[a,b]: B[r]-=w*H[a,b]
            else: A[r,idx[a,b]]+=w
    R=H.copy(); R[~known]=spsolve(A.tocsr(),B); return R
# glass: one smooth cubic through the source panes of both sides
_g=np.concatenate([p for p in op+[q for q,_ in cl] if isside(p)])[...,:3].reshape(-1,3); _g=np.unique(np.round(np.abs(_g)*[1,0,0]+_g*[0,1,1],4),axis=0)
_gb=lambda y,z:np.stack([np.ones_like(y),y,z,y*y,y*z,z*z,y**3,y*y*z,y*z*z,z**3],-1); _w=np.ones(len(_g))
for _ in range(12): _gk=np.linalg.lstsq(_gb(_g[:,1],_g[:,2])*_w[:,None],_g[:,0]*_w,rcond=None)[0]; _w=1/np.maximum(np.abs(_g[:,0]-_gb(_g[:,1],_g[:,2])@_gk),.0015)**.5
def GX(y,z): return _gb(np.asarray(y,float),np.asarray(z,float))@_gk-.002
def GN(y,z): e=1e-3; return unit(np.stack([np.ones_like(np.asarray(y,float)),-(GX(np.add(y,e),z)-GX(np.subtract(y,e),z))/(2*e),-(GX(y,np.add(z,e))-GX(y,np.subtract(z,e)))/(2*e)],-1))
def GP(y,z,h=0.): return np.stack([GX(y,z),np.asarray(y,float),np.asarray(z,float)],-1)+GN(y,z)*np.asarray(h)[...,None]
# paint edge along the window as the source has it, from the foot of the A-pillar to the kink (left side; the shell is symmetric there)
from scipy.spatial import cKDTree
_wt=next(p for p in wintrim if p[...,0].mean()>0); _m=mainsrc.reshape(-1,8); _m=_m[(_m[:,0]>.4)&(_m[:,3]>.53)&((_m[:,2]>1.0)|(_m[:,1]<-.4))]; _m=_m[cKDTree(_wt[...,:3].reshape(-1,3)).query(_m[:,:3])[0]<.004]
_m=_m[np.unique(np.round(_m[:,:3],3),axis=0,return_index=True)[1]]; _m=_m[np.argsort(-np.arctan2(_m[:,2]-1.1,_m[:,1]-.3)%(2*np.pi)+0)]; _a=np.arctan2(_m[:,2]-1.0,_m[:,1]-.3); _m=_m[np.argsort(-np.where(_a<-1.6,_a+2*np.pi,_a))]
EDGE=_m[:,:6]; KSRC=EDGE[EDGE[:,1]>1.20]                      # source edge round the coupé's kink
TIP=(1.3125,.9745); KINK_=[(1.3450,1.1545),(1.377,1.1120),(1.375,1.0750),(1.354,1.0400),(1.332,1.0065),TIP]      # sedan kink, traced from the side photo
# --- shell between the coupé's window edge and the sedan's: smooth continuation of the pillar surface
TH=np.radians(32); E1=np.array([np.cos(TH),0,np.sin(TH)]); E2=np.array([-np.sin(TH),0,np.cos(TH)])
crease=lambda y:.9790+(np.asarray(y)-1.3368)*.0247            # upper line of the belt fold behind the window
ksl=LineString(np.r_[KSRC[:,1:3],[[1.3368,.979]]]); kink_poly=Polygon(np.r_[KSRC[:,1:3],[[1.3368,.979],[1.318,.9785]],np.array(KINK_[::-1])[1:]-[.012,0],[[1.28,1.18]]]).buffer(.003)
grid_=lambda T,sg:np.c_[T[...,:3].reshape(-1,3)*[sg,1,1],T[...,3:6].reshape(-1,3)*[sg,1,1]]
CAP={}
for sg in(1,-1):
    s=LR(sg); S=np.concatenate([np.concatenate(out[(n,'paint')]) for n in('roof__panel',f'quarter-{s}__panel')]); q=grid_(S,sg); q=q[(q[:,0]>.5)&(q[:,1]>1.10)&(q[:,1]<1.62)&(q[:,2]>crease(q[:,1])+.0015)&(q[:,3]>.5)]
    q=q[np.unique(np.round(q[:,:3],4),axis=0,return_index=True)[1]]; d=shapely.distance(ksl,shapely.points(q[:,1:3])); q=q[d<.115]
    f=RBFInterpolator(np.c_[q[:,1],q[:,:3]@E2],q[:,:3]@E1,kernel='thin_plate_spline',smoothing=2e-6,degree=2,neighbors=None); res=f(np.c_[q[:,1],q[:,:3]@E2])-q[:,:3]@E1; print('kink patch residual mm',s,np.round(np.percentile(np.abs(res),[50,95,100])*1000,2))
    y_=np.arange(1.19,1.50,.0085); s_=np.arange((np.array([.76,0,.96])@E2),(np.array([.55,0,1.30])@E2),.0085); yy,ssg=np.meshgrid(y_,s_,indexing='ij'); ev=lambda a,b:f(np.c_[a.ravel(),b.ravel()]).reshape(a.shape); h=ev(yy,ssg); e=1e-3
    hy,hs=(ev(yy+e,ssg)-ev(yy-e,ssg))/(2*e),(ev(yy,ssg+e)-ev(yy,ssg-e))/(2*e); P=h[...,None]*E1+ssg[...,None]*E2; P[...,1]=yy; N=unit(E1-hs[...,None]*E2-hy[...,None]*np.array([0,1.,0]))
    PT=quads(np.concatenate([P,N,np.zeros(yy.shape+(2,))],-1)); CAP[sg]=PT                      # left-hand frame
band_=ksl.buffer(.036); zoneK=unary_union([band_,kink_poly]).intersection(Polygon([(1.215,crease(1.215)+.001),(1.6,crease(1.6)+.001),(1.6,1.30),(1.215,1.30)])).buffer(0); zoneK=max(getattr(zoneK,'geoms',[zoneK]),key=lambda g:g.area)
zoneP=zoneK.union(Polygon([(1.290,.9725),(1.352,.9725),(1.352,.990),(1.290,.990)]))      # the new skin runs on down behind the belt fold
# --- outer edge of the bright strip: fair curve through the edge points
_nrm=lambda T,h:unit(T[h[2]][:,3:6].mean(0)); kt=tree(CAP[1]); kp=[]
for y,z in KINK_: h=kt.ray_cast(Vector((1.3,y,z)),Vector((-1,0,0))); kp.append((*h[0],*_nrm(CAP[1],h)) if h[0] is not None else (float(beltx(y)),y,z,.88,.05,.47))
U=np.r_[EDGE[EDGE[:,1]<1.31] if True else EDGE,np.array(kp)]; U=U[np.r_[True,np.linalg.norm(np.diff(U[:,:3],axis=0),axis=1)>.012]]; print('edge points',len(U),np.round(U[[0,-1],:3],3).tolist())
tck,u_=splprep(U[:,:3].T,s=len(U)*(.0009)**2,k=3); tt=np.linspace(0,1,1201); C=np.array(splev(tt,tck)).T; print('strip vs source edge, mm',np.round(np.linalg.norm(np.array(splev(u_,tck)).T-U[:,:3],axis=1).max()*1000,2))
L_=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))]; curv=np.linalg.norm(np.gradient(np.gradient(C,L_,axis=0),L_,axis=0),axis=1); curv=gaussian_filter(curv,12); w=np.r_[0,np.cumsum((1/.030+curv*11)[1:]*np.diff(L_))]; nT=int(w[-1]); si=np.interp(np.linspace(0,w[-1],nT),w,tt)      # denser where it bends
C=np.array(splev(si,tck)).T; T_=unit(np.array(splev(si,tck,der=1)).T); NP=unit(np.stack([gaussian_filter(np.interp(si,u_,U[:,3+k]),1.2,mode='nearest') for k in range(3)],-1)); NG=GN(C[:,1],C[:,2])
def frame(C,T,N): N=unit(N-(N*T).sum(1,keepdims=True)*T); B=np.cross(N,T); c=np.array([.6,.35,1.12]); B*=np.sign((B*(c-C)).sum()); return N,B
NT,BT=frame(C,T_,NP*.45+NG*.55)
def sweep(C,N,B,pr): return np.stack([C+B*b+N*n for b,n in pr],1)
W1=.0112                                                     # width of the bright strip
STRIP=[(-.0022,-.0035),(-.0021,.0008),(-.0012,.0025),(.0005,.0036),(.0030,.0042),(.0055,.0041),(.0078,.0034),(.0092,.0024),(.0101,.0008),(.0103,-.0045)]
STRIP=[(1.32*w,h) for w,h in STRIP]
W1=.0143
def landing(C,B,w,h):
    p=C+B*w; return GP(p[:,1],p[:,2],h)
def bandgrid(C,N,B,w0,w1,lip):
    """from the groove behind the strip down to the glass: frame face (matte), then the rubber lip"""
    a=[C+B*(w0-.0005)-N*.0050,C+B*(w0+.0012)-N*.0046,C+B*(w0+.0016)-N*.0012,C+B*(w0+.0030)-N*.0004]; e=landing(C,B,w1,.0034); n=unit(NG if len(C)==len(NG) else N)
    p=a[-1]; mid=[p+(e-p)*t+N*(.0022*np.sin(np.pi*t))-N*(.0016*(abs(t-.52)<.03)) for t in(.18,.36,.49,.52,.55,.72,.88)]; f=np.stack(a+mid+[e],1)
    l=np.stack([e,landing(C,B,w1+.0006,.0040),landing(C,B,w1+lip*.45,.0036),landing(C,B,w1+lip*.85,.0020),landing(C,B,w1+lip,.0003),landing(C,B,w1+lip,-.0030)],1); return f,l
FB,LB=bandgrid(C,NT,BT,W1,.0370,.0045)
# belt strips
yb=np.r_[np.linspace(-.415,BP-.05,16),BP-.0021,BP+.0021,np.linspace(BP+.05,1.335,24)]; CB=np.stack([beltx(yb)-.0002,yb,beltz(yb)],-1); TB=unit(np.gradient(np.stack([beltx(yb),yb,beltz(yb)],-1),yb,axis=0)); NB=unit(GN(yb,beltz(yb)+.006)*.55+np.array([.45,0,0])); NB,BB=frame(CB,TB,NB)
SB=sweep(CB,NB,BB,STRIP); W2=.0140
def blip(C,B,N,w0,w1): return np.stack([C+B*(w0-.0008)-N*.0045,C+B*(w0-.0003)+N*.0002,landing(C,B,w0+.0022,.0046),landing(C,B,w1*.6+w0*.4,.0040),landing(C,B,w1-.0010,.0024),landing(C,B,w1,.0003),landing(C,B,w1,-.002)],1)
LBb=blip(CB,BB,NB,W2,.0185)
ref_=lambda V:np.array([1.,0,.35])
STR,SBT=surf(sweep(C,NT,BT,STRIP),ref_(0)),surf(SB,ref_(0))
# mitre of the two strips at the rear door gap: through the outer corner and the corner of the inner edges
O=np.array([CB[np.argmin(abs(yb-1.31)),1],0.]); O=np.array([1.3085,float(beltz(1.3085))-.002]); I=np.array([1.3085-.0068,float(beltz(1.30))+.0118]); mdir=(I-O)/np.linalg.norm(I-O); mnor=np.array([mdir[1],-mdir[0]]); mit=lambda P:(P[:,1:]-O)@mnor      # >0: rear of the joint
print('mitre normal',mnor)
beltin=lambda P,w:P[:,2]-(beltz(P[:,1])+w)
def endcap(T,fn,c):
    """close a cut end: fan over the section where fn is ~0"""
    P=T.reshape(-1,8); k=np.abs(fn(P[:,:3]))<2e-6; q=np.unique(np.round(P[k][:,:3],6),axis=0)
    if len(q)<3: return np.zeros((0,3,8))
    m=q.mean(0); a=np.linalg.svd(q-m)[2]; ang=np.arctan2((q-m)@a[1],(q-m)@a[0]); q=q[np.argsort(ang)]; n=np.array(c,float); r=np.roll(q,-1,0); z=np.zeros((len(q),2)); f=lambda p:np.c_[p,np.tile(n,(len(q),1)),z]; return np.stack([f(np.tile(m,(len(q),1))),f(q),f(r)],1)
def trimmed(T,fn,c):
    a=cut(T,fn)[0]; return np.concatenate([a,endcap(a,fn,c)])
J=.00035
chrome=[trimmed(trimmed(STR,lambda P:np.where((P[:,1]>1.0)&(P[:,2]<1.06),mit(P)-J,1.),(0,-.8,-.6)),lambda P:np.where(P[:,1]<-.5,P[:,2]-.9145,1.),(0,-.5,-.86))]
bt=trimmed(SBT,lambda P:-mit(P)-J,(0,.9,.4)); chrome+=[trimmed(bt,lambda P:BP+.022-P[:,1],(0,1,0)),trimmed(bt,lambda P:P[:,1]-BP-.026,(0,-1,0))]
# door frame band: ends on the belt strip, split where the doors meet
gapy=lambda z:BP+.024+.224*(np.asarray(z)-.945); frontline=lambda z:.278+.306*(np.asarray(z)-.957); rearline=lambda z:.447+.125*(np.asarray(z)-.957); div=lambda z:1.017+.125*(np.asarray(z)-.957); DW=.0165; GAPW=.0022
face,lip_=surf(FB,ref_(0)),surf(LB,ref_(0)); face=cut(face,lambda P:beltin(P,.009))[0]; lip_=cut(lip_,lambda P:beltin(P,.009))[0]; lipb=cut(surf(LBb,ref_(0)),lambda P:.012-mit(P))[0]
face=np.concatenate(cut(face,lambda P:np.abs(P[:,1]-gapy(P[:,2]))-GAPW)[:1]); lipb=cut(lipb,lambda P:np.abs(P[:,1]-gapy(P[:,2]))-GAPW)[0]
inner_=lambda y0,y1:None
# covers: upright bars standing proud of the glass, from the belt strip up under the frame band
def topz(y,w):                                               # height of the curve offset w from the strip edge
    q=C+BT*w; k=q[:,1]; m=q[:,2]>1.0; o=np.argsort(k[m]); return float(np.interp(y,k[m][o],q[m,2][o]))
def upright(ya,yb_,edge,n=15):
    """ya, yb_: edges as functions of z; edge = (kind,kind) with 'g' glass lip or 'd' shut gap"""
    lipw=.0042; H_=.0050; z0=lambda y:float(beltz(y))+.0142; rows=[]
    cols=[]; A=[(0,-.0015),(.0003,.0012),(.0018,.0032),(lipw-.0004,.0034)]; Af=[(lipw,.0024),(lipw+.0004,H_-.0008),(lipw+.0014,H_)]; D=[(0,-.006),(0,H_-.0016),(.0004,H_-.0005),(.0015,H_)]
    def build(la,lb,ma,mb):
        pts=[('a',d,h) for d,h in la]+[('m',t,H_) for t in(.33,.67)]*(1 if ma else 0)+[('b',d,h) for d,h in lb[::-1]]; V=np.zeros((n,len(pts),3))
        for j,(k,d,h) in enumerate(pts):
            for i in range(n):
                t=i/(n-1); z=.957
                for _ in range(4):
                    y=float(ya(z))+d if k=='a' else float(yb_(z))-d if k=='b' else float(ya(z))*(1-d)+float(yb_(z))*d; z=z0(y)*(1-t)+(topz(y,.0165))*t
                V[i,j]=GP(y,z,h)
        foot=V[:1].copy(); foot[0]=GP(V[0,:,1],V[0,:,2]-.0004,np.minimum(np.array([h for *_,h in pts]),-.0015)); return np.concatenate([surf(V,ref_(0)),surf(np.concatenate([foot,V[:1]]),np.array([.3,0,-1.]))])
    fa=Af if edge[0]=='g' else D; fb=Af if edge[1]=='g' else D; f=build(fa,fb,True,True); l=[]
    for k,(e,sidefn) in enumerate(zip(edge,(ya,yb_))):
        if e!='g': continue
        sgn=1 if k==0 else -1; V=np.zeros((n,len(A),3))
        for j,(d,h) in enumerate(A):
            for i in range(n):
                t=i/(n-1); z=.957
                for _ in range(4): y=float(sidefn(z))+sgn*d; z=z0(y)*(1-t)+topz(y,.0300)*t
                V[i,j]=GP(y,z,h)
        l.append(surf(V,ref_(0)))
    return f,(np.concatenate(l) if l else np.zeros((0,3,8)))
cov=[upright(frontline,lambda z:gapy(z)-GAPW,'gd'),upright(lambda z:gapy(z)+GAPW,rearline,'dg'),upright(lambda z:div(z)-DW,lambda z:div(z)+DW,'gg',11)]
# inside of the B-pillar, from the door cards up into the headliner. Part of the window frame: it stays when the roof comes off
_z=np.linspace(.89,1.35,14); _f,_r=frontline(_z)+.0035,rearline(_z)-.0035; _u=[(0,-.001),(.001,-.014),(.009,-.024),(.028,-.030)]; _in=lambda hs:np.stack([GP(_f+d,_z,np.full(14,h)) for d,h in hs]+[GP((_f+_r)/2,_z,np.full(14,hs[-1][1]))]+[GP(_r-d,_z,np.full(14,h)) for d,h in hs[::-1]],1)
_v=_in(_u); post=np.concatenate([surf(_v,np.array([-1.,0,0])),surf(np.stack([_v[-1],_in([(d,-.001) for d,_ in _u])[-1]]),np.array([0,0,1.]))])
# dark channel behind the shut gap
zz_=np.linspace(.945,1.375,18); GV=np.stack([GP(gapy(zz_)+d,zz_,np.full(18,h)) for d,h in((-.012,-.006),(0,-.006),(.012,-.006))],1); topg=lambda P:topz_v(P[:,1])-P[:,2]
_q=C+BT*.004; _k=_q[:,2]>1.0; _o=np.argsort(_q[_k,1]); topz_v=lambda y:np.interp(y,_q[_k,1][_o],_q[_k,2][_o]); channel=cut(surf(GV,ref_(0)),topg)[0]
# panes: end under the lips
inn=C+BT*.0375; k=(inn[:,2]>beltz(inn[:,1])+.013)&(inn[:,1]>-.62); open_=Polygon(np.r_[inn[k][:,1:],[[y,float(beltz(y))+.0165] for y in np.linspace(inn[k][-1,1],inn[k][0,1],40)]]).buffer(0)
open_=max(getattr(open_,'geoms',[open_]),key=lambda g:g.area)
zq=np.linspace(.90,1.42,14); half=lambda f0,f1:Polygon([(float(f0(z)),z) for z in zq]+[(float(f1(z)),z) for z in zq[::-1]]); K=lambda c:(lambda z:c)
PANE={'f':open_.intersection(half(K(-.4035),lambda z:frontline(z)+.0025)),'r':open_.intersection(half(lambda z:rearline(z)-.0025,lambda z:div(z)-DW+.0025)),'q':open_.intersection(half(lambda z:div(z)+DW-.0025,K(1.6)))}
yg=np.arange(-.45,1.42,.045); zg=np.arange(.92,1.40,.04); yy,zz2=np.meshgrid(yg,zg,indexing='ij'); GG=np.concatenate([GP(yy,zz2),np.broadcast_to(GN(yy,zz2),yy.shape+(3,)),np.zeros(yy.shape+(2,))],-1); GG=quads(GG)
MIR=lambda T,sg:T if sg>0 else flipx(T)
def flipx(T): T=T.copy(); T[...,0]*=-1; T[...,3]*=-1; return T[:,::-1]
edgeline=C-BT*0.0; openout=Polygon(np.r_[C[:,1:],[[y,float(beltz(y))] for y in np.linspace(C[-1,1],C[0,1],60)]]).buffer(0); under=openout.buffer(-.0010,join_style='mitre')
# dark plugs that close the shut gaps from the shoulder up behind the belt strip
def plug(yc,w=.016):
    y=np.linspace(yc-w,yc+w,5); P5,N5=SK[1].at(np.c_[y,LZ[4](y)]); P6,N6=SK[1].at(np.c_[y,LZ[5](y)]); a=np.stack([beltx(y)-.0035,y,beltz(y)-.0055],-1); b=np.stack([beltx(y)-.0085,y,beltz(y)+.0095],-1); return surf(np.stack([P5-N5*.012,P5-N5*.007,P6-N6*.006,a,b],1),np.array([1.,0,.3]))
plugs=[plug(BP+.022),plug(1.306)]
_i=np.flatnonzero((C[:,1]<-.53)&(C[:,1]>-.668)&(C[:,2]<1.1)); _y=C[_i,1]; footpl=surf(np.stack([(C+BT*.0098-NT*.0052)[_i],(C+BT*.0110-NT*.0075)[_i],np.stack([beltx(_y)-.007,_y,beltz(_y)+.002],-1),np.stack([beltx(_y)-.002,_y,beltz(_y)-.010],-1)],1),np.array([1.,0,.3]))      # closes the corner at the foot of the A-pillar
for sg in(1,-1):
    s=LR(sg)
    for t in plugs: put(f'sill__backing-{s}','gap',MIR(t,sg))
    # shell: swap the kink zone, then tuck the edge under the strip
    fz=sdf(zoneK); fu=sdf(under)
    for key in(('roof__panel','paint'),(f'quarter-{s}__panel','paint')):
        L=[]
        for t in out[key]:
            a_,b_=cut(t,lambda P:P[:,0]*sg-.45); a_=refine(a_,.05,lambda P:(P[...,1].min(1)>1.1)&(P[...,1].max(1)<1.6)&(P[...,2].min(1)>.96)) if len(a_) else a_; a_=clip(a_,zoneK)[1]; L+=[a_,b_]
        out[key]=L
    pp=clip(clip(MIR(CAP[sg],sg),zoneP)[0],under)[1]; W=np.concatenate([t for key in(('roof__panel','paint'),(f'quarter-{s}__panel','paint')) for t in out[key]]); W=W[W[...,0].min(1)*sg>.4] if sg>0 else W[W[...,0].max(1)<-.4]
    # shading: continue the normal field of the pillar into the new skin
    W=W.reshape(-1,3,8); W=W[(W[...,1].min(1)>1.05)&(W[...,1].max(1)<1.70)&(W[...,2].min(1)>crease(W[...,1]).max(1)+.004)]; n0=pp[...,3:6].copy()
    J_=[pp]; R_=[]
    for key in(('roof__panel','paint'),(f'quarter-{s}__panel','paint')):      # both sides of the seam are fitted together
        for i_,t in enumerate(out[key]):
            c=t[...,:3].mean(1); near=(c[:,0]*sg>.45)&(c[:,1]>1.16)&(c[:,1]<1.60)&(t[...,2].min(1)>crease(t[...,1]).max(1)-.0002)
            if near.any(): R_.append((key,i_,near)); J_.append(t[near])
    N_=[len(q) for q in J_]; J_=np.concatenate(J_); o_=J_[...,3:6].copy(); far_=np.concatenate([W])
    J_=calm(J_,.050,12.,S=np.concatenate([far_,pp]),keep=False)
    for _ in range(3): J_=calm(J_,.045,12.,S=J_,keep=False)
    w=(1-ss(.045,.10,shapely.distance(zoneK,shapely.points(J_[...,1:3].reshape(-1,2))))).reshape(-1,3,1); J_[...,3:6]=unit(o_*(1-w)+J_[...,3:6]*w); print('kink normals turned by, deg',np.round(np.percentile(np.degrees(np.arccos(np.clip((o_*J_[...,3:6]).sum(-1),-1,1))),[50,90,100]),1))
    J_=np.split(J_,np.cumsum(N_)[:-1]); pp=J_[0]
    for (key,i_,near),q in zip(R_,J_[1:]): t=out[key][i_].copy(); t[near]=q; out[key][i_]=t
    a_,b_=cut(pp,QUART); put('roof__panel','paint',b_); put(f'quarter-{s}__panel','paint',a_)
    for t in chrome: put('glass-side__trim-'+s,'chrome',MIR(t,sg))
    for t in(lip_,lipb,*[c[1] for c in cov]): put('glass-side__trim-'+s,'trim',MIR(t,sg))
    for t in(face,*[c[0] for c in cov]): put('glass-side__frame-'+s,'trim-matte',MIR(t,sg))
    put('glass-side__frame-'+s,'gap',MIR(channel,sg)); put('glass-side__frame-'+s,'trim-matte',MIR(footpl,sg)); put('glass-side__frame-'+s,'vinyl',MIR(post,sg))
    for n,p in PANE.items(): put(f'glass-side__{n}{s}','glass',MIR(clip(GG,p)[0],sg))
print('panes',{n:round(p.area,3) for n,p in PANE.items()})
for p in op:
    c=p[...,:3].reshape(-1,3).mean(0); s=LR(c[0])
    if isside(p): continue
    if len(p)<10: put('lighting-int__mirror-glass','trim',p)
    elif abs(c[0])>.7: pass
    elif c[1]<0: a,b=cut(p,lambda P:P[:,2]-1.275); put('windscreen__trim','trim',a); put('windscreen__surround','trim',b)      # upper moulding, surround
    else: put('rear-window__surround','trim',p)
for p,mi in cl:
    c=p[...,:3].reshape(-1,3); lo,hi=c.min(0),c.max(0); m=(lo+hi)/2; s=LR(m[0])
    if isside(p): continue
    if m[1]>1.9: put('trunk__plate-light' if m[2]>.87 and abs(m[0])<.2 else (f'taillight-{s}__lens' if m[2]>.6 else 'bumper-rear__reflector'),'tail' if m[2]<.87 else 'glass',p) if m[2]<.6 or m[2]>.87 else [put(f'taillight-{s}__lens',mm,q) for mm,q in zip(('tailamber','tail'),cut(p,lambda P:P[:,2]-.878))]
    elif m[1]<-1.7 and m[2]>.5:
        a,b=cut(p,lambda P:.625+.27*(P[:,2]-.585)-np.abs(P[:,0])); put(f'headlight-{s}__lens','lens',a); put('indicator__front-'+s,'amber',b)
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
    if any(p is w for w in wintrim): continue      # replaced by the swept strip
    if len(p)<8 and abs(m[0])>.6 and m[1]>1.2 and m[2]>1: continue   # latch of the coupé's opening side window
    if len(p)==10 and m[1]<-1.05 and m[2]>.9: put('hood__washer-jets','trim',p); continue   # washer nozzles go with the bonnet
    if hi[2]<.4 and lo[1]<-.9 and hi[1]>.9: put('sill__panel-'+s,'trim',p); continue
    if .30<m[1]<.62 and .78<m[2]<.93 and abs(m[0])>.78: continue   # coupé lock and latch outline
    if abs(m[0])>.75 and -.55<m[1]<-.35 and m[2]>.92: continue   # coupé mirror glass and foot gasket: the coupé mirror itself is not used, these stayed behind as floating fins
    if m[1]<-1.95 and m[2]>.55 and abs(m[0])<.3: put('grille__kidney-'+s,'chrome' if len(p)>200 else 'trim',p)
    elif len(p)>800:
        a,b=cut(p,lambda P:-1.4-P[:,1]); _c=b[...,:3].mean(1); b=b[~((_c[:,1]<-.955)&(abs(_c[:,0])<.74)&(_c[:,2]>.70))]; put('windscreen__cowl','trim',b)
    elif m[1]<-1.7 and len(p)>190: pass
    elif m[1]>1.9 and m[2]<.36 and abs(m[0])>.4 and len(p)>150: put('exhaust-rear__tips','chrome',p)
    elif lo[1]>2.19 and .385<lo[2]<.4 and hi[2]<.43 and np.ptp(c[:,0])<.05: continue  # donor parking sensor plugs
    elif m[1]>1.9 and m[2]<.7 or (hi[1]>2.2 and lo[1]<1.6 and hi[2]<.75): put('bumper-rear__trim','trim',p)
    elif hi[1]>2.2 and lo[1]<1.3: put('rear-window__seal','trim',p)
    elif m[1]>1.7: put('trunk__seal','trim',p)
    elif -1.1<m[1]<-.5 and m[2]>.85: put('wipers__arms','trim',p)
    elif m[1]<-1.4: pass
    else: put('windscreen__trim','trim',p)
pr=deform(find('LicensePlate')[0].copy())[...,:3].reshape(-1,3); PLATE_R=(pr.max(0)[1],(pr.min(0)[2]+pr.max(0)[2])/2)
for k,(T,_,_,_) in src.items():
    if 'Badge' in k and not k.startswith('w'):
        T=deform(T.copy()); m=T[...,:3].reshape(-1,3).mean(0)
        if m[1]>1.5: continue  # rigid boot badge added after shaping the lid
        if m[1]<-1.5: put('badges__front','badge',T); continue
        put('hood__washer-jets','trim-matte',T); gt=tree(T); R_=[]      # air grille at the rear edge of the bonnet: slats on a dark plate
        for x in np.linspace(-.283,.283,71):
            ys=[y for y in np.arange(-1.16,-1.03,.001) if gt.ray_cast(Vector((float(x),float(y),1.2)),Vector((0,0,-1)))[0] is not None]
            if len(ys)<30: continue
            q=[]
            for y in np.linspace(ys[0]+.003,ys[-1]-.003,4): z=gt.ray_cast(Vector((float(x),float(y),1.2)),Vector((0,0,-1)))[0].z; q.append([(x-.0017,y,z),(x-.0011,y,z+.0018),(x+.0011,y,z+.0018),(x+.0017,y,z)])
            R_.append(surf(np.array(q),np.array([0,0,1.])))
        put('hood__washer-jets','trim',np.concatenate(R_))
# ---------- sedan tail lights: outlines measured in photos of real cars, the coupé's lamps are lower and round at the inner end ----------
from scipy.interpolate import RectBivariateSpline
TC,TR=np.array([.47,1.93]),.30                               # axis the rear corner is unrolled around; s = angle x TR
tq=lambda P:np.stack([TR*np.arctan2(np.abs(P[...,0])-TC[0],P[...,1]-TC[1]),P[...,2]],-1)
MOVE=lambda z:.022*ss(.700,1.010,1.71-np.maximum(z,.72))     # the sedan's gap between lid and wing is steeper: further out at the foot
seam0=lambda z:np.interp(z,[.69,.72,.738,.96],[.445,.462,.4655,.5655]); seam=lambda z,d=0.:seam0(z)+MOVE(z)+d
OUTER=np.array([(.462,2.245,.7225),(.52,2.241,.7215),(.591,2.228,.7205),(.653,2.208,.7195),(.697,2.178,.7185),(.722,2.139,.7185),(.736,2.095,.7195),(.744,2.058,.7235),(.747,2.029,.733),(.747,2.020,.750),(.742,2.022,.774),(.734,2.031,.808),(.723,2.050,.843),(.7115,2.071,.875),(.700,2.092,.902),(.688,2.117,.925),(.676,2.148,.939),(.647,2.186,.944),(.609,2.201,.9450),(.558,2.212,.9445)])
INNER=np.array([(.525,2.222,.8705),(.499,2.224,.8705),(.456,2.228,.8700),(.4235,2.231,.8675),(.408,2.234,.8565),(.398,2.239,.836),(.383,2.246,.800),(.3685,2.254,.765),(.3645,2.256,.746),(.3685,2.257,.7315),(.382,2.257,.7245),(.415,2.255,.7225),(.458,2.250,.7225)])
WINDOW=[(.4225,.853),(seam(.853,-.0085),.853),(seam(.811,-.0085),.811),(.416,.811)]      # reversing light
SEALS=(('trunk__seal','trim'),('rear-window__seal','trim'))      # the second runs down the gap from the rear window
SPLIT=.8705                                                  # indicator above, red below
class Corner:
    """the rear corner without lamp, gaps and folds: r over (s,z)"""
    def __init__(k,T,old):
        s=np.arange(-.150,.4561,.006); z=np.arange(.690,.9791,.006); H=np.full((len(s),len(z)),np.nan); tr=tree(T)
        for i,a in enumerate(s/TR):
            d=np.array([np.sin(a),np.cos(a),0])
            for j,h in enumerate(z):
                p,n,_,_=tr.ray_cast(Vector((*(TC+d[:2]*.5),float(h))),Vector(-d),.30)
                if p is not None and abs(n@Vector(d))>.45: H[i,j]=np.hypot(p.x-TC[0],p.y-TC[1])
        S_,Z_=np.meshgrid(s,z,indexing='ij'); x=TC[0]+np.sin(S_/TR)*np.where(np.isnan(H),.31,H); bad=np.isnan(H)|(np.abs(x-seam0(Z_))<.011)|(np.abs(shapely.distance(old.boundary,shapely.points(S_,Z_)))<.005)
        H=smooth_fill(np.where(bad,.31,H),~bad); k.f=RectBivariateSpline(s,z,gaussian_filter(H,.8,mode='nearest'))
    def at(k,q):
        q=np.asarray(q,float); a,z=q[...,0]/TR,q[...,1]; r,rs,rz=(k.f.ev(q[...,0],z,dx=i,dy=j) for i,j in((0,0),(1,0),(0,1))); d=np.stack([np.sin(a),np.cos(a),0*a],-1); t=np.stack([np.cos(a),-np.sin(a),0*a],-1)
        N=np.cross(t*(r/TR)[...,None]+d*rs[...,None],d*rz[...,None]+np.array([0,0,1.])); P=d*r[...,None]; P[...,:2]+=TC; P[...,2]=z; return P,unit(N)*np.sign((N*d).sum(-1,keepdims=True))
    def soup(k,q,h):
        """points of the corner lifted by h(q), normals of the lifted surface"""
        F=lambda q:(lambda P,N:P+N*h(q)[...,None])(*k.at(q)); e=4e-4; P=F(q); N=np.cross(F(q+[e,0])-F(q-[e,0]),F(q+[0,e])-F(q-[0,e])); N=unit(N)*np.sign((N*k.at(q)[1]).sum(-1,keepdims=True)); return np.concatenate([P,N,np.zeros(q.shape)],-1)
    def grid(k,poly,st,h,fine=None):
        a,b,c,d=poly.bounds; s,z=(np.linspace(u-1e-4,v+1e-4,max(2,int((v-u)/e)+2)) for u,v,e in((a,c,st[0]),(b,d,st[1]))); q=quads(np.concatenate([np.stack(np.meshgrid(s,z,indexing='ij'),-1),np.zeros((len(s),len(z),6))],-1)); f=sdf(poly)      # cut in the plane, then lifted
        if fine: q=tess(q,180,9,fine[0],4,0,lambda P:np.abs(f(P[...,:2].reshape(-1,2))).reshape(-1,3)<fine[1])
        q=cut(q,lambda P:f(P[:,:2]))[0]; return k.soup(q[...,:2],h)
def ring(poly,st=.004):
    n=int(poly.length/st); return np.array([poly.exterior.interpolate(v).coords[0] for v in np.linspace(0,poly.length,n+1)])
def ribbon(k,poly,rows,st=.004):
    """strip along an outline; rows = (metres into the lamp, height over the corner)"""
    q=ring(poly,st); t=np.roll(q[:-1],-1,0)-np.roll(q[:-1],1,0); t=np.r_[t,t[:1]]; n=unit(np.c_[-t[:,1],t[:,0]])*(1 if poly.exterior.is_ccw else -1); V=np.stack([(lambda P,N:P+N*h)(*k.at(q+n*d)) for d,h in rows],1); P,N=k.at(q); inw=k.at(q+n*.002)[0]-P
    a,b=np.gradient(V,axis=0),np.gradient(V,axis=1); a[0]=a[-1]=V[1]-V[-2]; M_=unit(np.cross(a,b)); M_*=np.sign((M_*(N[:,None]+unit(inw)[:,None])).sum(-1,keepdims=True)); return quads(np.concatenate([V,M_,np.zeros(V.shape[:2]+(2,))],-1))
_all=lambda *keys:np.concatenate([t for k in keys for t in out.get(k,[])])
for sg in(1,-1):
    s=LR(sg); mir=MIR if sg<0 else lambda T,_:T; Q,LI=(f'quarter-{s}__panel','paint'),('trunk__lid','paint'); old_=np.concatenate([_all((f'taillight-{s}__lens','tail'),(f'taillight-{s}__lens','tailamber'))]); old_=mir(old_,sg)
    pt=mir(np.concatenate([_all(Q),_all(LI)]),sg); pt=pt[(pt[...,0].min(1)>.25)&(pt[...,1].min(1)>1.80)]; oq=unary_union([Polygon(t).buffer(1e-4) for t in tq(old_[...,:3])]).buffer(.0005).buffer(-.0005); K_=Corner(np.concatenate([old_,pt]),oq)
    for key in(Q,LI,*SEALS):                 # slide everything round the gap along the corner, depth kept
        L=mir(np.concatenate(out[key]),sg); on=lambda P:(P[...,0]>.30)&(P[...,1]>1.80)&(P[...,2]>.60)&(P[...,2]<1.01)&(np.abs(P[...,0]-seam0(P[...,2]))<.10); L=tess(L,180,9,.020,5,0,on); v=L.reshape(-1,8); i=np.flatnonzero(on(v)); q=tq(v[i,:3]); z_=np.clip(q[:,1],.695,.975)
        e=np.array([.004,0]); a=np.c_[q[:,0],z_]; dx=(K_.at(a+e)[0]-K_.at(a-e)[0])[:,0]/.008; b=a+np.c_[MOVE(q[:,1])*(1-ss(.014,.085,np.abs(v[i,0]-seam0(q[:,1]))))/dx,0*z_]; (P0,N0),(P1,N1)=K_.at(a),K_.at(b); v[i,:3]+=P1-P0; v[i,3:6]=unit(v[i,3:6]+N1-N0); out[key]=[mir(v.reshape(-1,3,8),sg)]
    top=lambda A:tq(A); curve=lambda A:spline(top(A),160); xs=lambda z,d:np.interp(seam(z,d),K_.at(np.c_[np.linspace(-.14,.16,200),np.full(200,z)])[0][:,0],np.linspace(-.14,.16,200))
    side_=lambda z0,z1,d:np.array([(xs(z,d),z) for z in np.linspace(z0,z1,12)]); shape=lambda A,d,e:smooth_poly(np.r_[(lambda c:c[(c[:,0]-[xs(z,d) for z in c[:,1]])*e>.0005])(curve(A)),side_(A[-1,2],A[0,2],d)],.0035)
    holeO,holeI=shape(OUTER,-.006,1),shape(INNER,.006,-1); lensO,lensI=(shape(A,d,e).buffer(-.0022) for A,d,e in((OUTER,.0002,1),(INNER,-.0002,-1)))
    for key in SEALS:                                        # nothing of them behind the new glass
        L=mir(np.concatenate(out[key]),sg)
        for g_ in(lensO,lensI): f=sdf(g_); fa=lambda P:np.where((P[:,0]>.3)&(P[:,1]>1.9),f(tq(P)),-1.); L=cut(L,fa)[1]
        out[key]=[mir(L,sg)]
    # paint: hole along the outline, edge moved onto the smooth corner; the lid is filled where the old lamp reached further
    for key,H_,fill in((Q,holeO,False),(LI,holeI,True)):
        L=mir(np.concatenate(out[key]),sg); zone_=unary_union([H_,oq.intersection(shapely.box(-.2,.6,xs(.80,0.),1.1)).buffer(.007)]) if fill else H_; f=sdf(zone_); fh=sdf(H_)
        tail_=lambda P:(P[...,0]>.28)&(P[...,1]>1.90)&(P[...,2]>.68)&(P[...,2]<.985); fa=lambda P:np.where(tail_(P),f(tq(P)),-1.)
        L=tess(L,180,9,.009,5,0,lambda P:np.abs(fa(P.reshape(-1,3))).reshape(-1,3)<.016); L=cut(L,fa)[1]; v=L.reshape(-1,8); q=tq(v[:,:3]); P,N=K_.at(q); w=tail_(v)*(1-ss(.001,.014,-f(q)))*ss(.005,.013,np.abs(np.abs(v[:,0])-seam(v[:,2])))*(np.linalg.norm(P-v[:,:3],axis=1)<.004)
        v[:,:3]+=(P-v[:,:3])*w[:,None]; v[:,3:6]=unit(v[:,3:6]*(1-w[:,None])+N*w[:,None]); add=[v.reshape(-1,3,8)]
        if fill:                                             # runs on just under the paint around it
            g=K_.grid(zone_.buffer(.002),(.007,.007),lambda q:0*q[...,0],(.006,.004)); g[...,:3]-=g[...,3:6]*.0002*(f(tq(g).reshape(-1,2)).reshape(-1,3,1)<-1e-5); g=cut(g,lambda P:fh(tq(P)))[1]; add.append(cut(g,lambda P:seam(P[:,2],-.004)-P[:,0])[0])
        gd=lambda T:T[(T[...,0]*(1 if key==Q else -1)-seam(T[...,2])*(1 if key==Q else -1)).min(1)>.0005]; add.append(gd(ribbon(K_,H_,[(0,0),(.0005,-.0002),(.0009,-.0006),(.0011,-.0014)]))); out[key]=[mir(t,sg) for t in add]; put(f'taillight-{s}__inner','gap',mir(gd(ribbon(K_,H_,[(.0011,-.0014),(.0012,-.0030),(.0060,-.0034)])),sg))
    for m in('tail','tailamber'): out.pop((f'taillight-{s}__lens',m),None)
    out.pop((f'taillight-{s}__inner','lighttex'),None); win=smooth_poly([(np.interp(x,K_.at(np.c_[np.linspace(-.14,.16,200),np.full(200,z)])[0][:,0],np.linspace(-.14,.16,200)),z) for x,z in WINDOW],.006); up=shapely.box(-1,SPLIT,1,2)
    for L_,parts_ in((lensO,(('tailamber',lensO.intersection(up),'chrome'),('tail',lensO.difference(up),'tailred'))),(lensI,(('tailclear',win,'chrome'),('tail',lensI.difference(win),'tailred')))):
        fl=sdf(L_); crown=lambda q:.0012-.0030*np.exp(-np.maximum(fl(q.reshape(-1,2)).reshape(q.shape[:-1]),0)/.0022)      # rounded rim, proud of the paint by a millimetre
        T=K_.grid(L_,(.012,.012),crown,(.0045,.007)); inw_=sdf(win) if L_ is lensI else lambda q:q[:,1]-SPLIT; a,b=cut(T,lambda P:inw_(tq(P))); put(f'taillight-{s}__lens',parts_[0][0],mir(a,sg)); put(f'taillight-{s}__lens','tail',mir(b,sg)); put(f'taillight-{s}__lens','tail',mir(ribbon(K_,L_,[(0,-.0018),(.0002,-.0090)]),sg))
        for m,p,back in parts_:      # reflector: fine ribs, upright behind clear glass, level behind red, with a dish for the bulb
            c=np.array(p.centroid.coords[0]); clear=back=='chrome'; saw=lambda v,w:np.abs((v/w)%1-.5)*2; h=lambda q,c=c,clear=clear:-.0130-.0016*saw(q[...,0] if clear else q[...,1],.0090)-.0100*np.exp(-((q-c)**2).sum(-1)/(.022 if clear else .034)**2)
            put(f'taillight-{s}__inner',back,mir(K_.grid(p.buffer(.0004),(.0045,.012) if clear else (.012,.0045),h),sg))
        put(f'taillight-{s}__inner','tailred',mir(ribbon(K_,L_,[(.0002,-.0080),(.0002,-.0150)]),sg))
# ---------- interior ----------
T,vt,_,_=find('Interior_Max'); c=comps(vt,T); T=deform(T.copy())
for k in np.unique(c):
    p=T[c==k]; q=p[...,:3].reshape(-1,3); lo,hi=q.min(0),q.max(0); m=(lo+hi)/2; s=LR(m[0])
    if len(p)>1000:
        # The old cockpit was a single connected skin including the headliner.
        _,shell=cut(p,lambda P:-.32-P[:,1])
        shell=shell[~((np.abs(shell[...,0])>.5)&(shell[...,1]>.5)&(shell[...,1]<.8)).all(1)|(shell[...,2].min(1)>1.318)]      # without the coupé's B-pillar, a hand further back than the sedan's
        sides,centre=cut(shell,lambda P:np.abs(P[:,0])-.63)
        upper=cut(sides,lambda P:P[:,2]-1.02)[0]
        put('roof__headliner','interior',np.concatenate([upper,cut(centre,lambda P:P[:,2]-.95)[0]]))
    elif m[2]>1.17 and abs(m[0])<.2:
        put('lighting-int__roof','interior',p)
# ---------- sedan front bumper: plain face, rectangular fogs, slatted lower grille ----------
def quad(P,N,uv=None):
    P=np.array(P,float); N=np.array(N,float); uv=np.array(uv if uv is not None else [[0,0]]*4,float); V=np.concatenate([P,np.tile(N,(4,1)),uv],1); return np.stack([V[[0,1,2]],V[[0,2,3]]])
bump=np.concatenate(out[('bumper-front__cover','paint')]); bT=tree(bump)
Xf=np.arange(-.8375,.8376,.0125); Zf=np.arange(.185,.545,.010); HF=np.full((len(Xf),len(Zf)),np.nan)
for i_,x in enumerate(Xf):
    for j_,z in enumerate(Zf):
        h_=bT.ray_cast(Vector((x,-2.6,z)),Vector((0,1,0)))
        if h_[0] is not None and h_[0].y<-1.62: HF[i_,j_]=-h_[0].y
xx,zf=np.meshgrid(Xf,Zf,indexing='ij'); hole_=(np.abs(xx)<.715)&(zf<.448); kn=~np.isnan(HF)&~hole_; kn|=np.abs(xx)>.77
source_depth=HF.copy()
HF=smooth_fill(np.where(np.isnan(HF),1.65,HF),kn); HF=(HF+HF[::-1])/2
# Rolled lip, horizontal step, hollow around the fogs, then the rub strip.
chin=_pc([.185,.210,.226,.237,.251,.302,.325,.335,.346,.355,.383,.406,.435,.444],
         [-.041,-.020,.001,.005,.001,.001,.009,.009,.003,-.006,-.013,-.009,0,0])
HF+=chin(zf)*(1-ss(.624,.705,np.abs(xx)))
# Bring the rebuilt face back to the original wrap at both bumper corners.
edge=ss(.643,.699,np.abs(xx))*(1-ss(.725,.751,np.abs(xx)))
HF+=edge*(np.where(np.isfinite(source_depth),source_depth,HF)-HF)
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
grl=smooth_poly([(-.588,.319),(.588,.319),(.552,.244),(-.552,.244)],.027)
fogs=[box(.385,.350,.621,.410,.020),box(-.621,.350,-.385,.410,.020)]
pf=fclip(fgrid(),swap.buffer(.004))[0]; pf=fclip(pf,Polygon([(-.9,.222),(-.66,.206),(.66,.206),(.9,.222),(.9,.6),(-.9,.6)]))[0]
for q in(grl,*fogs): pf=fclip(pf,q)[1]
corners=lambda p:(np.abs(p[:,0])>.664)&(p[:,2]<.44)&(p[:,1]<-1.752)
out[('bumper-front__cover','paint')]=[calm(np.concatenate([f_,b_,pf]),.024,28.,only=corners,keep=False)]
put('bumper-front__lower-grille','trim',fclip(fgrid(.045),grl.buffer(.006))[0]); put('bumper-front__lower-grille','trim',frim(grl,.045))
for z in(.266,.284,.302):
    bar=box(-.60,z-.0035,.60,z+.0035,.002).intersection(grl); put('bumper-front__lower-grille','trim',fclip(fgrid(.006),bar)[0]); put('bumper-front__lower-grille','trim',frim(bar,.03) if bar.geom_type=='Polygon' else np.zeros((0,3,8)))
for x in np.linspace(-.51,.51,11): put('bumper-front__lower-grille','trim',fclip(fgrid(.012),box(x-.002,.250,x+.002,.318,.0005).intersection(grl))[0])
for q in fogs:
    s_=LR(q.centroid.x); put(f'fog-{s_}__bezel','trim',frim(q,.03)); x0,z0,x1,z1=q.bounds; sg=1 if x0>0 else -1
    lens=box(min(sg*.475,sg*.606),.359,max(sg*.475,sg*.606),.395,.010); put(f'fog-{s_}__lens','lens',fclip(fgrid(.008),lens)[0]); put(f'fog-{s_}__inner','chrome',fclip(fgrid(.022),lens)[0]); put(f'fog-{s_}__bezel','trim',fclip(fclip(fgrid(.010),q)[0],lens)[1])
    for z in (.362,.373,.384,.395):
        slot=box(min(sg*.395,sg*.474),z,max(sg*.395,sg*.474),z+.003,.001)
        put(f'fog-{s_}__bezel','trim',fclip(fgrid(.005),slot)[0])
for sign in (-1,1):
    for depth,inset in [(-.004,0),(-.007,.003),(-.009,.006)]:
        lo,hi=sorted((sign*.26,sign*(.821-inset)))
        bar=box(lo,.463+inset,hi,.518-inset,.021-inset)
        put('bumper-front__moulding','trim',fclip(fgrid(depth),bar)[0])
def plate(x0,x1,z0,z1,y,front):
    n=[0,-1 if front else 1,0]; c=[(x0,z0),(x1,z0),(x1,z1),(x0,z1)]; u=[(0,0),(1,0),(1,1),(0,1)] if front else [(1,0),(0,0),(0,1),(1,1)]
    return quad([(a,y,b) for a,b in c],n,u)
yp=-HF.max()-.009; put('bumper-front__plate','plate',plate(-.26,.26,.36,.47,yp,True)); put('bumper-front__plate-holder','trim',quad([(-.265,yp+.003,.355),(.265,yp+.003,.355),(.265,yp+.003,.475),(-.265,yp+.003,.475)],[0,-1,0]))
put('trunk__plate','plate',plate(-.26,.26,PLATE_R[1]-.055,PLATE_R[1]+.055,PLATE_R[0]+.004,False))
# ---------- sedan rear bumper: plain face without the coupé's reflector step, black rubber strip in three pieces ----------
for k in(('bumper-rear__reflector','tail'),('bumper-rear__inner','lighttex')): del out[k]
RT=tree(np.concatenate(out[('bumper-rear__cover','paint')])); AX=np.array([0,1.52,0.])      # the cover as distance from an upright axis: one height field round both corners
def rhit(a,z):
    d=np.array([np.sin(a),np.cos(a),0.]); h=RT.ray_cast(Vector((AX+d*1.4+[0,0,z]).tolist()),Vector((-d).tolist()))[0]; return np.nan if h is None else float((np.array(h)-AX)@d)
def rpos(a,z,r): return np.stack([np.sin(a)*r,AX[1]+np.cos(a)*r,np.broadcast_to(z,np.shape(r))],-1)
Ab=np.radians(np.arange(-63,63.1,.5)); Zb=np.arange(.4520,.5961,.004); RR=np.array([[rhit(a,z) for z in Zb] for a in Ab]); aa,zb_=np.meshgrid(Ab,Zb,indexing='ij')
RR=smooth_fill(RR,~((np.abs(aa)<np.radians(58))&(zb_>.462)&(zb_<.574)))      # from the lip over the slot in one hollow up to the strip
band=lambda P,e:np.minimum.reduce([P[:,2]-.462-e,.574-e-P[:,2],(np.radians(58)-np.abs(np.arctan2(P[:,0],P[:,1]-AX[1])))*.8-e])
cov=refine(np.concatenate(out[('bumper-rear__cover','paint')]),.03,lambda P:(P[...,1].max(1)>2.05)&(P[...,2].max(1)>.45)&(P[...,2].min(1)<.59)); cov=cut(cov,lambda P:band(P,.004))[1]
new=surf(rpos(aa,zb_,RR)[::2,::2],np.array([0,1.,0])); new=cut(new,lambda P:band(P,0))[0]
out[('bumper-rear__cover','paint')]=[calm(calm(np.concatenate([cov,new]),.025,30.,only=lambda P:(band(P,-.035)>0)&(P[:,2]<.51),keep=False),.03,14.,only=lambda P:band(P,-.035)>0)]
# the strip lies over the coupé's groove and sinks with it towards the wheel; its front end is cut back at the bottom
HS=.0480; ztop=lambda y:np.interp(y,[1.70,1.95,2.15,2.34],[.6130,.6235,.6330,.6410])
def rface(a,w):
    """the face straight across the groove, w below the upper edge of the strip: point and outward normal"""
    z=float(ztop(AX[1]+np.cos(a)*rhit(a,.580))); r0,r1=rhit(a,z+.001),rhit(a,z-HS-.001); e=.012; q=[rpos(a+k,0.,rhit(a+k,.580)) for k in(-e,e)]; d=q[1]-q[0]
    return rpos(a,z-w,r0+(r1-r0)*w/HS),unit(np.array([-d[1],d[0],(r1-r0)/HS*np.hypot(*d[:2])])*np.sign(d[0]*np.cos(a)-d[1]*np.sin(a)))
cv=out[('bumper-rear__cover','paint')][0].reshape(-1,8); an=np.arctan2(cv[:,0],cv[:,1]-AX[1]); w=ztop(cv[:,1])-cv[:,2]
for i in np.flatnonzero((cv[:,1]>1.655)&(cv[:,1]<1.80)&(w>.002)&(w<.036)): p,n=rface(an[i],w[i]); k=float(ss(1.655,1.668,cv[i,1])); cv[i,:3]+=(p-cv[i,:3])*k; cv[i,3:6]=unit(cv[i,3:6]*(1-k)+n*k)      # the groove runs on in front of the strip
assert np.isfinite(cv).all(); RT=tree(cv.reshape(-1,3,8)); am=np.radians(np.linspace(-79,79,317)); xy=np.array([rpos(a,0.,rhit(a,.580)) for a in am]); sm=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]; sm-=sm[-1]/2
pr=[(0,-.0015),(.0002,.0015),(.0014,.0032),(.0045,.0040),(.0150,.0042),(.0330,.0042),(.0435,.0040),(.0466,.0032),(.0478,.0015),(HS,-.0015)]
end=np.interp(-np.array([1.718+.040*(w/HS)**1.6+.006*float(1-ss(0,.006,w)) for w,_ in pr]),-xy[158:,1],sm[158:]); t_=np.unique(np.r_[np.linspace(-1,1,161),.997,-.997,.994,-.994]); V=np.zeros((len(t_),len(pr),3))
for i,t in enumerate(t_):
    for j,(w,h) in enumerate(pr): p,n=rface(np.interp(t*end[j],sm,am),w); V[i,j]=p+n*(h if abs(t)<1 else -.0015)
assert np.isfinite(V).all(); put('bumper-rear__moulding','trim',surf(V,np.array([0,1.,0])))
for sg in(1,-1):      # joints between the three pieces
    a=[sg*float(np.interp(x,xy[158:290,0],am[158:290])) for x in(.5892,.5908)]; put('bumper-rear__moulding','gap',surf(np.array([[(lambda q:q[0]+q[1]*(h+.0004))(rface(b,w)) for w,h in pr[1:-1]] for b in a]),np.array([0,1.,0])))
# Support the contact shadow under the rub strip. Otherwise large triangles
# interpolate from behind the moulding onto the exposed face of the bumper.
cover=('bumper-rear__cover','paint')
below=out[cover][0]
bands=[]
for offset in (-.0015,.0003,.0025,.006):
    below,above=cut(below,lambda p:ztop(p[:,1])-HS-offset-p[:,2])
    bands.append(above)
front=bands.pop(0)      # the same in front of its slanted ends
def ahead(p): w=ztop(p[:,1])-p[:,2]; return 1.718+.040*np.clip(w/HS,0,1)**1.6+.006*(1-ss(0,.006,w))-p[:,1]
for offset in (-.0015,.0003,.0025,.006):
    front,behind=cut(front,lambda p:ahead(p)-offset); bands.append(behind)
out[cover]=bands+[front,below]
# The same on the sides, around the rubbing strips and the side lights.
def split_edges(T,mx,near):
    """halve the edges longer than mx whose middle is near(); both triangles at an edge do it, so no cracks as with refine()"""
    while True:
        P=T[...,:3]; Q=np.roll(P,-1,1); L=np.linalg.norm(P-Q,axis=2)*near((P+Q)/2); m=L.max(1)>mx
        if not m.any(): return T
        t=T[m]; i=L[m].argmax(1); r=np.arange(len(t)); a,b,c=t[r,i],t[r,(i+1)%3],t[r,(i+2)%3]; h=(a+b)/2; T=np.concatenate([T[~m],np.stack([a,h,c],1),np.stack([h,b,c],1)])
for sg in(1,-1):
    for n in('fender-f','door-f','door-r'):
        key=(n+LR(sg)+'__panel','paint'); skin=np.concatenate(out[key]); strips=out[n+LR(sg)+'__strip','trim']; tr=tree(skin)
        for T in strips:
            if n=='fender-f' and T[...,2].mean()>.59:      # the surround of the side light is flat and the wing is not: half of it was under the paint
                for v in T.reshape(-1,8): v[0]=tr.ray_cast(Vector((sg*1.3,v[1],v[2])),Vector((-sg,0,0)))[0].x+sg*.0007
            f=sdf(shapely.convex_hull(shapely.MultiPoint(T[...,1:3].reshape(-1,2)))); y0,y1=T[...,1].min(),T[...,1].max(); bands=[]
            skin=split_edges(skin,.012,lambda M:(f(M[...,1:])>-.02)&((n=='fender-f')|(np.minimum(M[...,1]-y0,y1-M[...,1])<.025)))      # the doors only need it at the ends of the strip
            for offset in(-.0015,.0003,.0025,.006,.014): near,skin=cut(skin,lambda P:f(P[:,1:])+offset); bands.append(near)
            skin=np.concatenate(bands+[skin])
        out[key]=[skin]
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
MC,MW,MH,NV=(.884,-.412,.988),.101,.062,64
_t=np.linspace(-np.pi,np.pi,NV,endpoint=False); _p=lambda w,e:np.sign(w)*np.abs(w)**(2/e); _ca,_cz=_p(np.cos(_t),3.9),_p(np.sin(_t),3.9)
def mring(inset,f,k=1.):
    """outline of the opening, inset by a distance and scaled by k, pushed f*depth forward (f<=0: metres to the rear)"""
    a=_ca*(MW-inset)/MW*k; z=_cz*(MH-inset)*k; z=z*(1-.075*a); D=.101-.023*a-.005*a*a      # tip is a little lower and shallower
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
XB=lambda y,z:GX(y,z)+.0065
_c=C+BT*.0088-NT*.001; _c=_c[_c[:,1]<-.2]; _c=_c[np.argsort(_c[:,1])]; stop=lambda y:np.array([np.interp(y,_c[:,1],_c[:,k]) for k in(0,2)])      # inner edge of the bright strip along the A-pillar
cols=[]
for y in np.linspace(-.633,-.399,28):
    xt,top=stop(y); zc=.922+.007*float(ss(-.637,-.585,y)); zf=zc+min(.027,(top-zc)*.8); xb=float(XB(y,zf)); xo=xb+(.7985-xb)*float(ss(-.637,-.600,y)); q=np.linspace(0,np.pi/2,9)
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

# Raise the lower shut line and give the sill its taper. Apply the same
# continuous deformation on both sides of each gap, with inverse-transpose normals.
for (node,_),parts in out.items():
    if not node.startswith(('door-','sill','quarter-','fender-f')): continue
    for part in parts:
        x,y,z=part[...,:3].transpose(2,0,1)
        fade=ss(-1.045,-1.00,y)*(1-ss(1.005,1.065,y))
        rise=fade*(.022+.018*ss(-.7,.8,y))
        u=np.clip((z-.158)/.16,0,1)
        v=np.clip((z-.318)/.22,0,1)
        ridge=.010*fade*np.exp(-((z-.23)/.022)**2)
        part[...,5]-=part[...,3]*np.sign(x)*ridge*(-2*(z-.23)/.022**2)
        part[...,5]/=1+rise*6*(u*(1-u)/.16-v*(1-v)/.22)
        part[...,3:6]=unit(part[...,3:6])
        x+=np.sign(x)*ridge
        z+=rise*(ss(.158,.318,z)-ss(.318,.538,z))

import sedan_details
sedan_details.exterior(out,put,tree,yp,PLATE_R[0]+.004,PLATE_R[1],(u0,u1))
sedan_details.lamps(out,put)
sedan_details.cabin(put,(u0,u1))

# ---------- build ----------
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
M={}
def mat(n,col,metal=0,rough=.5,alpha=1,tex=None,nor=None):
    m=bpy.data.materials.new(n); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Metallic'].default_value=metal; b.inputs['Roughness'].default_value=rough; b.inputs['Alpha'].default_value=alpha
    def im(f):
        i=bpy.data.images.load(TEX+f); s=1024 if f=='instruments.png' else 512
        if max(i.size)>s: r=s/max(i.size); i.scale(max(1,int(i.size[0]*r)),max(1,int(i.size[1]*r)))
        i.pack(); t=nt.nodes.new('ShaderNodeTexImage'); t.image=i; return t
    if tex: t=im(tex); nt.links.new(t.outputs[0],b.inputs['Base Color'])
    if nor: t=im(nor); t.image.colorspace_settings.name='Non-Color'; nm=nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0],nm.inputs[1]); nt.links.new(nm.outputs[0],b.inputs['Normal'])
    if alpha<1: m.surface_render_method='BLENDED'
    m.use_backface_culling=False; M[n]=m
mat('paint',(.012,.012,.014),.25,.22); mat('gap',(.006,.006,.007),0,.9); mat('glass',(.03,.04,.045),0,.05,.42); mat('trim',(.012,.012,.013),0,.55)
mat('mirror',(.6,.65,.7),1,.05); mat('chrome',(.75,.76,.78),1,.15); mat('lens',(.15,.17,.19),0,.05,.13); mat('amber',(.78,.155,.003),0,.15,.54); mat('tail',(.48,.006,.003),0,.12,.38); mat('tailamber',(.85,.18,.004),0,.12,.46); mat('tailclear',(.6,.62,.56),0,.08,.24); mat('tailred',(.30,.006,.006),.1,.35)
mat('lighttex',(1,1,1),.2,.35,tex='Car_BMW_E46328i_1999_Light_D.png'); mat('plate',(.75,.75,.73),0,.5); mat('badge',(1,1,1),.3,.3,tex='Car_BMW_E46328i_1999_Badge_D.png')
mat('trim-matte',(.010,.010,.011),0,.75); mat('interior',(.05,.05,.055),0,.8,tex='Car_BMW_E46328i_1999_Interior_D.png'); mat('tyre',(.022,.022,.023),0,.88); mat('steelbolt',(.22,.21,.20),.8,.45); mat('rim',(.42,.43,.45),.75,.42)
sedan_details.materials(mat,TEX)
nodes={}
for (n,m),L in out.items(): nodes.setdefault(n,[]).append((m,np.concatenate(L)))
tot=0; man={}
for n,L in sorted(nodes.items()):
    T=np.concatenate([t for _,t in L]); mi=np.concatenate([np.full(len(t),i) for i,(_,t) in enumerate(L)])
    fn_=np.cross(T[:,1,:3]-T[:,0,:3],T[:,2,:3]-T[:,0,:3]); fl_=(fn_*T[:,:,3:6].sum(1)).sum(1)<0; T[fl_]=T[fl_][:,::-1]
    a=np.linalg.norm(np.cross(T[:,1,:3]-T[:,0,:3],T[:,2,:3]-T[:,0,:3]),axis=1)>1e-9; T,mi=T[a],mi[a]
    V=T.reshape(-1,8); key=np.round(V[:,:3],5); U,ix,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); F=inv.reshape(-1,3)
    ok=(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2]); F,mi=F[ok],mi[ok]; C=V.reshape(-1,3,8)[ok]; _,k_=np.unique(np.sort(F,1),axis=0,return_index=True); k_.sort(); F,mi,C=F[k_],mi[k_],C[k_].reshape(-1,8)      # no face twice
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
DST=lambda d:(OUT+'/') if OUT else ROOT+d
bpy.ops.wm.save_as_mainfile(filepath=DST('tools/')+'body.blend')
bpy.ops.export_scene.gltf(filepath=DST('assets/')+'body.glb',export_format='GLB',export_image_format='JPEG',export_jpeg_quality=80)
json.dump({'zones':{z:{'nodes':[n for n,_ in l]} for z,l in man.items()}},open(DST('assets/')+'body_manifest.json','w'))
