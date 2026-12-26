import beads
import blade
from html import escape
import re,xml.etree.ElementTree as ET
# A shared simulation-time gate prevents double integration when both model views are loaded.
CODE="""
(E:ABSOLUTE TIME, seconds) (L:FL5_T, Number) - abs 0.49 >= if{
 (E:ABSOLUTE TIME, seconds) (L:FL5_T, Number) - 0 max 2 min (>L:FL5_DT, Number)
 (L:FL9_INIT, Number) 0 == if{
  0 (>L:FL5_LEFT, Number) 0 (>L:FL5_MAN_S, Number) 0 (>L:FL5_MAN_G, Number)
  0 (>L:FL5_SNOW, Number) 0 (>L:FL5_GLASS, Number) 0 (>L:FL9_LAST, Number) 1 (>L:FL9_INIT, Number)
 }
 (E:ABSOLUTE TIME, seconds) (>L:FL5_T, Number)
 (E:ABSOLUTE TIME, seconds) (>L:FL9_BEAT, Number)
 (A:AMBIENT TEMPERATURE, Celsius) 0 < (A:AMBIENT PRECIP STATE, Mask) 8 & 0 > and (>L:FL5_FALL, Number)
 (L:T154_elec_bus27_volt_left, Number) 20 >
 (L:T154_elec_bus36_volt_left, Number) 29 >
 (L:T154_anim_gpu_work, Number) 0 > (L:T154_switchers_eng_gpu_on, Number) 0 > and or
 (L:T154_gauges_eng_bus115_freq, Number) 350 > or and (>L:F15_POWER, Number)
 (A:AMBIENT PRECIP RATE, Millimeters of water) 0 max 12 min 0.012 * 0.026 + (>L:F12_INTENSITY, Number)
 (A:AMBIENT TEMPERATURE, Celsius) -35 max 0 min 0.012 * 1.20 + (>L:F12_POWER, Number)
 (A:SIM ON GROUND, Bool) if{
  (L:FL9_LAST, Number) 5 == (L:FSDT_GSX_DEICING_STATE, Number) 6 == and if{
   1200 (>L:FL5_LEFT, Number) 0 (>L:FL5_MAN_S, Number) 0 (>L:FL5_MAN_G, Number)
  } els{
   (L:FL5_LEFT, Number) (L:FL5_DT, Number) - 0 max (>L:FL5_LEFT, Number)
  }
  (L:FSDT_GSX_DEICING_STATE, Number) (>L:FL9_LAST, Number)
 } els{ 0 (>L:FL9_LAST, Number) 0 (>L:FL5_LEFT, Number) }
 (L:FL5_LEFT, Number) 0 != if{
  0 (>L:FL5_SNOW, Number) 0 (>L:FL5_GLASS, Number)
 } els{
 (L:FL5_MAN_S, Number) 0 == if{
  (L:FL5_FALL, Number) (A:SIM ON GROUND, Bool) and (A:AIRSPEED TRUE, Knots) 45 < and if{
    (L:FL5_MIN_S, Number) 0 > if{ 100 (L:FL5_MIN_S, Number) 60 * / } els{ (L:F12_INTENSITY, Number) } (>L:FL5_RATE, Number)
  } els{
    (A:AIRSPEED TRUE, Knots) 55 > if{ -5 } els{ (A:AMBIENT TEMPERATURE, Celsius) 0 > if{ -0.16 } els{ 0 } } (>L:FL5_RATE, Number)
  }
  (L:FL5_SNOW, Number) (L:FL5_RATE, Number) (L:FL5_DT, Number) * + 0 max 100 min (>L:FL5_SNOW, Number)
 }
 (L:FL5_MAN_G, Number) 0 == if{

   (L:FL5_FALL, Number) if{ (L:FL5_MIN_G, Number) 0 > if{ 100 (L:FL5_MIN_G, Number) 60 * / } els{ (L:F12_INTENSITY, Number) 1.3 * 0.015 + } }
   els{ (A:AMBIENT TEMPERATURE, Celsius) 0 > if{ -0.19 } els{ 0 } }
  (>L:FL5_GROW, Number)
  (L:FL5_GLASS, Number) (L:FL5_GROW, Number) (L:FL5_DT, Number) * + 0 max 100 min (>L:FL5_GLASS, Number)
 }
 }
}
"""
# Separate windshield state from the weather/EFB target. Keep one integration
# clock for both views so loading the cockpit does not double the heat rate.
# Shared heat history limits the amount of melt to the snow/ice that was
# physically present before heating. Blade movement never erases solid ice.
def windshield():
    out=["""
 (L:T154_gauges_airbleed_air_flow_1, Number) (L:T154_gauges_airbleed_air_flow_2, Number) max 1 >
 (L:T154_switchers_airbleed_ground_cond_on, Number) 0 > (A:SIM ON GROUND, Bool) and or
 (L:T154_switchers_airbleed_heat_close, Number) 0 == and
 (L:T154_switchers_airbleed_cockpit_mode_set, Number) 0 > and
 (L:F15_POWER, Number) and (>L:F15_AIR, Number)
 (L:F15_AIR, Number) if{
   (L:T154_switchers_airbleed_cockpit_temp_set, Number) 15 max 25 min 0.018 *
   (A:AMBIENT TEMPERATURE, Celsius) -35 max 0 min 0.005 * + 0.07 max
   (L:FL5_DT, Number) * (L:F15_WARM, Number) + 100 min
 } els{
   (L:F15_WARM, Number) (L:FL5_DT, Number) (L:FL5_FALL, Number) if{ 0.18 } els{ 0.06 } * - 0 max
 } (>L:F15_WARM, Number)
 (L:FL5_GLASS, Number) (L:F15_WARM, Number) - 0 max (>L:FL5_SIDE, Number)
 (L:FL5_GLASS, Number) 0 > (L:FL5_SIDE, Number) 0 == and (>L:F15_RIM, Number)
 """]
    for side,number in [('L',1),('C',2),('R',3)]:
        out.append(f'(L:F12_FILM_{side}, Number) (L:FL5_DT, Number) - 0 max (>L:F12_FILM_{side}, Number)')
        out.append(f"""
 (L:T154_switchers_ovhd_window_heat_{number}, Number) abs 0.5 > (L:F15_POWER, Number) and (>L:F11_HEAT_{side}, Number)
 (L:T154_switchers_ovhd_window_heat_{number}, Number) 0 > (A:SIM ON GROUND, Bool) 0 == and (L:F11_HEAT_{side}, Number) and (>L:F15_HIGH_{side}, Number)
 (L:F11_WARM_{side}, Number) (>L:F12_PREHEAT_{side}, Number)
 (L:F11_HEAT_{side}, Number) if{{
  (L:F11_WARM_{side}, Number) (L:FL5_DT, Number) (L:F12_POWER, Number) * (L:F15_HIGH_{side}, Number) if{{ 1.8 * }} + 100 min
 }} els{{
  (L:F11_WARM_{side}, Number) (L:FL5_FALL, Number) if{{ (L:FL5_DT, Number) (L:F12_INTENSITY, Number) * 1.6 * - 0 max }}
 }} (>L:F11_WARM_{side}, Number)
 (L:FL5_GLASS, Number) 0 > if{{
   (L:FL5_GLASS, Number) (L:F11_WARM_{side}, Number) - 0 max
   (L:F11_WARM_{side}, Number) 0 > if{{ 0.1 max }}
 }} els{{ 0 }} (>L:F11_ICE_{side}, Number)
 (L:FL5_SNOW, Number) (L:F11_WARM_{side}, Number) 1.6 * - 0 max (>L:F11_LOOSE_{side}, Number)
 (L:F11_HEAT_{side}, Number)
 (L:FL5_SNOW, Number) (L:F12_PREHEAT_{side}, Number) 1.6 * - 0.2 >
 (L:FL5_GLASS, Number) (L:F12_PREHEAT_{side}, Number) - 0.2 > or and
 (>L:F12_MELT_{side}, Number)
 (L:FL5_LEFT, Number) 0 > (L:FL5_GLASS, Number) (L:FL5_SNOW, Number) + 0 <= (L:F11_HEAT_{side}, Number) 0 == and or if{{
    0 (>L:F12_RUN_{side}, Number) 0 (>L:F12_FILM_{side}, Number)
    0 (>L:F12_WIPED_{side}, Number) 0 (>L:F11_CLEAR_{side}, Number)
 }} els{{
    (L:F12_MELT_{side}, Number) if{{
      (L:F12_RUN_{side}, Number) 12 > if{{ 12 }} els{{
        (L:F12_RUN_{side}, Number) (L:FL5_DT, Number) (L:F12_POWER, Number) * 0.18 * + 12 min
      }} (>L:F12_RUN_{side}, Number)
    }} els{{
      (L:F12_RUN_{side}, Number) 0 > if{{
        (L:F12_RUN_{side}, Number) 12 max (L:FL5_DT, Number) 0.25 * +
        (>L:F12_RUN_{side}, Number)
        (L:F12_RUN_{side}, Number) 16 > if{{ 0 (>L:F12_RUN_{side}, Number) }}
      }}
    }}
 }}
""")
    return ''.join(out)+' (L:F11_HEAT_L, Number) (L:F11_HEAT_C, Number) or (L:F11_HEAT_R, Number) or (>L:FL5_HEAT, Number)'

