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
VERSION = '1.5.5'

MODEL_STEMS = ['x0_TU154M_2024_ext','x0_TU154M_2024_interior','x1_TU154M_2024_ext','x2_TU154M_2024_ext']

def locate(src):
    src = Path(src).absolute()
    check(src.is_dir(), "Choose the aircraft package, Community, or a local add-on library.")
    if (src/MODEL).is_dir():
        base = src
    elif (src/BASE/MODEL).is_dir():
        base = src/BASE
    else:
        hits = [d for d in src.iterdir() if (d/MODEL/'x0_TU154M_2024_ext.gltf').is_file()]
        check(len(hits)==1, "Choose the original native Tu-154M folder containing manifest.json. An empty destination cannot be used as the aircraft source.")
        base = hits[0]
    check(base.name.lower() not in (NEW,APP), "Choose the original Tu-154M, not a Frosty154 package.")
    meta=json.loads((base/'manifest.json').read_bytes())
    version=meta.get('package_version','missing')
    check(version=='0.10.0', f"Found manifest package_version {version}. This build targets 0.10.0. RC numbers are separate. Do not edit manifest.json.")
    for stem in MODEL_STEMS:
        for ext in ('.gltf','.bin'):
            check((base/MODEL/(stem+ext)).is_file(), 'Missing native aircraft file: '+stem+ext)
    for ext in ('ext','interior'):
        check((base/MODEL/('TU154M_2024_'+ext+'.xml')).is_file(), 'Missing model XML: '+ext)
    return base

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
    # Ignore unreferenced backups. Never silently omit a new aircraft LOD.
    graphs=[folder/(stem+'.gltf') for stem in MODEL_STEMS]
    for kind in ('ext','interior'):
        xml=folder/('TU154M_2024_'+kind+'.xml')
        refs={e.get('ModelFile','').casefold() for e in ET.parse(xml).iter('LOD')}
        expected={f.name.casefold() for f in graphs if f.stem.endswith('_'+kind)}
        if kind=='interior':
            for level in range(1,7):
                native=folder/f'x{level}_TU154M_2024_interior.gltf'
                key=native.name.casefold()
                if key not in refs:continue
                check(native.is_file(),'Missing native LOD: '+native.name)
                buf=native.with_suffix('.bin')
                buffers=json.loads(native.read_bytes()).get('buffers',[])
                check(len(buffers)==1 and buffers[0].get('uri','').casefold()==buf.name.casefold() and buf.is_file() and buf.stat().st_size==buffers[0].get('byteLength'),'Missing or incompatible native buffer: '+buf.name)
                expected.add(key)
        check(refs==expected, 'Unsupported model references in '+xml.name+': '+', '.join(sorted(refs ^ expected)))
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
        original=list(ET.parse(folder/name).iter('LOD'))
        result=list(ET.parse(target/name).iter('LOD'))
        check(len(original)==len(result),'LOD count changed')
        for before,after in zip(original,result):
            attrs=dict(before.attrib)
            source=attrs['ModelFile']
            for graph in graphs:
                if source.casefold()==graph.name.casefold():
                    attrs['ModelFile']=graph.name.replace('_TU154M_', '_FL7_TU154M_')
                    check((target/attrs['ModelFile']).is_file(),'Missing generated model')
            check(attrs==after.attrib,'LOD references or thresholds changed: '+source)
    print('PASS   %d exterior and %d cockpit visibility rules'%(len(bind[0]),len(bind[1])))
    appdir=out/APP/'html_ui/efb_ui/efb_apps/Frosty154'
    appdir.mkdir(parents=True)
    shutil.copyfile(ROOT/'Frosty154.js',appdir/'Frosty154.js')
    common=dict(creator='IKI_SIMOPS',manufacturer='IKI_SIMOPS',package_version=VERSION,minimum_game_version='1.9.24',release_notes={'neutral':{'LastUpdate':'','OlderHistory':''}})
    package(out/APP,dict(common,title='Frosty154 EFB',content_type='MISC',dependencies=[]))
    package(out/NEW,dict(common,title='Frosty154 Tu-154M snow and glass',content_type='AIRCRAFT',dependencies=[dict(name=base.name,package_version='0.10.0')],package_order_hint='CUSTOM_SIMOBJECTS',export_type='Community'))
    verify(out)



