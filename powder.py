import blade
"""Adaptive snow cap mesher, with a continuous falloff at the snow line."""
import math,struct,shutil
from pathlib import Path
from functools import lru_cache
from math import sin,sqrt
V=struct.Struct('<3f4b4b4e4e')
def add_texture(g,target,ice=False):
    images=g['images'];textures=g['textures'];idx=len(textures)
    folder=target.parent/'texture';folder.mkdir(parents=True,exist_ok=True)
    for kind in ('ALBD','NORM') if ice else ('ALBD','NORM','LIGHT','MEDIUM'):
        name=('FL7_RIME_' if ice else 'FL7_POWDER_')+kind+'.PNG.KTX2'
        for suffix in ('','.json'):
            f=Path(__file__).with_name(name+suffix)
            if not (folder/f.name).exists():shutil.copyfile(f,folder/f.name)
        textures.append({'extensions':{'MSFT_texture_dds':{'source':len(images)}}})
        images.append(dict(uri='..\\TEXTURE\\'+name,extras='ASOBO_image_converted_meta'))
    return idx
def material(m,idx,ice,j):
    if not ice:
        # Opaque surviving fragments use native vertex normals and scene light.
        # Avoid blending a second, dark surface over the underlying livery.
        m.clear()
        m.update(name="FL5_SNOW"+str(j),alphaMode="MASK",doubleSided=True,
                 alphaCutoff=(.865,.72,.57,.45,.32,.20,.19,.17,.15,.13,.11,.09,.07,.05,.035)[j-1],
                 emissiveFactor=[0,0,0],pbrMetallicRoughness=dict(
                    baseColorTexture=dict(index=idx+(2 if j<=6 else 3 if j<=14 else 0)),
                    metallicFactor=0,roughnessFactor=.86,baseColorFactor=[1,1,1,1]))
        return
    m.update(alphaMode='BLEND',emissiveFactor=[0,0,0],normalTexture={'index':idx+1,'scale':.78})
    p=m['pbrMetallicRoughness']
    p.update(baseColorTexture={'index':idx+(0 if ice or j==5 else 2 if j<3 else 3)},roughnessFactor=.56 if ice else .93,baseColorFactor=[.91 if ice else .98,.97 if ice else .99,1,([.2,.4,.61,.82,1] if ice else [.55,.85,.83,1,1])[j-1]])
    if ice:
        # One alpha-tested shell. Retain the native glass in the gaps.
        m.update(alphaMode="MASK",alphaCutoff=(.77,.62,.49,.37,.25)[j-1],doubleSided=False)
        m.pop("extensions",None)
        m.pop("normalTexture",None)
        p.update(baseColorFactor=[.91,.96,1.,1.],roughnessFactor=.92)
def unit(a):
    r=1/(sqrt(sum(x*x for x in a)) or 1)
    return tuple(x*r for x in a)
def ramp(a):
    a=min(1.,max(0.,a))
    return a*a*(3.-2.*a)
def uv(x,y,z,axis):
    a,b=(x+.31*y,z-.48*y) if axis==1 else (x+.39*z,y-.46*z)
    return (.48*a+.126*b,.48*b-.126*a)
def mix(a,b,t):
    return tuple(x+t*(y-x) for x,y in zip(a,b))
def dist(a,b):
    return (a[0]-b[0])**2+(a[1]-b[1])**2+(a[2]-b[2])**2
def drifts(x,y,z):
    # Stable object-space fields. The broad undulations and fine rim use different scales.
    q=sin(x*2.13+z*1.62+y*.9)+.62*sin(z*4.5-x*2.1+y*3.4)
    r=sin(z*11.3+y*6.8+x*7.42+q)+.51*sin(22*x+17*y-27*z)
    return q,r