def drops(side,offset=None):
    if offset is None:return " ".join(drops(side,i) for i in beads.zones(side) if i%4==0)
    return f"""
 (E:ABSOLUTE TIME, seconds) (L:F14_T_{side}_{offset}, Number) - abs 0.04 >= if{{
 (E:ABSOLUTE TIME, seconds) (L:F14_T_{side}_{offset}, Number) - 0 max .25 min (>L:F14_DT, Number)
 (E:ABSOLUTE TIME, seconds) (>L:F14_T_{side}_{offset}, Number)
 """+''.join(beads.clock(side,i) for i in range(offset,offset+4))+' }'

def motion():
    return """(E:ABSOLUTE TIME, seconds) (L:F11_TIME, Number) - abs 0.001 >= if{
 (E:ABSOLUTE TIME, seconds) (L:F11_TIME, Number) - 0 max 2 min (>L:F11_DT, Number)
 (E:ABSOLUTE TIME, seconds) (>L:F11_TIME, Number)
"""+''.join(f"""
 (L:T154_anim_wiper_angle_{w}, Number) 0 max 62 min (>L:F13_POS_{s}, Number)
 (L:F13_POS_{s}, Number) (L:F11_PREV_{s}, Number) - abs 0.001 > (L:F11_READY, Number) 1 == and
 if{{ 0.2 }} els{{ (L:F11_MOTION_{s}, Number) (L:F11_DT, Number) - 0 max }} (>L:F11_MOTION_{s}, Number)
 (L:F13_POS_{s}, Number) (L:F11_PREV_{s}, Number) min (>L:F13_MIN_{s}, Number)
 (L:F13_POS_{s}, Number) (L:F11_PREV_{s}, Number) max (>L:F13_MAX_{s}, Number)
 (L:F13_POS_{s}, Number) (>L:F11_PREV_{s}, Number)
""" for s,w in [('L','left'),('R','right')])+ ' 1 (>L:F11_READY, Number) }'

