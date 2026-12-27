"""Starting work list: what the owner already said about the car. Applied once, on an empty database."""
import json,re
R='/home/claude/e46/'; cat=json.load(open(R+'data/catalog.json')); P=[(d,p) for c in cat['categories'] for d in c['diagrams'] for p in d['parts']]; S=[]; done=set()
def add(diagram,rx,status,prio,note,side=None,n=1):
    hit=[p for d,p in P if d['id']==diagram and re.search(rx,p['name'].lower()) and (side is None or p['side']==side)][:n]; assert hit,(diagram,rx)
    for p in hit:
        if p['id'] in done: continue
        done.add(p['id']); S.append({'part_id':p['id'],'status':status,'priority':prio,'note':note}); print(status,prio,p['id'],p['name'],p['side'] or '',p['oem'])
add('31-wishbone',r'fcab bracket set.*66','todo',3,'Plan: Meyle HD 300 311 2604/HD. RealOEM changes this part in 07/1999, the month the car was built, so measure the bracket bore (66 mm or the early size) before ordering.')
add('31-swaybar',r'end link \(','todo',2,'Both sides, same number.'); add('31-swaybar',r'flange nut m10','todo',2,'New nuts with the end links.')
add('32-tierod',r'^tie rod, complete','todo',2,'Changing both. Needs a wheel alignment afterwards.',n=2); add('32-tierod',r'bellows','todo',1,'One per side while the tie rods are off.')
add('26-guibo',r'guibo /','todo',2,'Do it together with the shifter bushings.'); add('26-guibo',r'guibo bolt','todo',2,'New bolts with the guibo.'); add('26-guibo',r'guibo self','todo',2,'New nuts with the guibo.'); add('26-guibo',r'centring','todo',1,'Cheap while the propshaft is down.')
add('25-linkage',r'bushing','ordered',2,'Shifter bushing kit already bought. Fit with the guibo.')
add('21-clutch',r'clutch kit, 228 mm$','watch',2,'Squeaky pedal, engagement point feels off. Slip test Dec 2026: does not slip. Not decided yet.'); add('11-flywheel',r'dual-mass','watch',2,'Suspected dual-mass flywheel wear. A shop would do it together with the clutch.')
add('22-engine',r'^engine mount(?!.*shield)','watch',1,'Considering.'); add('22-gearbox',r'gearbox mount set','watch',1,'Considering. Easy to do with the guibo.'); add('33-bushings',r'diff bushing','watch',1,'Considering.',n=2)
for s in('fr','rr'): add('51-regulator-'+s,r'^electric window regulator','todo',2,'Window not working. Check whether it is the motor or the regulator before ordering.')
for s in('fr','rr'): add('51-regulator-'+s,r'window motor','watch',2,'The other suspect for the dead window: test for 12 V at the plug first.')
custom=[{'id':'custom/1','zone':'shifter-linkage','name':'Short shifter','oem':None,'qty':1,'side':None,'notes':'Already bought. Fit with the shifter bushings and guibo.'}]
S.append({'part_id':'custom/1','status':'ordered','priority':2,'note':''})
json.dump({'car':{'km':289820,'paint':'#0b0b0d'},'part_states':S,'custom_parts':custom,'pins':[]},open(R+'data/seed.json','w'),ensure_ascii=False,indent=1)