def mesh(triangles,axis=1,lod=0,*,fuselage=False):
    sign=1 if axis==1 else -1
    @lru_cache(maxsize=60000)
    def field(p):
        x,y,z=p[:3];q,r=drifts(x,y,z)
        return sign*p[3+axis]-.38+.032*q+.016*r+.006*sin(48*x+71*z-23*y)
    def vertex(p):
        x,y,z=p[:3];q,r=drifts(x,y,z)
        f=field(p);cover=ramp(f/.22)
        n=unit(p[3:6])
        # Taper towards the metal, retaining a small separation at the transparent perimeter.
        # A mask cuts holes anywhere in a triangle, so even its centre
        # must stay close to the underlying metal on the curved fuselage.
        depth=(.00025+.00022*cover) if fuselage else (.0022+cover*(.026+.005*q+.002*r))
        pt=tuple(p[k]+n[k]*depth for k in range(3))
        tang=unit((n[1],-n[0],0) if axis==1 else (-n[2],0,n[0]))
        shade=min(1.,.988+.006*q+.004*r)
        u,v=uv(x,y,z,axis)

        return pt,V.pack(*pt,*[round(127*t) for t in tang],127,*[round(127*t) for t in n],127,u,v,u,v,shade,shade,shade,cover*min(1.,.90+.054*q+.028*r))
    def pieces(a,b,c,depth=0):
        vals=field(a),field(b),field(c)
        if max(vals)<-.09:return
        edge=min(vals)<.30
        size=(.125 if edge else .55)*(1,1.85,3.2)[min(lod,2)]
        ds=dist(a,b),dist(b,c),dist(c,a)
        if depth<12 and max(ds)>size*size:
            if ds[1]==max(ds):a,b,c=b,c,a
            elif ds[2]==max(ds):a,b,c=c,a,b
            p=mix(a,b,.5)
            yield from pieces(a,p,c,depth+1)
            yield from pieces(p,b,c,depth+1)
            return
        if min(vals)>=0:yield (a,b,c);return
        if max(vals)<=0:return
        # Intersect each crossing edge, so a diagonal in the source mesh cannot set the contour.
        poly=[]
        for p,t in ((a,b),(b,c),(c,a)):
            fp,ft=field(p),field(t)
            if fp>=0:poly.append(p)
            if fp*ft<0:poly.append(mix(p,t,fp/(fp-ft)))
        for i in range(1,len(poly)-1):yield (poly[0],poly[i],poly[i+1])
    def chunk():
        return vb,struct.pack('<%dH'%len(ids),*ids),lo,hi
    vb=bytearray();ids=[];seen={};lo=[1e8]*3;hi=[-1e8]*3
    for tri in triangles:
        for t in pieces(*tri):
            if len(seen)>64996:
                yield chunk()
                vb=bytearray();ids=[];seen={};lo=[1e8]*3;hi=[-1e8]*3
            for p in t:
                if p not in seen:
                    seen[p]=len(seen)
                    pt,raw=vertex(p);vb.extend(raw)
                    for k,x in enumerate(pt):lo[k]=min(x,lo[k]);hi[k]=max(x,hi[k])
                ids.append(seen[p])
    if ids:yield chunk()
    field.cache_clear()
def rigid(data,ids,axis,lod,vertical):
    def point(i):
        return struct.unpack_from('<3f',data,i*36)+unit(struct.unpack_from('<3b',data,i*36+16))
    pts={i:point(i) for i in set(ids)}
    ts=[(pts[a],pts[b],pts[c]) for a,b,c in zip(ids[::3],ids[1::3],ids[2::3])]
    yield from (mesh(ts,axis,lod) if axis>=0 else glass(ts,lod,vertical))