def segment(s,i):
    k=s+str(i)
    mid=(i+.5)*blade.LIMIT/blade.COUNT
    return f"""
 (E:ABSOLUTE TIME, seconds) (L:F13_T_{k}, Number) - abs 0.001 >= if{{
 (E:ABSOLUTE TIME, seconds) (>L:F13_T_{k}, Number)
 (L:FL5_LEFT, Number) 0 > (L:FL5_GLASS, Number) (L:FL5_SNOW, Number) + 0 <= (L:F11_HEAT_{s}, Number) 0 == and or if{{
  0 (>L:F13_CLEAR_{k}, Number) 0 (>L:F13_FILM_{k}, Number) 0 (>L:F13_WET_{k}, Number)
 }} els{{
  (L:F13_FILM_{k}, Number) (L:F11_DT, Number) (A:AIRSPEED TRUE, Knots) 0 max 0.025 * 1 + * - 0 max (>L:F13_FILM_{k}, Number)
  (L:F12_RUN_{s}, Number) 0 <= if{{ 0 (>L:F13_WET_{k}, Number) }}
  (L:F11_MOTION_{s}, Number) 0 > (L:F13_MIN_{s}, Number) {mid} <= and (L:F13_MAX_{s}, Number) {mid} >= and if{{
   (L:F11_LOOSE_{s}, Number) (>L:F13_CLEAR_{k}, Number)
   (L:F12_RUN_{s}, Number) 0 > (L:F13_WET_{k}, Number) 0 == and (L:F14_DROP_{k}, Number) 0 > or if{{
    1 (>L:F13_WET_{k}, Number) 0.6 (>L:F13_FILM_{k}, Number) 0.6 (>L:F12_FILM_{s}, Number)
    -{round(.5+(i*17%29)*.06,2)} (>L:F14_DROP_{k}, Number)
   }}
  }} els{{
   (L:F13_CLEAR_{k}, Number) 0 > if{{
    (L:F13_CLEAR_{k}, Number) (L:F11_LOOSE_{s}, Number) min
    (L:FL5_FALL, Number) if{{ (L:F11_DT, Number) (L:FL5_RATE, Number) 0 max (L:F12_INTENSITY, Number) max * - 0 max }}
    (>L:F13_CLEAR_{k}, Number)
   }}
  }}
 }}
 (L:F13_WET_{k}, Number) if{{ 0 }} els{{ (L:F12_RUN_{s}, Number) }} (>L:F13_FLOW_{k}, Number)
 (L:F11_LOOSE_{s}, Number) (L:F13_CLEAR_{k}, Number) - 0 max (>L:F13_TRACE_{k}, Number)
}}
"""

