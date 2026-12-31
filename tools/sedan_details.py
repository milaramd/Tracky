"""Small fittings and interior for body.py. Metres, +X left, +Y rear, +Z up."""
from functools import cache
from math import cos, sin, pi
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Each surface is emitted into its actual service part. Local axes allow the
# same mouldings, switchgear and stitches on tilted or handed surfaces.
X, Y, Z = np.eye(3)
IDENT = np.eye(3)


def tilt(a):
    return np.array([X, Y*cos(a)+Z*sin(a), Z*cos(a)-Y*sin(a)])


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def angles(n):
    return np.linspace(0, 2*pi, n+1)


def rounded(w, h, r, steps=3):
    r = min(w/2, h/2, r)
    corners = []
    for i, (sx, sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        a = np.linspace(i*pi/2, (i+1)*pi/2, steps+1)
        corners.extend(zip(sx*(w/2-r)+r*np.cos(a), sy*(h/2-r)+r*np.sin(a)))
    return np.array(corners+[corners[0]])


class Part:
    def __init__(self, put, name, centre=(0,0,0), axes=IDENT):
        self.put, self.name = put, name
        self.c, self.axes = np.array(centre), np.array(axes)

    def at(self, centre, axes=IDENT):
        return Part(self.put, self.name, self.c+centre@self.axes, axes@self.axes)

    def sheet(self, mat, p, uv=None, normal=None):
        p = np.array(p) @ self.axes + self.c
        if normal is None:
            v, u = np.gradient(p, axis=(0,1))
            for axis, d in enumerate((v,u)):
                if np.allclose(p.take(0,axis),p.take(-1,axis)):
                    both = d.take(0,axis)+d.take(-1,axis)
                    if axis: d[:,0] = d[:,-1] = both
                    else: d[0] = d[-1] = both
            n = unit(np.cross(u,v)) * np.sign(np.linalg.det(self.axes))
            for i,j in ((0,1),(-1,-2)):
                mask = np.linalg.norm(n[i],axis=-1)<.01
                n[i,mask] = n[j,mask]
        else:
            n = np.broadcast_to(np.array(normal)@self.axes, p.shape)
        if uv is None:
            uv = p[...,:2]*[1.1,1.3]+p[...,2:]*[.14,1.9]
            if mat in ('cloth','walnut'):
                # Use the dominant plane for each cushion, door insert or trim piece.
                span=np.ptp(p,axis=(0,1))
                uv=np.delete(p,np.argmin(span),axis=2)*([1,4] if mat=='walnut' else [2.4,2.4])
        g = np.concatenate((p,n,uv),axis=-1)
        a,b,c,d = g[:-1,:-1],g[:-1,1:],g[1:,1:],g[1:,:-1]
        self.put(self.name, mat, np.stack((a,b,c,a,c,d),axis=-2).reshape(-1,3,8))

    def solid(self, mat, rings):
        # Split the flat end caps from the curved sides to retain sharp tangents.
        p = np.array(rings)
        self.sheet(mat,p)
        for end,sign in ((p[0],-1),(p[-1],1)):
            mid = end[:-1].mean(0)
            n = np.cross(end[:-1]-mid, end[1:]-mid).sum(0)
            if np.linalg.norm(n)>1e-11:
                self.sheet(mat,[end,np.broadcast_to(mid,end.shape)],normal=sign*unit(n))

    def block(self, mat, centre, size, r=.003, bevel=0, steps=2):
        """Rounded rectangle in XZ, extruded along Y with a rolled face."""
        w,d,h = size
        b = min(bevel,.48*d,.48*w,.48*h,r*.95)
        sections = [(-d/2,0),(d/2,0)]
        if b:
            sections = [(-d/2,b),(-d/2+b,0),(d/2-b,0),(d/2-.28*b,.28*b),(d/2,b)]
        rings = []
        for y,off in sections:
            x,z = rounded(w-2*off,h-2*off,r-off,steps).T
            rings.append(np.stack([x,np.full_like(x,y),-z],1)+centre)
        self.solid(mat,rings)

    def spindle(self, mat, profile, n=24):
        # Profile pairs (height, radius), rotating about local Z.
        a = angles(n)
        self.solid(mat,[np.stack([r*np.cos(a),r*np.sin(a),np.full_like(a,z)],1)
                        for z,r in profile])

    def tube(self, mat, path, r, n=7, axis=None):
        p = np.asarray(path)
        v = unit(np.gradient(p,axis=0))
        if np.allclose(p[0],p[-1]): v[0] = v[-1] = unit(v[0]+v[-1])
        if axis is None: axis=IDENT[np.argmin(np.max(np.abs(v),axis=0))]
        u = unit(np.cross(v,axis))
        a = angles(n)[:,None]
        self.sheet(mat,p[:,None,:]+np.broadcast_to(r,(len(p),))[:,None,None]*(
            u[:,None,:]*np.cos(a)+np.cross(v,u)[:,None,:]*np.sin(a)))

    def face(self, mat, centre, width, height, region=(0,0,1,1)):
        x0,y0,x1,y1=region
        uv=[[[x0,1-y1],[x1,1-y1]],[[x0,1-y0],[x1,1-y0]]]
        self.sheet(mat,[[centre+X*x*width+Z*z*height for x in (.5,-.5)]
                        for z in (-.5,.5)],uv,normal=Y)


def textiles(folder):
    # Tileable weave with a diagonal two-tone centre insert and flecked yarn.
    rng=np.random.default_rng(46)
    j,i=np.indices((256,256))
    lum=58+8*np.sin(i*pi/2)*np.cos(j*pi/2)+rng.normal(0,6,i.shape)
    lum+=np.where(((i+j)%24<4)&((i-j)%16<8),19,0)
    lum-=np.where((i-j)%32<4,12,0)
    Image.fromarray((lum[:,:,None]*[.94,.98,1.04]).clip(0,255).astype('uint8')).save(folder/'cloth.png')
    j,i=np.indices((128,512))
    wave=j+.9*np.sin(i*pi/128)+3*np.sin(i*pi/256+j*.17)
    grain=1+.22*np.sin(wave*.8)+.08*np.cos(wave*2.7)+rng.normal(0,.075,i.shape)
    Image.fromarray((grain[:,:,None]*[50,31,24]).astype('uint8')).save(folder/'wood.png')


def instruments(folder):
    # One atlas for the four metric dials, displays and small controls.
    img=Image.new('RGB',(1024,1024),(17,19,21))
    d=ImageDraw.Draw(img)
    ivory=(238,239,222)
    amber=(255,143,58)
    # Pillow's built-in font lacks the fraction, multiplication sign and HVAC icons.
    @cache
    def font(size):
        return ImageFont.truetype('DejaVuSans.ttf',size)
    def label(x,y,s,size=18,col=ivory):
        face=font(size)
        for char in s:
            if not char.isascii() and bytes(face.getmask(char))==bytes(face.getmask('\uffff')):
                raise ValueError(f'Missing instrument glyph U+{ord(char):04X}')
        d.text((x,y),s,font=face,anchor='mm',fill=col)
    for x,y,r,labels in [(114,204,91,['0','½','1']), (365,170,155,range(0,261,20)),
                         (685,170,155,range(8)), (930,204,85,['C','','H'])]:
        big=r>100
        span=2.22 if big else 1.16
        d.ellipse((x-r,y-r,x+r,y+r),fill=(22,24,27),outline=(100,104,108),width=4)
        def pt(a,t):return (x+r*t*sin(a),y-r*t*cos(a))
        for k,a in enumerate(np.linspace(-span,span,5*(len(labels)-1)+1)):
            tint=(232,77,43) if (x==685 and k>=32) or (x==930 and k>8) else ivory
            d.line([pt(a,.96),pt(a,.81 if k%5==0 else .89)],tint,4 if k%5==0 else 2)
            if k%5==0:label(*pt(a,.69),str(labels[k//5]),21 if x==685 else 17)
        if x==365:label(x,y+47,'km/h',15)
        if x==685:label(x+7,y+47,'1/min × 1000',15)
        d.line([pt(-span,-.10),pt(-span,.88)],(243,96,55),6)
        d.ellipse((x-13,y-13,x+13,y+13),fill='#393a3b',outline='#8a8b8b')
    label(520,319,'0.0    +18.0°C',20,amber)
    label(512,391,'BMW  BUSINESS  CD',23)
    label(512,455,'FM    1       STEREO',38,amber)
    label(512,539,'AUTO      21.0°C     ◀  ▪ ▪ ▪  ▶',34,amber)
    for i,t in enumerate(('1','2','3','4','5','6','FM','AM','MODE','RDS','TP','SCAN',
                          'AUTO','+','−','MAX','A/C','REST','▲','DSC','▣','▲','▼','●')):
        label(84+170*(i%6),620+64*(i//6),t,26)
    label(512,920,'AIRBAG',29,(126,126,126))
    for i,t in enumerate('R135'):
        label(36+58*i,884,t,32)
        d.line((36+58*i,904,36+58*i,934 if i==0 else 968),ivory,4)
        if i in (1,2):label(36+58*i,989,str(i*2),32)
    d.line((36,934,210,934),ivory,4)
    img.save(folder/'instruments.png')


def materials(mat, directory):
    folder=Path(directory)
    optics(folder)
    for kind in ('beam','turn','cells','prism'):
        mat(kind,(1,1,1),.23,.27,tex=kind+'.png')
    textiles(folder)
    instruments(folder)
    mat('cloth', (1,1,1),0,.97,tex='cloth.png')
    mat('walnut', (1,1,1),0,.23,tex='wood.png')
    mat('instruments', (1,1,1),0,.52,tex='instruments.png')
    mat('bolster',(.025,.027,.031),0,.94)
    mat('thread',(.11,.12,.13),0,.9)
    mat('vinyl',(.021,.023,.027),0,.66)
    mat('switch',(.036,.038,.042),0,.5)
    mat('alloy',(.33,.35,.37),.68,.34)


# A wheel or control faces the driver along local Y.
FACING=np.array([X,-Z,Y])
UP=np.array([X,Z,-Y])


def roundel(p,badge_uv,radius,height):
    a=angles(40)
    uv=np.stack([-np.cos(a),-np.sin(a)],1)
    u0,u1=badge_uv
    p.sheet('badge', [np.c_[uv[:,0]*r,-uv[:,1]*r,np.full_like(a,height)] for r in (radius,0)],
            np.array([(u0+u1)/2+uv[:,::-1]*(u1-u0)*k for k in (.474,0)]),Z)


def wheel(put,badge_uv):
    w=Part(put,'steering-wheel__wheel',(.346,-.206,.834),tilt(.355))
    a=angles(88)
    ring=np.stack([.178*np.cos(a),np.zeros_like(a),.178*np.sin(a)],1)
    w.tube('trim',ring,.018+.003*np.cos(a)**8,12,Y)
    w.tube('vinyl',ring*.90+Y*.006,.0014,6,Y)
    # Padded triangular centre. Loft a continuous edge around the horn pad.
    for side in (-1,1):
        p=w.at((0,0,0),[side*X,Y,Z])
        p.tube('trim',[(.058,-.014,.002),(.112,0,.015),(.15,0,.022),(.178,0,.017)],
               [.046,.031,.023,.018],12,Y)
        p.tube('gap',[(.077,.036,.055),(.091,.034,.032),(.101,.024,.002),
                      (.089,.025,-.015)],.0018)
    w.tube('trim',[(0,0,-.175),(0,0,-.136),(0,-.005,-.084),(0,-.022,-.025)],
           [.022,.023,.033,.049],14,Y)
    p=w.at((0,0,-.008),FACING)
    for mat,h,r in [('gap',.015,1.05),('trim',.022,1)]:
        a=angles(48)
        x=.089*np.cos(a)+.012*np.sin(2*a)
        z=.082*np.sin(a)+.012*np.cos(2*a)
        p.solid(mat,[np.stack([x*k*r,-z*k*r,np.full_like(a,h+d)],1)
                     for d,k in [(-.03,.86),(0,1),(.012,.98),(.018,.85),(.021,.4)]])
    p.spindle('trim',[(.041,.026),(.045,.025)],36)
    p.spindle('alloy',[(.045,.023),(.046,.022)],36)
    roundel(p,badge_uv,.021,.047)
    w.face('instruments',(0,.042,-.051),.043,.010,(.37,.878,.63,.918))
    p.spindle('trim-matte',[(-.245,.056),(-.13,.061),(-.075,.050),(-.04,.046),(-.01,.061)])
    for side in (-1,1):
        stalk=Part(put,'steering-wheel__stalks',w.c,w.axes).at((0,0,0),[side*X,Y,Z])
        stalk.tube('trim',[(.045,-.126,0),(.085,-.125,.016),(.148,-.10,.032)],.009)
        stalk.tube('switch',[(.133,-.106,.029),(.165,-.094,.035),(.197,-.086,.037)],
                   [.012,.017,.015],10)


def padding(part, mat, sections, resolution=24):
    """Upholstery loft. Sections give height, centre, width and depth."""
    a=angles(resolution)
    def soft(x): return np.sign(x)*np.abs(x)**.55
    u,v=soft(np.cos(a)),soft(np.sin(a))
    part.solid(mat,[np.stack([x+w*u/2,y+d*v/2,np.full_like(a,z)],1)
                    for z,x,y,w,d in sections])


def seats(put):
    for side,hand in [(1,'l'),(-1,'r')]:
        p=Part(put,'seats__front-'+hand,(.356*side,0,0),[side*X,Y,Z])
        for x in (-.185,.185):
            p.block('trim',(x,.121,.318),(.044,.54,.061),.01,.006)
            p.block('steelbolt',(x,.123,.350),(.032,.484,.018))
        p.block('vinyl',(0,.115,.384),(.486,.465,.081),.028,.012)
        padding(p,'bolster',[(.379,0,.112,.44,.416),(.408,0,.091,.501,.488),
                (.458,0,.08,.512,.519),(.482,0,.08,.495,.506),(.498,0,.067,.386,.455)])
        padding(p,'cloth',[(.451,0,.067,.354,.482),(.482,0,.068,.356,.48),
                (.502,0,.069,.338,.459),(.509,0,.079,.30,.42),(.512,0,.075,.22,.35)])
        back=p.at((0,.318,.43),tilt(-.259))
        padding(back,'bolster',[(.012,0,0,.388,.10),(.085,0,0,.472,.142),
                (.221,0,.009,.489,.145),(.39,0,.021,.481,.132),(.524,0,.035,.444,.12),
                (.59,0,.036,.38,.107),(.603,0,.036,.312,.084),(.605,0,.036,.256,.068)])
        padding(back,'cloth',[(.048,0,-.045,.339,.084),(.117,0,-.053,.358,.105),
                (.189,0,-.048,.362,.109),(.295,0,-.031,.355,.101),(.433,0,-.024,.34,.074),
                (.516,0,-.017,.317,.055),(.551,0,-.011,.293,.041)])
        for sign in (-1,1):
            q=p.at((sign*.2,0,0))
            padding(q,'bolster',[(.418,0,.08,.103,.482),(.472,0,.084,.114,.506),
                    (.52,0,.084,.094,.468),(.542,0,.108,.073,.40),(.548,0,.118,.043,.31)],18)
            b=back.at((sign*.19,0,0))
            padding(b,'bolster',[(.043,0,-.04,.105,.15),(.114,0,-.058,.123,.195),
                    (.245,0,-.045,.119,.201),(.352,0,-.026,.117,.164),
                    (.464,0,.005,.112,.127),(.551,-sign*.017,.028,.074,.097),
                    (.582,-sign*.034,.03,.042,.058)],18)
            b.tube('thread',[(0,-.155,.109),(0,-.145,.24),(0,-.108,.352),
                             (0,-.058,.464),(-sign*.017,-.021,.551)],.00125)
            q.tube('thread',[(0,-.136,.518),(0,-.06,.544),(0,.12,.548),(0,.274,.543)],.0012)
            back.tube('alloy',[(sign*.073,.034,.59),(sign*.073,.034,.69)],.0064,10)
            back.at((sign*.073,.034,.602)).spindle('trim',[(0,.017),(.007,.015)],12)
        for y in (-.085,.211):
            p.tube('bolster',[(-.147,y,.506),(0,y,.512),(.147,y,.506)],.002)
        padding(back,'bolster',[(.648,0,.022,.195,.096),(.663,0,.018,.235,.127),
                (.71,0,.017,.25,.139),(.784,0,.019,.245,.129),
                (.815,0,.023,.215,.106),(.823,0,.024,.16,.078)])
        # Manual adjusters on the outside of the seat.
        p.block('trim',(.245,.102,.401),(.03,.46,.085),.012,.006)
        p.block('switch',(.262,-.008,.41),(.017,.168,.034),.008,.004)
        p.at((.257,.246,.421),[Y,Z,X]).spindle('switch',[(0,.042),(.019,.04),(.023,.036)],20)
        belt=Part(put,'seatbelts__front-'+hand,(0,0,0),p.axes)
        belt.block('trim',(.11,.276,.491),(.044,.049,.097),.01,.006)
        belt.block('tailred',(.11,.275,.541),(.035,.035,.008))
        belt.tube('trim',[(.702,.375,.595),(.702,.375,.96),(.703,.375,1.03)],(.019,.019,.010))      # ends inside the trim of the pillar
        belt.block('switch',(.657,.373,1.084),(.036,.088,.07),.01,.007)
        belt.sheet('trim-matte',[[[x,y-.025,z],[x,y+.025,z]] for x,y,z in
                    [(.655,.37,1.09),(.665,.363,.906),(.684,.319,.65),(.677,.289,.318)]])
    # The rear floor steps up over the fuel tank and suspension rails.
    bench=Part(put,'seats__rear',(0,0,.039))
    padding(bench,'bolster',[(.269,0,.975,1.226,.466),(.385,0,.949,1.22,.526),
            (.451,0,.943,1.22,.53),(.495,0,.954,1.22,.48),(.505,0,.953,1.17,.423)],40)
    rb=bench.at((0,1.15,.399),tilt(-.38))
    padding(rb,'bolster',[(0,0,0,1.22,.155),(.18,0,0,1.22,.187),
            (.425,0,0,1.26,.152),(.57,0,0,1.166,.134),(.59,0,0,1.106,.084)],40)
    padding(bench,'cloth',[(.488,0,.935,.344,.436),(.509,0,.935,.327,.402),
                           (.512,0,.935,.29,.35)])
    for sign in (-1,1):
        x=.39*sign
        bench.block('trim',(sign*.169,1.032,.51),(.033,.048,.045),.009,.006)
        bench.block('tailred',(sign*.169,1.034,.533),(.024,.033,.006))
        padding(bench,'cloth',[(.451,x,.93,.417,.44),(.507,x,.93,.394,.429),(.515,x,.93,.358,.369)])
        padding(rb,'cloth',[(.056,x,-.065,.421,.08),(.221,x,-.062,.415,.114),
                (.434,x,-.058,.397,.088),(.513,x,-.049,.366,.071)])
        for dx in (-.066,.066):
            rb.tube('alloy',[(x+dx,0,.56),(x+dx,0,.635)],.006)
        padding(rb,'bolster',[(.605,x,-.04,.211,.105),(.654,x,-.049,.246,.149),
                (.725,x,-.042,.231,.137),(.746,x,-.042,.181,.094)])
    rb.block('bolster',(0,-.085,.276),(.27,.044,.433),.026,.014)
    bench.block('vinyl',(0,1.57,.949),(1.188,.455,.049),.023,.014)


def vent(part, x, y, z, width):
    p=part.at((x,y,z),tilt(.20))
    p.block('trim',(0,0,0),(width,.033,.081),.009,.004)
    p.block('gap',(0,.017,0),(width-.011,.004,.067),.005)
    for i in range(-2,3):
        p.block('switch',(0,.021,i*.012),(width-.018,.012,.004),.001,steps=1)
    p.block('vinyl',(0,.029,0),(.032,.012,.011))
    p.block('alloy',(0,.035,0),(.022,.002,.003))


def dashboard(put):
    dash=Part(put,'dash__panel')
    # Sweep the dash cross-section around the windscreen and side demisters.
    profile=[(-.735,.555),(-.49,.545),(-.453,.566),(-.431,.616),
             (-.42,.695),(-.431,.766),(-.45,.827),(-.47,.875),
             (-.494,.896),(-.543,.906),(-.636,.913),(-.764,.908),
             (-.839,.884),(-.843,.845),(-.735,.555)]
    dash.solid('vinyl',[[[x,y+.105*(abs(x)/.744)**3*max(0,(-y-.47)/.37),
                            z-.015*(abs(x)/.744)**3] for y,z in profile]
                        for x in np.linspace(-.746,.746,21)])
    dash.block('trim',(-.436,-.42,.645),(.526,.037,.164),.03,.01)
    dash.block('vinyl',(-.436,-.401,.644),(.516,.018,.154),.026,.006)
    dash.block('trim',(-.442,-.388,.687),(.116,.018,.027),.009,.004)
    dash.block('alloy',(-.442,-.379,.693),(.081,.005,.006))
    dash.block('vinyl',(.433,-.424,.629),(.552,.046,.16),.026,.011)
    for x,w in [(-.425,.535),(0,.316),(.425,.535)]:
        dash.block('walnut',(x,-.418,.761),(w,.056,.055),.007,.005)
        dash.block('alloy',(x,-.39,.735),(w,.002,.002),.0008,steps=1)
    for sign in (-1,1):
        vent(dash,sign*.614,-.439,.838,.155)
        vent(dash,sign*.075,-.421,.839,.142)
    dash.block('trim',(0,-.407,.84),(.018,.04,.076))
    dash.block('switch',(0,-.383,.84),(.011,.01,.038))
    dash.block('trim',(.605,-.395,.718),(.16,.041,.086),.012,.006)
    dial=dash.at((.625,-.377,.719),FACING)
    dial.spindle('switch',[(0,.031),(.016,.03),(.019,.026)])
    dial.block('trim',(0,0,.025),(.013,.05,.024))
    for x in (.553,.578):
        dash.block('switch',(x,-.37,.717),(.021,.017,.034))
    # Curved hood above the instruments, with a recessed dial face.
    cluster=Part(put,'cluster__gauges',(.346,-.388,.886))
    a=np.linspace(0,pi,39)
    hood=[]
    for y,h,w in [(-.302,.041,.162),(-.219,.124,.197),(-.09,.165,.211),
                  (.011,.167,.211),(.028,.16,.209),(.03,.144,.193),(-.016,.138,.187)]:
        hood.append(np.stack([w*np.cos(a),np.full_like(a,y),h*np.sin(a)-.024],1))
    cluster.sheet('vinyl',hood)
    cluster.block('trim',(0,-.034,.009),(.384,.076,.149),.056,.012,6)
    cluster.face('instruments',(0,.005,.012),.351,.121,(0,0,1,.344))
    cluster.block('trim',(0,.018,-.054),(.376,.052,.016),.007,.004)
    for x in (-.131,.131):
        cluster.tube('switch',[(x,.001,-.034),(x,.048,-.034)],.0045)
    radio=Part(put,'radio__face',(0,-.376,.677))
    radio.block('trim',(0,-.032,-.023),(.311,.122,.188),.013,.008)
    radio.face('instruments',(0,.030,.037),.15,.018,(.15,.348,.85,.412))
    radio.block('gap',(0,.03,.021),(.186,.006,.008))
    radio.face('instruments',(0,.031,.003),.151,.025,(.14,.41,.86,.48))
    radio.face('instruments',(0,.031,-.066),.166,.026,(.1,.489,.9,.56))
    for i in range(18):
        x=(2.5-i%6)*.035
        z=[-.024,-.045,-.091][i//6]
        radio.block('switch',(x,.032,z),(.032,.012,.018),.003,.002)
        u,v=i%6*170,620+(i//6)*64
        radio.face('instruments',(x,.039,z),.029,.014,(u/1024,(v-31)/1024,(u+168)/1024,(v+31)/1024))
    for sign in (-1,1):
        radio.at((sign*.123,.026,.004),FACING).spindle('switch',[(0,.019),(.017,.019),(.02,.016)])
        for z in (-.05,-.076):
            radio.block('switch',(sign*.12,.031,z),(.026,.013,.019))
    for i,x in enumerate((.253,.376,.498)):
        pedal=Part(put,('pedals__accelerator','pedals__brake','pedals__clutch')[i])
        pedal.tube('trim',[(x,-.716,.586),(x,-.642,.436),(x,-.614,.394)],.012)
        q=pedal.at((x,-.614,.400),tilt(.45))
        q.block('trim',(0,0,0),(.053 if not i else .073,.018,.133 if not i else .08),.007)
        for dx in np.arange(-.02,.024,.01):
            q.block('switch',(dx,.01,0),(.004,.004,.11 if not i else .06),.001,steps=1)


def carpet(put):
    floor=Part(put,'console__floor-trim')
    floor.block('trim-matte',(0,.16,.241),(1.471,1.92,.044),.015)
    floor.block('trim-matte',(0,-.787,.53),(1.483,.111,.571),.02)
    floor.block('trim-matte',(0,-.66,.814),(1.49,.405,.16),.046,.029)
    # Follow the sloping firewall, gearbox hump and rear seat riser of floor__pan.
    floor.sheet('trim-matte',[[[x,y,z] for x in (-.726,.726)] for y,z in
                 [(-.749,.575),(-.703,.472),(-.59,.292),(-.551,.261)]])
    floor.sheet('trim-matte',[[[x,y,z] for x in (-.719,.719)] for y,z in
                 [(.595,.256),(.622,.274),(.651,.437),(.675,.452),(.923,.459)]])
    tunnel=[]
    for y,w,h in [(-.76,.216,.59),(-.595,.196,.521),(-.46,.182,.496),
                  (-.26,.185,.479),(-.145,.162,.476),(.1,.157,.469),
                  (.446,.150,.46),(.685,.142,.451),(.775,.137,.45)]:
        tunnel.append([(-w,y,.252),(-w+.004,y,h-.051),(-w+.013,y,h-.013),
                       (-w+.028,y,h),(w-.028,y,h),(w-.013,y,h-.013),
                       (w-.004,y,h-.051),(w,y,.252)])
    floor.sheet('trim-matte',tunnel)
    for sign in (-1,1):
        p=floor.at((0,0,0),[sign*X,Y,Z])
        p.block('trim-matte',(.735,-.60,.55),(.072,.35,.644),.019)
        p.block('trim-matte',(.737,.058,.309),(.133,1.726,.122),.015,.009)
        p.block('alloy',(.778,-.208,.372),(.045,.682,.004),.001)
        p.block('vinyl',(.389,-.40,.267),(.468,.611,.013),.006,.003)
        p.block('trim',(.389,-.40,.274),(.452,.593,.009),.004,.003)
        p.block('vinyl',(.389,.57,.267),(.467,.295,.012),.005)
        p.block('trim',(.576,1.128,.542),(.075,.346,.722),.041,.033)
    floor.block('trim',(0,1.353,.539),(1.22,.154,.565),.03)


def tunnel(put):
    p=Part(put,'console__centre')
    p.block('vinyl',(0,.061,.377),(.214,1.012,.21),.033,.022)
    p.block('vinyl',(0,-.372,.479),(.293,.178,.187),.025,.016)
    p.block('gap',(0,-.278,.526),(.236,.034,.064),.009)
    p.block('switch',(0,-.258,.504),(.226,.009,.014))
    p.block('walnut',(0,-.089,.48),(.257,.378,.035),.029,.009)
    # The fourth row of the atlas labels the switch strip ahead of the shifter.
    switches=p.at((0,-.235,.498),UP)
    switches.block('trim',(0,0,0),(.222,.008,.031),.005)
    for i in range(6):
        x=(2.5-i)*.035
        switches.block('switch',(x,.005,0),(.032,.006,.02),.003,.002)
        switches.face('instruments',(x,.0084,0),.029,.014,
                      (i*170/1024,781/1024,(i*170+168)/1024,843/1024))
    p.block('trim',(0,-.095,.498),(.168,.204,.014),.018,.006)
    p.block('alloy',(0,-.095,.506),(.147,.184,.005),.015)
    for sign in (-1,1):
        for y in (-.123,-.071):
            p.block('trim',(sign*.101,y,.5),(.032,.049,.015))
            p.block('switch',(sign*.101,y,.508),(.026,.039,.012))
            p.block('alloy',(sign*.101,y+.009,.515),(.012,.002,.001))
    sh=Part(put,'shifter__boot',(0,-.095,.505))
    a=angles(36)
    folds=1+.13*np.cos(6*a)+.06*np.sin(9*a)
    rings=[]
    for z,r in [(0,.082),(.012,.079),(.022,.058),(.03,.065),(.042,.046),
                (.052,.041),(.063,.043),(.073,.026),(.095,.016)]:
        k=r*(1+(folds-1)*sin(pi*z/.095))*(1+.15*np.sin(2*a)**2*(1-z/.095))
        rings.append(np.stack([.87*k*np.cos(a),1.09*k*np.sin(a)+z*.22,np.full_like(a,z)],1))
    sh.solid('trim',rings)
    knob=Part(put,'shifter__knob',(0,-.073,.596))
    knob.spindle('vinyl',[(0,.017),(.016,.017),(.037,.028),(.052,.031),(.064,.029),(.071,.021)])
    knob.at((0,0,.071),UP).face('instruments',(0,.001,0),.035,.029,(.005,.838,.232,.999))
    hand=Part(put,'handbrake__lever')
    hand.tube('trim',[(.06,.342,.465),(.066,.204,.507),(.066,.064,.535)],[.034,.022,.018],12)
    hand.tube('alloy',[(.066,.066,.535),(.066,.05,.538)],.011,12)
    p.block('trim',(0,.413,.526),(.134,.163,.148),.024,.018)
    p.block('vinyl',(0,.317,.625),(.165,.334,.084),.033,.03,4)
    p.block('trim',(0,.15,.604),(.104,.025,.02),.006)


def door_cards(put):
    for sign,hand in ((1,'l'),(-1,'r')):
        for y,width in [(-.078,.799),(.684,.665)]:
            # Local X along the door. Positive Y points into the cabin.
            card=Part(put,'door-panels__cards',(.750*sign,y,.62),[Y,-sign*X,Z])
            card.block('vinyl',(0,0,0),(width,.09,.59),.06,.024,4)
            card.block('cloth',(0,.044,.049),(width-.105,.019,.285),.05,.009)
            card.block('walnut',(0,.057,.201),(width-.032,.02,.048),.01,.006)
            card.block('trim',(-width*.254,.062,.131),(.158,.034,.07),.026,.009)
            card.tube('alloy',[(-width*.254+dx,.082,.131+dz) for dx,dz in
                               [(-.061,.012),(-.038,0),(.03,-.008),(.054,-.002)]],.008)
            card.block('vinyl',(.041,.093,-.055),(width*.69,.103,.057),.021,.018)
            card.tube('vinyl',[(-.139,.101,-.05),(-.156,.116,-.024),
                              (-.186,.099,.063),(-.184,.06,.079)],.023,12)
            pocket=Part(put,'door-panels__pockets',card.c,card.axes)
            pocket.block('trim',(.063,.061,-.19),(width*.61,.044,.122),.023,.01)
            pocket.block('gap',(.063,.065,-.129),(width*.53,.027,.006))
            if y<0:
                speaker=Part(put,'speakers__front-'+hand,card.c,card.axes)
                q=speaker.at((-.303,.04,-.149),FACING)
                q.spindle('trim',[(0,.083),(.021,.082),(.025,.075)],32)
                for z in np.arange(-.065,.068,.007):
                    q.block('vinyl',(0,z,.026),(2*np.sqrt(.071**2-z**2),.003,.003),.001,steps=1)


def cabin(put, badge_uv):
    wheel(put,badge_uv)
    seats(put)
    dashboard(put)
    carpet(put)
    tunnel(put)
    door_cards(put)


def optics(folder):
    """Prismatic reflector texture. Keep the lenses separate for tint controls."""
    y,x=(np.indices((512,512))+.5)/512
    a=np.arctan2(y-.5,x-.5)
    r=2*np.hypot(x-.5,y-.5)
    petals=26*np.cos(np.floor(a*9)*1.6)+16*np.cos(a*18+r*6)
    beam=125+petals+32*np.sin(12*r)+56*np.sin(a*2+r*2)+18*np.cos(y*180)
    beam=np.where(r>.91,182+63*np.sin(79*r),beam)
    beam=np.where(r<.194,42+66*np.sin(43*r),beam)
    beam=np.where(r>1.006,28,beam)
    # Amber lens over a neutral reflector. Light pools behind a patterned cover.
    g=np.hypot((x-.48)*1.45,y-.52)
    turn=122+52*np.cos(152*x)+25*np.sin(166*y)+47*np.cos(g*30)
    turn+=47*np.cos(np.arctan2(y-.52,x-.48)*16)*(g<.3)
    # Two distinct chambers and the lower retroreflector on the outer tail.
    red=62+17*np.cos(y*219)+7*np.cos(x*380)
    for cx in (.225,.565):
        r=np.hypot((x-cx)*2.65,(y-.37)*1.3)
        red+=np.where(r<.43,79+35*np.sin(20*r)+36*np.cos(123*x),0)
    red+=np.where((y>.65)&(y<.88),92+38*np.cos(y*158),0)
    prism=145+34*np.cos(x*211)+19*np.sin(y*157)+42*np.sin(10*y+6*x)
    for k,data,tint in [('prism',prism,[.97,.98,1]),('beam',beam,[.97,.99,1]),('turn',turn,[1,.92,.79]),
                        ('cells',red,[1,.095,.06])]:
        Image.fromarray((data[:,:,None]*tint).clip(0,255).astype('uint8')).save(folder/(k+'.png'))


def lamps(out,put):
    for hand in ('l','r'):
        head='headlight-'+hand+'__inner'
        src=np.concatenate(out[head,'lighttex'])
        u,v=src[...,6:8].mean(1).T
        bulb=(u<.22)&(v>.58)&(v<.811)
        bowl=src[bulb].copy()
        bowl[...,6]=(abs(bowl[...,0])-.424)/.158+.5
        bowl[...,7]=(bowl[...,2]-.641)/.137+.5
        out[head,'lighttex']=[src[~bulb]]
        put(head,'beam',bowl)
        for kind in ('front','side'):
            node='indicator__'+kind+'-'+hand
            t=np.concatenate(out[node,'amber']).copy()
            x,y,z=t[...,:3].transpose(2,0,1)
            t[...,6]=(abs(x)-.623+.62*(y+1.92))/.26 if kind=='front' else (y+.954)/.104
            t[...,7]=(z-.58)/.13 if kind=='front' else (z-.598)/.028
            t[...,:3]-=t[...,3:6]*.002
            put(node,'turn',t)
        rear='taillight-'+hand+'__inner'
        # Clear reverse panels and amber lenses have upright fluted backings.
        t=np.concatenate(out.pop((rear,'chrome')))
        t[...,6]=(np.abs(t[...,0])-.39)/.31
        t[...,7]=(t[...,2]-.794)/.16
        put(rear,'prism',t)
        t=np.concatenate(out[rear,'tailred'])
        x,y,z=t[...,:3].transpose(2,0,1)
        arc=.30*np.arctan2(abs(x)-.47,y-1.93)
        t[...,6]=np.where(arc<.041,(arc+.10)*2.3, (arc-.038)/.345).clip(.01,.99)
        t[...,7]=((z-.719)/.154).clip(.01,.99)
        del out[rear,'tailred']
        put(rear,'cells',t)


def exterior(out,put,tree,front_y,rear_y,rear_z,badge_uv):
    from mathutils import Vector

    # A rigid roundel sits on the slope of the boot. Warping the original
    # disc with the lip compresses the upper half into the panel.
    emblem=Part(put,'badges__rear',(0,2.258,.962),FACING@tilt(-.36))
    emblem.spindle('trim',[(-.004,.0375),(.005,.0375)],48)
    emblem.spindle('alloy',[(.005,.0375),(.0065,.036)],48)
    roundel(emblem,badge_uv,.035,.0068)

    # Mounts bridge the space between the flat number plates and curved skins.
    fp=Part(put,'bumper-front__plate-holder')
    fp.block('trim',(0,front_y+.029,.430),(.552,.056,.176),.013,.003)
    fp.block('vinyl',(0,front_y+.005,.415),(.533,.009,.122),.006,.002)
    rp=Part(put,'trunk__trim')
    rp.block('trim',(0,rear_y-.017,rear_z),(.535,.032,.124),.007,.003)
    lock=rp.at((-.344,2.247,.835),FACING)
    lock.spindle('alloy',[(0,.018),(.002,.016)],24)
    lock.spindle('trim',[(.002,.013),(.003,.012)],24)
    lock.block('steelbolt',(0,0,.004),(.002,.017,.002),.0008)
    for end,centre,sign in [('front',(-.34,.436),-1),('rear',(-.32,.483),1)]:
        node='bumper-'+end+'__cover'
        skin=tree(np.concatenate(out[node,'paint']))
        points=[]
        for x,z in rounded(.051,.042,.006)+centre:
            hit=skin.ray_cast(Vector((x,sign*2.7,z)),Vector((0,-sign,0)))[0]
            if hit is not None: points.append([x,hit.y+.00045*sign,z])
        if len(points)>4:
            Part(put,node).tube('gap',points,.00086,5,Y)

    screen=tree(np.concatenate(out['rear-window__glass','glass']))
    for y in np.linspace(1.38,1.797,14):
        path=[]
        for x in np.linspace(-.604,.604,41):
            yy=y-.064*x*x
            h=screen.ray_cast(Vector((x,yy,1.6)),Vector((0,0,-1)))[0]
            if h is not None: path.append([x,yy,h.z-.001])
        if len(path)>4:
            Part(put,'rear-window__seal').tube('trim',path,.00048,4,Z)
    for side,hand in [(1,'l'),(-1,'r')]:
        # Door pulls have a fixed rear cap and the driver has a lock barrel.
        for tag in ('f','r'):
            name='door-'+tag+hand+'__handle'
            t=np.concatenate(out[name,'paint'])
            x,y,z=t[...,:3].transpose(2,0,1)
            centre=(y.min()+y.max())/2
            mask=(abs(x)>.853-(tag=='r')*.012)&(y>centre+.053)&(y<centre+.069)
            if np.any(mask):
                y0=centre+.066
                z0=(z.min()+z.max())/2+.004
                skin=tree(t)
                points=[]
                for zz in np.linspace(z0-.022,z0+.025,16):
                    pos=skin.ray_cast(Vector((side,y0,zz)),Vector((-side,0,0)))[0]
                    if pos: points.append(pos[:])
                if len(points)>2: Part(put,name).tube('gap',points,.001,5,X)
        # Recessed backing hides the top of the radiator through the grille.
        grille='grille__kidney-'+hand
        Part(put,grille,(.118*side,-2.015,.624),[side*X,Y,Z]).block(
            'gap',(0,0,0),(.222,.004,.152),.042,steps=6)
        for t in out[grille,'trim']:
            t[...,1]+=.004
    h=Part(put,'door-fl__handle')
    h.at((.858,.273,.856),[Y,Z,X]).spindle('alloy',[(0,.009),(.003,.008)],16)
    h.block('gap',(.861,.273,.856),(.002,.002,.009),.0008)

    # Fuel door: the source draws its fold with tilted normals, which reflect the sky. Straighten them and run a dark shut line along it.
    flap='quarter-r__fuel-flap'
    t=np.concatenate(out[flap,'paint'])
    v=t.reshape(-1,8)
    fold=np.abs(v[:,3])<.64
    flat=v[~fold]
    v[fold,3:6]=flat[np.linalg.norm(v[fold,None,:3]-flat[None,:,:3],axis=2).argmin(axis=1),3:6]
    ring=np.unique(v[fold,:3].round(5),axis=0)
    c=ring.mean(axis=0)
    ring=ring[np.argsort(np.arctan2(ring[:,2]-c[2],ring[:,1]-c[1]))]
    out[flap,'paint']=[t]
    ring[:,0]+=.0019      # nearly flush, or it shades the panel around it
    Part(put,flap).tube('gap',np.concatenate([ring,ring[:1]]),.0022,12,X)

    # Park the blades closer to the cowl, leaving the spindle mounts in place.
    for t in out['wipers__arms','trim']:
        f=np.clip((t[...,2]-.921)/.06,0,1)
        t[...,1]-=.021*f
        t[...,2]-=.013*f