def glass(tris,lod=0,vertical=1,mode="ICE"):
    # Weld split vertices at material seams before looking for the pane rim.
    def key(p):return tuple(round(t,4) for t in p[:3])
    unique={}
    for tri in tris:
        unique.setdefault(tuple(sorted(key(v) for v in tri)),tri)
    edges={}
    for tri in unique.values():
        for i in range(3):
            a,b,c=tri[i],tri[(i+1)%3],tri[(i+2)%3]
            k=tuple(sorted([key(a),key(b)]))
            if k in edges:edges[k]=None
            else:edges[k]=(a,b,c)
    grid={}
    def cell(p):return tuple(math.floor(z*6) for z in p[:3])
    for e in edges.values():
        if not e:continue
        a,b,c=e;delta=tuple(b[i]-a[i] for i in range(3));d=dist(a,b)
        if d<1e-10 or (max(abs(a[0]),abs(b[0]))<.001 and a[2]>21.5):continue
        low=(c[vertical]-(a[vertical]+b[vertical])*.5)*(1 if vertical==1 else -1)>0 and abs(delta[vertical])<.6*sqrt(d)
        n=int(sqrt(d)*14)+1
        cells=set(cell(mix(a,b,i/n)) for i in range(n+1))
        for u,v,w in cells:
            for i in (-1,0,1):
                for j in (-1,0,1):
                    for k in (-1,0,1):grid.setdefault((u+i,v+j,w+k),set()).add((a,delta,d,low))
    def packed(p):
        x,y,z=p[:3];n=unit(p[3:6]);near=.04;foot=.04
        for a,d,dd,low in grid.get(cell(p),()):
            i,j,k=x-a[0],y-a[1],z-a[2]
            t=max(0,min(1,(i*d[0]+j*d[1]+k*d[2])/dd))
            ds=(i-t*d[0])**2+(j-t*d[1])**2+(k-t*d[2])**2
            near=min(near,ds)
            if low:foot=min(foot,ds)
        q,r=drifts(x,y,z);lip=.046+.013*q+.009*r+.006*sin(x*83+z*61)
        ridge=ramp((lip-sqrt(foot))/.028)
        rim=ramp(1-sqrt(near)/(.11+.021*r))
        alpha=min(1,.52+.13*q+.08*r+.44*rim+.35*ridge)
        tangent=unit((n[2],0,-n[0]) if abs(n[1])<.96 else (n[1],-n[0],0))
        thick=.004
        if mode=="RIM":
            # Restrict even bright texture samples to a narrow perimeter.
            alpha=.98*ramp(1-sqrt(near)/(.024+.004*r+.003*sin(x*85+y*59)))
        if mode in ("LOOSE","TRACE","FULL"):
            thick=.008 if mode!="TRACE" else .009
            alpha=min(1,max(.25,.66+.09*q+.125*r+.27*ridge+.13*rim))
            if mode!="FULL":
                # Project the blade pivot into the sloping glass plane.
                _,radius,inside=blade.polar(x,y,z)
                sweep=ramp((inside+.008)/.018)
                alpha*=sweep if mode=="TRACE" else 1-sweep

        pt=tuple(p[i]+n[i]*thick for i in range(3))
        a,b,c=(x,y,z) if vertical==1 else (x,-z,y)
        u=(abs(a)-.82*c)*1.47;v=b*1.55+.19*c
        if mode in ("LOOSE","TRACE","FULL"):u,v=u*.71+.33,v*.79+.2
        return pt,V.pack(*pt,*[round(127*t) for t in tangent],127,*[round(127*t) for t in n],127,u,v,u,v,.86+.13*rim,.935+.06*rim,1,alpha)
    def split(a,b,c,depth=0):
        ds=dist(a,b),dist(b,c),dist(c,a)
        if depth<13 and max(ds)>((.013 if mode in ("RIM","TRACE","LOOSE","WATER") else .023)*(1+.5*lod))**2:
            if ds[1]==max(ds):a,b,c=b,c,a
            elif ds[2]==max(ds):a,b,c=c,a,b
            p=mix(a,b,.5)
            yield from split(a,p,c,depth+1)
            yield from split(p,b,c,depth+1)
        else:yield (a,b,c)
    @lru_cache(maxsize=40000)
    def sample(p):return packed(p)
    vb=bytearray();ids=[];seen={};lo=[1e8]*3;hi=[-1e8]*3
    for tri in unique.values():
        for t in split(*tri):
            if len(seen)>64996:
                yield vb,struct.pack('<%dH'%len(ids),*ids),lo,hi
                vb=bytearray();ids=[];seen={};lo=[1e8]*3;hi=[-1e8]*3
            for p in t:
                if p not in seen:
                    seen[p]=len(seen)
                    pt,raw=sample(p);vb.extend(raw)
                    for k,x in enumerate(pt):lo[k]=min(x,lo[k]);hi[k]=max(x,hi[k])
                ids.append(seen[p])
    sample.cache_clear()
    if ids:yield vb,struct.pack('<%dH'%len(ids),*ids),lo,hi