CODE=CODE.rstrip()[:-1]+windshield()+'\n}\n'


def patch(source,bindings,inside,ice_nodes):
    text=source.read_text(encoding='utf-8-sig')
    # Suppress the overlapping native translucent patches in the generated copy.
    if not inside:
        pat=r'(<Component\b[^>]*Node="snow_on_fuse_m\d+"[^>]*>\s*<UseTemplate[^>]*>\s*<VISIBILITY_CODE>)[^<]*(</VISIBILITY_CODE>)'
        text,n=re.subn(pat,lambda m:m[1]+'0'+m[2],text)
        if n!=15 or 'T154X_sim_custom_t154gnd_snow_fuse' in text:
            raise ValueError('Unrecognized original Tu-154M snow logic')
    # Only redirect models built by Frosty154. Keep native lower cabin LODs.
    def redirect(match):
        name=match[2]
        if inside and not name.lower().startswith('x0_'):
            return match[0]
        return match[1]+name[:2].lower()+'_FL7_TU154M_2024_'+('interior' if inside else 'ext')+'.gltf'
    text=re.sub(r"""(\bModelFile\s*=\s*["'])(x[0-6]_TU154M_2024_(?:interior|ext)\.gltf)(?=["'])""",redirect,text,flags=re.I)
    prefix='INT' if inside else 'EXT'
    parts=['<Component ID="FL5_'+prefix+'_WEATHER"><Update Frequency="2">'+escape(CODE)+'</Update></Component>']
    parts.append('<Component ID="F11_'+prefix+'_BLADES"><Update Frequency="60">'+escape(motion())+'</Update></Component>')
    for side in 'LCR':
        for offset in range(0,len(beads.zones(side)),4):
            parts.append(f'<Component ID="F14_{prefix}_{side}_{offset}"><Update Frequency="15">{escape(drops(side,offset))}</Update></Component>')
    for side in 'LR':
        for i in range(blade.COUNT):
            parts.append(f'<Component ID="F13_{prefix}_{side}{i}"><Update Frequency="60">{escape(segment(side,i))}</Update></Component>')
    for name,(kind,j) in sorted(bindings.items()):
        x='(L:FL5_'+kind+', Number)'
        test=f'(E:ABSOLUTE TIME, seconds) (>L:FL6_{kind}_VIS, Number) {x} {round((j-1)*100/15,5)} > {x} {round(j*100/15,5)} <= and'
        if kind=='SIDERIM':test='(L:F15_RIM, Number) 0 >'
        elif kind.startswith('DROP_'):
            v='(L:F14_'+kind+', Number)'
            test=f'{v} {j-1} > {v} {j} <= and (L:FL5_LEFT, Number) 0 == and'
        elif kind.startswith('F11_'):
            _,mode,side=kind.split('_')
            x=f'(L:F11_{"ICE" if mode=="RIM" else mode}_{side}, Number)'
            if mode in ('TRACE','FLOW','FILM'):
                v=f'(L:F13_{mode}_{side.split("P")[0]}, Number)'
                step=.075 if mode=='FILM' else 1 if mode=='FLOW' else 100/15
                test=f'{v} {round((j-1)*step,5)} > {v} {round(j*step,5)} <= and'
            elif mode=='RIM':test=f'{x} 0 > {x} 0.11 <= and'
            elif mode in ('RUN','FLOW','FILM'):
                step=.075 if mode=='FILM' else 1
                v=f'(L:F12_{mode}_{side}, Number)'
                test=f'{v} {(j-1)*step} > {v} {j*step} <= and'
            else:
                low=0.11 if mode=='ICE' and j==1 else round((j-1)*100/15,5)
                test=f'{x} {low} > {x} {round(j*100/15,5)} <= and'
        parts.append(f'<Component ID="VIS_{name}" Node="{name}"><UseTemplate Name="ASOBO_GT_Visibility_Code"><VISIBILITY_CODE>{escape(test)}</VISIBILITY_CODE></UseTemplate></Component>')
    if not inside:
        for node in ice_nodes:
            parts.append(f'<Component ID="FL5_OEM_{node}" Node="{node}"><UseTemplate Name="ASOBO_GT_Visibility_Code"><VISIBILITY_CODE>(L:FL5_LEFT, Number) 0 == (L:FL5_MAN_S, Number) 0 == (A:SIM ON GROUND, Bool) ! or and</VISIBILITY_CODE></UseTemplate></Component>')
    if text.count('</Behaviors>')!=1:raise ValueError('Unexpected XML')
    out=text.replace('</Behaviors>','\n'.join(parts)+'\n</Behaviors>').encode()
    ET.fromstring(out)
    return out



