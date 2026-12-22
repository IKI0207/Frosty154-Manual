import blade
"""Surface-space melt sequence on the Tu-154M. Each frame stays on the original curved pane."""
from math import sin,cos,exp,pi
import struct
import powder

def material(g,mats):
    import copy
    for mode,levels in [('RUN',16),('FLOW',16),('FILM',8)]:
        for j in range(1,levels+1):
            m=copy.deepcopy(g['materials'][mats['GLASS',4]])
            # Mask the narrow wet highlights. Leave all other pixels to native glass.
            t=min(1,(j-1)/11)
            cutoff=.99-.015*j if mode=='FILM' else .43+.16*t+.085*max(0,j-12)
            m.pop('extensions',None)
            m.update(name=f'FL5_{mode}{j}',alphaMode='MASK',alphaCutoff=cutoff,doubleSided=False)
            tone=.48 if mode=='FILM' else .86-.42*t
            m['pbrMetallicRoughness'].update(baseColorFactor=[tone,tone,tone,1],roughnessFactor=.35)
            mats[mode,j]=len(g['materials']);g['materials'].append(m)

def frames(group,level,side):
    # One shared tessellation, with a travelling slush front and downward
    # texture advection. Each visible state uses just one frame per region.
    for vb,ib,lo,hi in powder.glass(group,level,mode='WATER'):
        data=[]
        for x,y,z,tx,ty,tz,tw,nx,ny,nz,nw,u,v,_,_,_,_,_,_ in powder.V.iter_unpack(vb):
            _,radius,inside=blade.polar(x,y,z)
            sweep=powder.ramp((inside+.008)/.018) if side!='C' else 0
            height=powder.ramp((-y-1.067-.066*abs(x))/.36)
            # Narrow irregular gravity channels with a rounded leading drop.
            wave=sin(67*x+1.5*sin(18*x)+.55*sin(y*19+x*9))
            rivulet=max(0,wave)**6
            patch=sin(36*x+7*y)+.51*sin(82*x+13*y)
            streak=(.10+.53*max(0,sin(179*radius+sin(20*radius)))**8+
                    .26*max(0,cos(65*radius))**4+.52*exp(-((inside-.012)/.016)**2))
            data.append((x,y,z,tx,ty,tz,tw,nx,ny,nz,nw,u,v,sweep,height,rivulet,patch,streak,radius))
        for mode in (['RUN'] if side=='C' else ['RUN','FLOW','FILM']):
            for j in ([1] if mode=='FILM' else range(1,13)):
                out=bytearray()
                t=(j-1)/11
                for x,y,z,tx,ty,tz,tw,nx,ny,nz,nw,u,v,sweep,h,r,patch,streak,radius in data:
                    if mode=='FILM':
                        a=sweep*min(1,streak)
                        s,q=radius*8,abs(x)*.55
                    else:
                        front=-.12+1.23*t+.105*patch+.16*r
                        delta=h-front
                        mass=exp(-((delta/.23)**2))
                        lines=r*powder.ramp(1+delta*1.6)*powder.ramp(.8-delta*5)
                        bead=r*exp(-((delta/.067)**2))
                        sill=powder.ramp((h-.72)*4)*t
                        a=min(1,.025+.39*mass+.53*lines+.54*bead+.13*sill)
                        a*=sweep if mode=='FLOW' else 1-sweep
                        s=u*1.45+.055*patch
                        q=v*.82+t*(.35+.11*r)
                    offset=(.0024 if mode=='RUN' else .0028)/127
                    out.extend(powder.V.pack(x+offset*nx,y+offset*ny,z+offset*nz,tx,ty,tz,tw,nx,ny,nz,nw,s,q,s,q,1,1,1,a))
                pts=list(struct.iter_unpack('<3f24x',out))
                axes=list(zip(*pts))
                levels=range(1,9) if mode=='FILM' else ([j] if j!=12 else range(12,17))
                yield 'F11_'+mode+'_'+side,mode,[(out,ib,list(map(min,axes)),list(map(max,axes)))],levels

