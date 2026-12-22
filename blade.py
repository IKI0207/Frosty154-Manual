"""Tu-154M 0.10.0. Local blade at rest and rotation axis from cockpit mesh."""
import math,struct
from functools import lru_cache
COUNT=32
LIMIT=62.
def unit(v):
    d=math.sqrt(sum(x*x for x in v))
    return tuple(x/d for x in v)
def cross(a,b):return tuple(a[i-2]*b[i-1]-a[i-1]*b[i-2] for i in range(3))
axis=unit((.32663807,.52634346,.45065984))
tangent=unit(cross(axis,(.124,.250,-.451)))
base=cross(tangent,axis)
@lru_cache(90000)
def polar(x,y,z):
    p=(abs(x)-.535611,y+1.48805,z-22.007099)
    u=sum(a*b for a,b in zip(base,p))
    v=sum(a*b for a,b in zip(tangent,p))
    r=math.hypot(u,v)
    # Local contact strip is slightly offset from the radial arm.
    a=math.degrees(math.atan2(v,u))*1.24
    edge=min(r-.064,.531-r,math.radians(min(a,LIMIT-a)/1.24)*r)
    return a,r,edge
def sectors(info):
    kind,mat,stream=info[:3]
    mode=kind.partition('_')[2].partition('_')[0]
    if mode not in ('TRACE','FLOW','FILM'):
        yield info
        return
    steps=info[3] if len(info)>3 else range(1,16)
    for part,(vb,ib,lo,hi) in enumerate(stream):
        pts=list(struct.iter_unpack('<3f24x',vb))
        angles=[polar(*p)[0] for p in pts]
        bins=[[] for _ in range(COUNT)]
        for tri in struct.iter_unpack('<3H',ib):
            if all(struct.unpack_from('<e',vb,i*36+34)[0]==0 for i in tri):continue
            j=max(0,min(COUNT-1,int(sum(angles[i] for i in tri)*COUNT/(3*LIMIT))))
            bins[j].extend(tri)
        for j,ids in enumerate(bins):
            if not ids:continue
            index={v:i for i,v in enumerate(dict.fromkeys(ids))}
            raw=b''.join(vb[i*36:i*36+36] for i in index)
            idx=struct.pack('<%dH'%len(ids),*(index[i] for i in ids))
            xyz=list(zip(*(pts[i] for i in index)))
            yield kind+str(j)+'P'+str(part),mat,[(raw,idx,list(map(min,xyz)),list(map(max,xyz)))],steps


