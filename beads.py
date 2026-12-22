"""Heated-pane precipitation, separate from base coverage and its initial thaw."""
from math import sin,cos,pi
import blade,powder,struct
N=16
def zones(side):return range(16 if side=='C' else 40)
def material(g,mats):
    for j in range(1,N+1):
        wet=powder.ramp((j-3)/5)
        mats['BEAD',j]=len(g['materials'])
        g['materials'].append(dict(name='FL5_BEAD'+str(j),alphaMode='OPAQUE',doubleSided=True,
           emissiveFactor=[0,0,0],pbrMetallicRoughness=dict(baseColorFactor=[1,1,1,1],
                                   roughnessFactor=.82-.55*wet,metallicFactor=0)))
def frames(group,level,side):
    # Sample in aircraft XY, recovering Z and normal from the pane itself.
    # Keep the same deterministic seeds across cockpit / exterior and LODs.
    seed=ord(side)*5687
    def rnd():
        nonlocal seed
        seed=(1664525*seed+1013904223)&0xffffffff
        return seed/4294967296
    faces=[]
    for a,b,c in group:
        d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(d)>1e-10:faces.append((a,b,c,d))
    def point(x,y):
        for a,b,c,d in faces:
            u=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/d
            if u<0 or u>1:continue
            v=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/d
            if v>=0 and u+v<=1:
                return tuple(u*a[k]+v*b[k]+(1-u-v)*c[k] for k in range(6))
    groups={}
    for h in range(1800 if side!='C' else 720):
        x=(rnd()-.5)*.36 if side=='C' else (.18+.61*rnd())*(1 if side=='L' else -1)
        y=-1.08-.39*rnd()
        size=.0023+.0031*rnd()**2
        travel=.005+.036*rnd()**2
        phase=6.28*rnd()
        p=point(x,y)
        if not p:continue
        a,r,e=blade.polar(*p[:3])
        zone=h%16 if side=='C' else int(a*32/62) if e>0 else 32+h%8
        if any(point(x+dx,y+dy) is None for dx,dy in [(size*2,0),(-size*2,0),(0,size*2),(0,-travel-size*2)]):continue
        groups.setdefault(zone,[]).append((x,y,size,travel,phase))
    for zone,items in groups.items():
        for j in range(1,N+1):
            vb=bytearray();ids=[]
            wet=powder.ramp((j-3)/5)
            t=max(0,(j-7)/9)**1.65
            for x,y,size,travel,phase in items:
                if j<1+int(phase*.52):continue
                p=point(x+.0011*t*sin(phase+4*t),y-t*travel)
                if not p:continue
                n=powder.unit(p[3:])
                right=powder.unit((n[2],0,-n[0]))
                up=blade.cross(n,right)
                def vertex(dx,dy,height,tone,bend):
                    pos=[p[k]+n[k]*(.011+height)+right[k]*dx+up[k]*dy for k in range(3)]
                    normal=powder.unit([n[k]+bend*(right[k]*dx+up[k]*dy)/size for k in range(3)])
                    tan=powder.unit(blade.cross(up,normal))
                    vb.extend(powder.V.pack(*pos,*[round(127*v) for v in tan],127,*[round(127*v) for v in normal],127,.5+.25*dx/size,.5+.25*dy/size,.5+.25*dx/size,.5+.25*dy/size,tone,tone,tone,1))
                start=len(vb)//36
                radius=size*(1-.26*wet)*(1-.18*max(0,j-13))
                vertex(0,0,radius*(.16+.44*wet),1-.83*wet,0)
                for ring in (1,2):
                    for i in range(12):
                        theta=i*pi/6+phase
                        rr=radius*(.66 if ring==1 else 1)*(1+(1-wet)*(.25*(-1)**i+.14*sin(3*theta)))
                        dx=rr*cos(theta)
                        dy=rr*sin(theta)*(1+t*(1.1 if sin(theta)>0 else .25))
                        shade=(.24+.76*max(0,cos(theta-2.13))**10 if ring==1 else .05+.45*max(0,cos(theta+1.1))**5)
                        vertex(dx,dy,.22*radius if ring==1 else 0,(1-wet)*.94+wet*shade,.2+1.35*wet)
                for i in range(12):
                    a=start+1+i;b=start+1+(i+1)%12
                    ids.extend((start,a,b,a,a+12,b+12,a,b+12,b))
            if ids:
                axes=list(zip(*struct.iter_unpack('<3f24x',vb)))
                yield 'DROP_'+side+str(zone),'BEAD',[(vb,struct.pack('<%dH'%len(ids),*ids),list(map(min,axes)),list(map(max,axes)))],[j]

def clock(side,i):
    k=side+str(i)
    seed=(i*47+ord(side)*73)%101
    wait=round(.25+seed*.035,3)
    speed=round(3.65+((seed*23)%97)*.021,3)
    # Negative phase is a dry interval. After snowfall stops, finish active drops.
    return f"""
 (L:F14_INIT_{k}, Number) 0 == if{{ -{wait} (>L:F14_DROP_{k}, Number) 1 (>L:F14_INIT_{k}, Number) }}
 (L:FL5_LEFT, Number) 0 > (L:F11_HEAT_{side}, Number) 0 == or if{{
   -{wait} (>L:F14_DROP_{k}, Number)
 }} els{{
   (L:F14_DROP_{k}, Number) 0 > if{{
     (L:F14_DROP_{k}, Number) (L:F14_DT, Number) {speed} * (L:F12_POWER, Number) * +
     (>L:F14_DROP_{k}, Number)
     (L:F14_DROP_{k}, Number) 16 > if{{ -{wait} (>L:F14_DROP_{k}, Number) }}
   }} els{{
     (L:FL5_FALL, Number) (L:F12_MELT_{side}, Number) (L:F13_WET_{k}, Number) 0 == and or if{{
       (L:F14_DROP_{k}, Number) (L:F14_DT, Number) (L:F12_INTENSITY, Number) 10 * 0.55 max (L:F12_MELT_{side}, Number) if{{ 1.3 max }} * +
       (>L:F14_DROP_{k}, Number)
     }} els{{ -{wait} (>L:F14_DROP_{k}, Number) }}
   }}
 }}
"""

