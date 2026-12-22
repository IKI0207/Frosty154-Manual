import beads
import blade
import powder,runoff
import json,struct,math,copy,re,sys,hashlib
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET
PACK=struct.Struct('<3f4b4b4e4e')
def enc(g):return json.dumps(g,separators=(',',':'),ensure_ascii=False).encode()
def norm(n):
    d=math.sqrt(sum(x*x for x in n)) or 1
    return tuple(x/d for x in n)
def gettris(g,b,p):
    def locate(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
        return a,v,a.get('byteOffset',0)+v.get('byteOffset',0)
    a,v,at=locate(p['attributes']['POSITION']);idx,iv,off=locate(p['indices'])
    if v.get('byteStride')!=36 or idx['componentType']!=5123:raise ValueError('Unexpected vertex format')
    meta=p['extras']['ASOBO_primitive'];base=meta.get('BaseVertexIndex',0)
    count=meta['PrimitiveCount']*3
    ids=struct.unpack_from('<%dH'%count,b,off+2*meta.get('StartIndex',0))
    if base+max(ids)>=a['count']:raise ValueError('Geometry outside accessor')
    vertices={}
    for j in set(ids):
        q=PACK.unpack_from(b,at+36*(base+j));vertices[j]=q[:3]+norm(q[7:10])
    return [tuple(vertices[j] for j in ids[i:i+3]) for i in range(0,len(ids),3)]
def make_model(f,out):
    g=json.loads(f.read_bytes());b=bytearray(f.with_suffix('.bin').read_bytes())
    if len(g['buffers'])!=1 or len(b)!=g['buffers'][0]['byteLength']:raise ValueError('Buffer mismatch')
    interior='interior' in f.name
    mats={}
    for kind in ['GLASS','SNOW']:
        if interior and kind=="SNOW":continue
        idx=powder.add_texture(g,out,kind=='GLASS')
        if kind=='SNOW':
            for j in range(1,16):
                mats[kind,j]=len(g['materials'])
                m={};powder.material(m,idx,False,j);g['materials'].append(m)
            continue
        for j in range(1,6):
            mats[kind,j]=len(g['materials'])
            alpha=([.2,.4,.63,.83,1] if kind=='GLASS' else [.26,.53,.76,.93,1])[j-1]
            g['materials'].append(dict(name='FL5_'+kind+str(j),doubleSided=True,alphaMode='OPAQUE' if j==5 else 'BLEND',emissiveFactor=[.042,.052,.06] if j==5 else [0,0,0],
                pbrMetallicRoughness=dict(baseColorFactor=[.92,.97,1,alpha],metallicFactor=0,roughnessFactor=.83),
                extensions={'ASOBO_material_draw_order':{'drawOrderOffset':40 if kind=='GLASS' else 45}}))
            powder.material(g['materials'][-1],idx,kind=='GLASS',j)
    if 'ASOBO_material_draw_order' not in g['extensionsUsed']:g['extensionsUsed'].append('ASOBO_material_draw_order')
    for j in range(1,6):
        m=copy.deepcopy(g['materials'][mats['GLASS',j]])
        m.update(name='FL5_FLAKES'+str(j),alphaCutoff=(.83,.72,.61,.49,.36)[j-1])
        m['pbrMetallicRoughness']['baseColorFactor']=[.985,.995,1,1]
        mats['FLAKES',j]=len(g['materials']);g['materials'].append(m)
    # Keep manual presets at exactly 20/40/60/80/100 and interpolate in between.
    for kind in ('GLASS','FLAKES'):
        if (kind,1) not in mats:continue
        orig=[None]+[mats[kind,i] for i in range(1,6)]
        for j in range(1,16):
            k=(j+2)//3
            if j%3==0:
                mats[kind,j]=orig[k];continue
            m=copy.deepcopy(g['materials'][orig[k]])
            m['name']='FL5_'+kind+'_STEP'+str(j)
            a=j%3/3
            prev=g['materials'][orig[k-1]]['alphaCutoff'] if k>1 else 1
            m['alphaCutoff']=prev*(1-a)+m['alphaCutoff']*a
            mats[kind,j]=len(g['materials']);g['materials'].append(m)
    runoff.material(g,mats)
    beads.material(g,mats)
    bindings={};counts=Counter();lod=f.stem[:2]
    def view(data,stride,target,name):
        b.extend(bytes(-len(b)%4));pos=len(b);b.extend(data)
        v=dict(buffer=0,byteOffset=pos,byteLength=len(data),target=target,name=name)
        if stride:v['byteStride']=stride
        g['bufferViews'].append(v);return len(g['bufferViews'])-1
    def acc(v,offset,ct,count,typ,**kw):
        g['accessors'].append(dict(bufferView=v,byteOffset=offset,componentType=ct,count=count,type=typ,**kw))
        return len(g['accessors'])-1
    def streams(ts):
        front=name in ('Cockpit_glass_out_m000','glass_m007')
        if not glass:
            yield 'SNOW','SNOW',powder.mesh(ts,1,level,fuselage=name.startswith('fuselage_m'));return
        groups={}
        for t in ts:
            x,y,z=(sum(v[i] for v in t)/3 for i in range(3))
            side='OTHER'
            if front and y < -1.065 and z>21.35 and abs(x)<.79:
                side='C' if abs(x)<.18 else 'L' if x>0 else 'R'
            groups.setdefault(side,[]).append(t)
        if front and not {'L','C','R'}<=set(groups):raise ValueError('Unsupported windshield geometry')
        for side,group in groups.items():
            if side=='OTHER':
                yield 'SIDE','GLASS',powder.glass(group,level)
                yield 'SIDERIM','GLASS',powder.glass(group,level,mode='RIM'),[9]
                continue
            yield from beads.frames(group,level,side)
            yield from runoff.frames(group,level,side)
            for mode in ('ICE','RIM','LOOSE','TRACE'):
                if mode=='TRACE' and side=='C':continue
                yield 'F11_'+mode+'_'+side,('GLASS' if mode in ('ICE','RIM') else 'FLAKES'),powder.glass(group,level,mode=("FULL" if side=="C" and mode=="LOOSE" else mode))
    for ni,node in enumerate(list(g['nodes'])):
        if 'mesh' not in node or 'skin' in node:continue
        mesh=g['meshes'][node['mesh']];name=mesh['name'].split('.')[0]
        snow=not interior and (name in ('fuselage_m000','fuselage_m001','engines_m000') or re.fullmatch('wings_m[0-9]{3}',name))
        glass=name in ('Cockpit_glass_out_m000','glass_outside_doors_m003','glass_outside_doors_m004','glass_m005','glass_m006','glass_m007')
        if not (snow or glass):continue
        kind='GLASS' if glass else 'SNOW'
        tris=[]
        for p in mesh['primitives']:
            mat=g['materials'][p['material']]['name'].lower()
            if glass and not mat.startswith(('cockpit_glass_in','cockpit_glass_out','cockpit_side_glass')):continue
            if snow and not mat.startswith(('wings_lit','fuselage_ds_lit','fuselage_lit','engines_lit')):continue
            tris+=gettris(g,b,p)
        if not tris:continue
        level=int(lod[1])
        for info in (q for entry in streams(tris) for q in blade.sectors(entry)):
            kind,material,stream=info[:3]
            steps=info[3] if len(info)==4 else ([9] if kind.startswith("F11_RIM") else range(1,16))
            for part,result in enumerate(stream):
                vb,ib,lo,hi=result;vc=len(vb)//36;ic=len(ib)//2
                vv=view(vb,36,34962,'FL5_V_'+name);iv=view(ib,0,34963,'FL5_I_'+name)
                at={'POSITION':acc(vv,0,5126,vc,'VEC3',min=lo,max=hi),'TANGENT':acc(vv,12,5120,vc,'VEC4'),'NORMAL':acc(vv,16,5120,vc,'VEC4'),'TEXCOORD_0':acc(vv,20,5122,vc,'VEC2'),'TEXCOORD_1':acc(vv,24,5122,vc,'VEC2'),'COLOR_0':acc(vv,28,5123,vc,'VEC4')}
                ix=acc(iv,0,5123,ic,'SCALAR')
                counts[kind]+=ic//3;counts['parts']+=1
                for j in steps:
                    keyname='FL5_'+('I_' if interior else 'E_')+name+'_'+kind+'_'+str(part)+'_'+str(j)
                    if keyname in bindings:raise ValueError('Nonunique node '+keyname)
                    bindings[keyname]=(kind,j)
                    prim=dict(attributes=at,indices=ix,material=mats[material,j],mode=4,extras={'ASOBO_primitive':dict(PrimitiveCount=ic//3,VertexCount=vc,VertexType='VTX',VertexVersion=2,UVLength=1.,UV2Length=1.)})
                    new=dict(mesh=len(g['meshes']),name=keyname,extensions={'ASOBO_unique_id':{'id':lod+'_'+keyname}})
                    parent=next((p for p in g['nodes'] if ni in p.get('children',[])),None)
                    if parent is not None and not any(k in node for k in ('translation','scale','rotation','matrix')):
                        parent['children'].append(len(g['nodes']))
                    else:node.setdefault('children',[]).append(len(g['nodes']))
                    g['nodes'].append(new);g['meshes'].append(dict(name=keyname,primitives=[prim]))
    if not counts['SIDE'] or not counts['SIDERIM'] or (not interior and not counts['SNOW']):raise ValueError('No coverage')
    b.extend(bytes(-len(b)%4));g['buffers'][0]['byteLength']=len(b)
    out.mkdir(parents=True,exist_ok=True)
    f=f.with_name(f.name.replace('_TU154M_2024_','_FL7_TU154M_2024_'))
    g['buffers'][0]['uri']=f.with_suffix('.bin').name
    (out/f.name).write_bytes(enc(g));(out/f.with_suffix('.bin').name).write_bytes(b)
    print('Built',f.name)
    return bindings


