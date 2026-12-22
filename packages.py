from pathlib import Path
import json,shutil
from xml.etree import ElementTree as ET
import surfaces,binding
ROOT=Path(__file__).resolve().parent
BASE='tu154m-fs-native'
OLD='zz-iki-fl04-tu154m-visual'
NEW='zz-iki-frosty154'
APP='iki-frosty154-efb'
MODEL=Path('SimObjects/Airplanes/TU154M_NATIVE/common/model')
def locate(src):
    direct=src/BASE
    def compatible(d):
        try:
            return json.loads((d/'manifest.json').read_bytes()).get('package_version')=='0.10.0' and all((d/MODEL/f).is_file() for f in ('TU154M_2024_ext.xml','TU154M_2024_interior.xml','x0_TU154M_2024_ext.gltf'))
        except (OSError,ValueError,AttributeError):return False
    if compatible(src):return src
    if compatible(direct):return direct
    hits=[x for x in src.iterdir() if x.is_dir() and (x/MODEL).is_dir() and compatible(x)]
    check(len(hits)==1,'Select the Tu-154M package containing manifest.json (package_version 0.10.0) and the native MSFS 2024 model files.')
    return hits[0]
def check(ok,error):
    if not ok:raise ValueError(error)
def package(d,meta):
    (d/'manifest.json').write_bytes(surfaces.enc(meta))
    rows=[dict(path=f.relative_to(d).as_posix(),size=f.stat().st_size,date=f.stat().st_mtime_ns//100+116444736000000000) for f in d.rglob('*') if f.is_file() and f.name!='layout.json']
    (d/'layout.json').write_bytes(surfaces.enc(dict(content=rows)))
def verify(out):
    for name in (NEW,APP):
        folder=out/name
        for row in json.loads((folder/'layout.json').read_bytes())['content']:
            check((folder/row['path']).stat().st_size==row['size'],'Package size mismatch')
    folder=out/NEW/MODEL
    for f in folder.glob('*.gltf'):
        g=json.loads(f.read_bytes());sz=f.with_suffix('.bin').stat().st_size
        check(sz==g['buffers'][0]['byteLength'],'Buffer size mismatch')
        for v in g['bufferViews']:check(v.get('byteOffset',0)+v['byteLength']<=sz,'Buffer range')
        xml=ET.parse(folder/('TU154M_2024_interior.xml' if 'interior' in f.name else 'TU154M_2024_ext.xml'))
        check(f.name in [lod.get('ModelFile') for lod in xml.iter('LOD')] and g['buffers'][0]['uri']==f.with_suffix('.bin').name,'Unresolved Tu-154 model')
        bound={x.get('Node') for x in xml.iter('Component') if x.get('Node','').startswith('FL5_')}
        nodes=[n for n in g['nodes'] if n.get('name','').startswith('FL5_')]
        check(len(nodes)>=15 and all(n['name'] in bound for n in nodes),'Missing visibility code')
        for n in nodes:
            p=g['meshes'][n['mesh']]['primitives'][0]
            check(g['materials'][p['material']]['name'].startswith('FL5_'),'Wrong material')
            for j in [*p['attributes'].values(),p['indices']]:
                a=g['accessors'][j];v=g['bufferViews'][a['bufferView']]
                check(a['count']*v.get('byteStride',2)<=v['byteLength'],'Accessor range')
    print('PASS   output file sizes, node bindings and model buffers')
def build(src,out):
    base=locate(src)
    folder=base/MODEL
    check(json.loads((base/'manifest.json').read_bytes())['package_version']=='0.10.0','Requires Tu-154M 0.10.0')
    target=out/NEW/MODEL
    graphs=sorted(folder.glob('x*_TU154M_2024_*.gltf'))
    check(len(graphs)==4,'Expected four aircraft models')
    bind=[{},{}]
    for f in graphs:
        inside='interior' in f.name
        bind[inside].update(surfaces.make_model(f,target))
    air=json.loads((folder/'x0_TU154M_2024_ext.gltf').read_bytes())
    ice=[n['name'] for n in air['nodes'] if n.get('name','').endswith('_ICE')]
    check(len(ice)==83,'Ice node names have changed')
    for i,tail in enumerate(['ext','interior']):
        name='TU154M_2024_'+tail+'.xml'
        (target/name).write_bytes(binding.patch(folder/name,bind[i],bool(i),ice))
    print('PASS   %d exterior and %d cockpit visibility rules'%(len(bind[0]),len(bind[1])))
    appdir=out/APP/'html_ui/efb_ui/efb_apps/Frosty154'
    appdir.mkdir(parents=True)
    shutil.copyfile(ROOT/'Frosty154.js',appdir/'Frosty154.js')
    common=dict(creator='IKI_SIMOPS',manufacturer='IKI_SIMOPS',package_version='1.5.2',minimum_game_version='1.9.24',release_notes={'neutral':{'LastUpdate':'','OlderHistory':''}})
    package(out/APP,dict(common,title='Frosty154 EFB',content_type='MISC',dependencies=[]))
    package(out/NEW,dict(common,title='Frosty154 Tu-154M snow and glass',content_type='AIRCRAFT',dependencies=[dict(name=base.name,package_version='0.10.0')],package_order_hint='CUSTOM_SIMOBJECTS',export_type='Community'))
    verify(out)



