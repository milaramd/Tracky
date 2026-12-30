"""Links every 3D node to its catalogue rows -> static/models/models.json"""
import json,re,os,shutil
R=os.environ.get('MODEL_ROOT',os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'; cat=json.load(open(R+'data/catalog.json')); nodes=[]
for f in('body','mech'):
    shutil.copy(R+f'assets/{f}.glb',R+f'static/models/{f}.glb')
    for z,v in json.load(open(R+f'assets/{f}_manifest.json'))['zones'].items(): nodes+=[n for n in v['nodes']]
group=lambda z:re.sub(r'^(headlight|fog|mirror|taillight|quarter)-[lr]$',r'\1',re.sub(r'^(door-[fr]|fender-f)[lr]$',r'\1',z))
rows={}
for c in cat['categories']:
    for d in c['diagrams']:
        for p in d['parts']: rows.setdefault(group(p.get('zone',d['zone'])),[]).append((d,p))
ALL=[x for v in rows.values() for x in v]
EXTRA={'sensors':['exhaust-front','engine-block','radiator','vanos','oil-filter','sump'],'glass-side':['grille','windscreen'],'windscreen':['grille'],'brake-lines':['brake-booster'],'belts':['engine-block'],'hub-rear':['hub-front'],'floor':['underbody-shield','fender-f','strut-front'],'cabin-filter':['windscreen','hood'],'cylinder-head':['engine-block'],'door-f':['locks'],'door-r':['locks'],'shifter-linkage':['shifter'],'control-arm-front':[],'bumper-front':['fog','grille']}
# node stem -> what the row must (and must not) say. Order matters: best row first.
RULES={
 'shifter__knob':r'^shift knob, leather, 5-speed, black$', 'shifter__boot':r'^shift boot, imitation leather, black$',
 'pedals__clutch':r'^clutch pedal$', 'pedals__brake':r'^brake pedal$',
 'seatbelts__front':r'^upper belt, front', 'speakers__front':r'^broadband speaker', 'radio__face':r'^radio bmw business',
 'control-arm-front__arm':r'control arm repair kit|control arm without','control-arm-front__bracket':r'fcab bracket set','control-arm-front__bushing-rear':r'fcab bracket set.*66|fcab bracket set|fcab bushing','control-arm-front__ball-joint':r'control arm repair kit|self-locking nut',
 'tie-rod__inner':r'^tie rod, complete','tie-rod__outer':r'outer ball joint','tie-rod__boot':r'bellows','steering-rack__housing':r'rack','steering-rack__column-joint':r'joint',
 'swaybar-front__bar':r'^sway bar d','swaybar-front__bracket':r'sway bar bracket','swaybar-front__bushing':r'sway bar bushing','swaybar-front__end-link':r'end link \(','swaybar-rear__bar':r'(sway|stabili[sz]er).*bar(?!.*(bush|brack))|^stabili[sz]er','swaybar-rear__bracket':r'bracket','swaybar-rear__bushing':r'bushing|rubber mount','swaybar-rear__end-link':r'link|swing support',
 'propshaft__guibo':r'guibo / flex','propshaft__guibo-bolts':r'guibo bolt|guibo self','propshaft__centre-bearing':r'centre bearing with','propshaft__clamping-sleeve':r'threaded ring','propshaft__shaft':r'^propshaft, manual',
 'clutch__flywheel':r'dual-mass','clutch__pressure-plate':r'clutch kit|pressure plate','clutch__disc':r'clutch kit','clutch__release-bearing':r'release bearing','clutch__release-lever':r'release fork','clutch__slave-cylinder':r'slave|output cylinder','clutch__hydraulic-line':r'hose|line|pipe',
 'brake-front__disc':r'disc 286|brake disc','brake-rear__disc':r'brake disc','brake-front__pads':r'pads?\b','brake-rear__pads':r'pads?\b','brake-front__caliper':r'caliper','brake-rear__caliper':r'caliper','brake-front__carrier':r'carrier|bracket','brake-rear__carrier':r'carrier|bracket','brake-front__dust-shield':r'backing|protection','brake-rear__dust-shield':r'backing|protection','brake-front__wear-sensor':r'wear|sensor','brake-rear__wear-sensor':r'wear|sensor',
 'trailing-arm__arm':r'trailing arm(?!.*(bush|bolt|kit))|trailing arm','trailing-arm__rtab-bushing':r'rtab|bushing|rubber mount','trailing-arm__rtab-bracket':r'bracket|console',
 'control-arm-rear__lower':r'lower','control-arm-rear__upper':r'upper','control-arm-rear__bushings':r'bushing|ball joint|rubber','control-arm-rear__bolts':r'bolt|screw',
 'diff__housing':r'^differential|^rear differential|diff.*3[.,]45','diff__bushing':r'bushing|rubber mount','diff__output-seal':r'output.*seal|seal.*output|shaft seal','diff__drain-plug':r'plug','diff__fill-plug':r'plug','diff__rear-cover':r'cover','diff__input-flange':r'input|flange',
 'halfshaft__shaft':r'output shaft|halfshaft','halfshaft__boot':r'boot|bellows','halfshaft__collar-nut':r'nut',
 'gearbox-mount__mount':r'mount','gearbox-mount__crossmember':r'cross','engine-mount__mount':r'mount(?!.*bracket)','engine-mount__bracket':r'bracket|support',
 'shifter-linkage__joint':r'joint','shifter-linkage__carrier-bushing':r'bushing|bearing|mount','shifter-linkage__carrier':r'carrier|arm|bracket','shifter-linkage__selector-rod':r'rod','shifter-linkage__lever-ball':r'lever',
 'gearbox__case':r'gearbox|transmission','gearbox__bellhousing':r'housing','gearbox__output-flange':r'flange','gearbox__reverse-switch':r'switch','gearbox__drain-plug':r'plug','gearbox__fill-plug':r'plug',
 'exhaust-front__manifold-gasket':r'gasket','exhaust-front__manifold':r'manifold(?!.*gasket)','exhaust-mid__resonator':r'silencer','exhaust-mid__rubber-mounts':r'rubber|hanger','exhaust-mid__clamp':r'clamp','exhaust-mid__flange-gasket':r'gasket|seal','exhaust-rear__silencer':r'silencer','exhaust-rear__rubber-mount':r'rubber|hanger','exhaust-rear__tips':r'silencer|tip',
 'fuel-tank__pump':r'pump','fuel-tank__sender':r'sender|level','fuel-tank__filter':r'fuel filter','fuel-tank__tank':r'^(plastic )?(fuel )?tank','fuel-tank__straps':r'strap','fuel-tank__filler-neck':r'filler',
 'strut-front__shock':r'(strut|shock)(?!.*(kit|nut))','strut-front__spring':r'spring(?!.*pad)','strut-front__top-mount':r'top mount|support bearing','strut-front__bump-stop':r'bump|damper','shock-rear__shock':r'shock absorber|rear shock','shock-rear__top-mount':r'top mount|mount','spring-rear__spring':r'spring(?!.*pad)','spring-rear__pad':r'pad',
 'hub-front__bearing':r'hub|bearing','hub-front__knuckle':r'knuckle|bearing','hub-front__abs-sensor':r'abs|sensor|pulse','hub-rear__bearing':r'bearing','hub-rear__hub':r'hub|flange','hub-rear__abs-sensor':r'sensor|abs','handbrake__shoes':r'shoe','handbrake__cable':r'cable','handbrake__lever':r'lever',
 'subframe-rear__carrier':r'carrier|subframe','subframe-rear__bushing':r'bushing|rubber mount','subframe-rear__bolts':r'bolt|screw','subframe-rear__push-rod':r'push rod|strut|bracket','subframe-front__crossmember':r'front axle support','sump__pan':r'oil (pan|sump)|^sump','sump__drain-plug':r'plug','sump__dipstick':r'dipstick',
 'wheel__cap':r'cap','wheel__bolts':r'bolt','valve-cover__gasket':r'gasket','valve-cover__cover':r'(valve|head) cover','valve-cover__oil-cap':r'cap','ignition__coil':r'coil','ignition__spark-plug':r'^spark plug(?!.*(socket|boot|conn))','injectors__injector':r'injector|injection valve','injectors__fuel-rail':r'rail|pipe',
 'water-pump__pump':r'water pump','water-pump__thermostat':r'thermostat','water-pump__pulley':r'pulley','belts__main-belt':r'belt(?!.*(tension|a/?c))','belts__ac-belt':r'a/?c.*belt|belt','belts__tensioner-main':r'tensioner','belts__tensioner-ac':r'a/?c.*tension|tension','belts__crank-damper':r'damper|pulley',
 'radiator__radiator':r'^radiator','radiator__hose':r'hose','radiator__electric-fan':r'fan','radiator__fan-shroud':r'shroud|frame|fan','expansion-tank__tank':r'expansion tank','expansion-tank__cap':r'cap','expansion-tank__level-sensor':r'sensor|switch','expansion-tank__bleed-screw':r'bleed|vent','expansion-tank__hose':r'hose',
 'vanos__unit':r'vanos.*unit|adjust','vanos__solenoid':r'solenoid|magnet','vanos__oil-line':r'oil (line|pipe)|pressure','intake__disa-valve':r'disa|adjuster','intake__gaskets':r'gasket','intake__manifold':r'intake manifold','airbox__filter':r'(air filter element|filter insert|air filter)','airbox__maf':r'mass','airbox__intake-boot':r'boot|bellows','airbox__housing':r'housing|air filter',
 'throttle__body':r'throttle','throttle__idle-control-valve':r'idle','throttle__gasket':r'gasket|ring|seal','ccv__separator':r'separator','ccv__vent-hose':r'vent|hose','ccv__return-pipe':r'return','ccv__connecting-line':r'connect',
 'sensors__camshaft':r'cam','sensors__crankshaft':r'crank','sensors__knock':r'knock','sensors__lambda-pre':r'11781742050|(lambda|oxygen).*(pre|front|before)|lambda|oxygen','sensors__lambda-post':r'lambda.*(after|post|monitor)|oxygen.*(after|post)|lambda|oxygen','sensors__coolant-temp':r'coolant|temperature','sensors__oil-level':r'oil.*level',
 'power-steering__pump':r'pump','power-steering__reservoir':r'reservoir|oil carrier','power-steering__hoses':r'hose|pipe','power-steering__pulley':r'pulley','brake-booster__booster':r'booster','brake-booster__master-cylinder':r'master','brake-booster__reservoir':r'reservoir','brake-booster__vacuum-hose':r'vacuum|hose','brake-lines__hose-front':r'hose','brake-lines__hose-rear':r'hose','brake-lines__pipe':r'pipe|line','brake-lines__abs-unit':r'hydraulic unit|abs',
 'oil-filter__cap':r'cap|cover','oil-filter__housing':r'housing','oil-filter__pressure-switch':r'switch','ac__compressor':r'compressor','ac__condenser':r'condenser','ac__drier':r'dr[iy]er','heatshield__':r'heat|insul|shield','underbody-shield__':r'splash|shield|underbody',
 'mirror-__glass':r'mirror glass|glass','mirror-__housing':r'cover|housing|mirror','taillight-__lens':r'(rear|tail) light','headlight-__lens':r'headlight','fog-__lens':r'fog','indicator__front':r'(front|turn).*(indic|signal|light)|indicator','indicator__side':r'side|additional','bumper-front__cover':r'(bumper).*(cover|panel|trim)|trim.*primed|bumper','bumper-front__lower-grille':r'grill','bumper-front__moulding':r'mould|strip|impact','bumper-rear__cover':r'(bumper).*(cover|panel|trim)|trim.*primed|bumper','bumper-rear__moulding':r'rubber strip','grille__kidney':r'grill|kidney','door-f__handle':r'handle','door-__strip':r'mould|strip','door-__panel':r'^(front|rear)? ?door\b','hood__panel':r'^(hood|bonnet|engine hood)','trunk__lid':r'^(trunk|boot) lid','fender-f__panel':r'fender|side panel','quarter-__panel':r'quarter|side (panel|frame)','quarter-__fuel-flap':r'flap','windscreen__glass':r'windscreen|windshield','rear-window__glass':r'rear window','glass-side__f':r'(front).*(door|side).*(glass|window)|door window','glass-side__r':r'rear.*door.*(glass|window)','glass-side__q':r'fixed|quarter|triang','badges__front':r'badge|emblem','badges__rear':r'badge|emblem','steering-wheel__wheel':r'steering wheel','cluster__gauges':r'cluster|instrument','seats__':r'seat','wipers__arms':r'wiper arm|wiper blade',
 'belts__crank-damper':r'vibration damper','belts__main-belt':r'6pk','belts__ac-belt':r'5pk','belts__tensioner-ac':r'tensioner, a/c','belts__tensioner-main':r'belt tensioner, hydraulic, complete|tensioner pulley',
 'sensors__lambda-pre':r'before catalyst','sensors__lambda-post':r'after catalyst','sensors__coolant-temp':r'coolant','diff__rear-cover':r'cover, rear|housing cover|differential, ratio','diff__input-flange':r'input seal|shaft seal 45|input shaft seal|shaft seal, input','trunk__lid':r'^trunk lid(?!.*(hinge|seal|grip|lock|strut|spring|handle|stop))|^boot lid','brake-booster__booster':r'^brake booster','brake-booster__reservoir':r'reservoir(?!.*(plug|cap))','power-steering__reservoir':r'^(oil |fluid )?reservoir|oil carrier|expansion',
 'brake-lines__abs-unit':r'hydraulic unit|^abs unit|abs/asc.*unit','brake-lines__pipe':r'^brake pipe|pipe(?!.*hose)','trailing-arm__rtab-bushing':r'(trailing arm|rtab).*(bushing|rubber)|bushing|rubber','handbrake__shoes':r'brake shoes?(?!.*spring)|shoes','clutch__slave-cylinder':r'(slave|output) cylinder(?!.*(pipe|hose))','radiator__electric-fan':r'(electric|auxiliary|suction).*fan|fan','mirror-__housing':r'heated mirror|mirror cap','mirror-__glass':r'^mirror glass, heated','heatshield__tunnel':r'heat shield, tunnel','heatshield__rear-silencer':r'heat shield, rear','heatshield__front-floor':r'heat shield, front',
 'exhaust-rear__rubber-mount':r'rubber|hanger','engine-mount__mount':r'^engine mount(?!.*shield)','alternator__alternator':r'^alternator','alternator__pulley':r'pulley|regulator','starter__starter':r'^starter','dme__control-unit':r'control unit|programmed','dme__box':r'control unit','battery__battery':r'^battery \d|^battery$','battery__cables':r'battery cable','battery__hold-down':r'hold-down','cabin-filter__element':r'^cabin filter','cabin-filter__housing':r'housing','cylinder-head__head':r'^cylinder head with','cylinder-head__gasket':r'head gasket','engine-block__timing-cover':r'timing case cover','engine-block__crank-seal-front':r'front crankshaft seal|crankshaft seal, front','engine-block__crankshaft-end':r'rear crankshaft seal','engine-block__block':r'gasket set, engine block',
 'glass-side__frame':r'window frame cover','glass-side__trim':r'window moulding','windscreen__cowl':r'windscreen cover \(cowl','windscreen__trim':r'upper cover','door-f__handle':r'handle','door-r__handle':r'handle','sill__panel':r'outer sill cover','steering-wheel__wheel':r'steering wheel','oil-filter__pressure-switch':r'pressure switch','expansion-tank__bleed-screw':r'bleed|vent','floor__liner-front':r'(liner|arch|wheel housing|cover, wheel)','ac__lines':r'hose|pipe','exhaust-mid__pipes':r'front silencer','exhaust-mid__rear-pipe':r'front silencer','wheel__wheel':r'styl','seats__front':r'seat','radiator__radiator':r'^radiator, manual gearbox, with a/c|^radiator',
 'exhaust-front__manifold-rear':r'manifold with catalyst, cyl. 4-6','strut-front__spring':r'coil spring','bumper-front__lower-grille':r'zzz','bumper-front__plate-holder':r'(licen|plate|number).*(holder|base|bracket)','gearbox__output-flange':r'output flange|flange',
 'valve-cover__cover-right':r'^coil cover','injectors__rail-cover':r'fuel rail cover','airbox__fan-cover':r'^intake duct','airbox__intake-snorkel':r'^intake duct|housing|air filter',
 'wipers__washer-tank':r'(^washer fluid tank|zzscrew)','wipers__washer-pump':r'(^washer pump|zzscrew)','cabin-filter__seal':r'^seal, filter housing|engine compartment seal','cabin-filter__cowl-panel':r'windscreen cover \(cowl',
 'cabin-filter__cable-duct':r'housing|filter cover','headlight-__housing':r'^headlight, ','dme__harness-box':r'control unit','dme__wiring-loom':r'control unit',
 'battery__jump-terminal':r'cover, b\+ base|cover for b\+ base','floor__strut-tower':r'reinforcement, strut tower',
 'exhaust-mid__front-silencers':r'front silencer','subframe-front__reinforcement-plate':r'reinforcement plate','floor__side-cover':r'^cover$',
}
out={}; miss=[]
for n in nodes:
    z,det=n.split('__'); m=re.search(r'-(fl|fr|rl|rr|l|r)$|^(fl|fr|rl|rr)$|^[frq](l|r)$',det); side=((m and (m[1] or m[2] or m[3]) or '')[-1:] or (z[-1] if group(z)!=z else '')).upper() or None
    stem=re.sub(r'-?(fl|fr|rl|rr|l|r)$','',det) if m else det; stem=re.sub(r'-(\d|front|rear)$',r'-\1',stem); g=group(z)
    keys=[k for k in RULES if (lambda kz,kd:(kz==z or kz==g or (kz.endswith('-') and kz[:-1]==g) or (kz=='door-' and g.startswith('door-'))) and stem.startswith(kd))(*k.split('__'))]
    if z in('wheel','tyre') and stem in('',):
        w=[p for d,p in rows.get(z,[]) if re.search(r'195/65' if z=='tyre' else r'styl\w* ?46\b.*6[.]5jx15',(p['name']+p['notes']).lower())]
        if w: out[n]=[p['id'] for p in w[:2]]
        else: miss.append(n)
        continue
    if not keys: miss.append(n); continue
    k=max(keys,key=len); cand=[]
    for alt in RULES[k].split('|') if '(' not in RULES[k] else [RULES[k]]:
        for d,p in rows.get(g,[])+[x for gg in EXTRA.get(g,[]) for x in rows.get(gg,[])]:
            if side and p['side'] and p['side']!=side: continue
            if re.search(alt,p['name'].lower()) or (p['oem'] and re.fullmatch(alt,p['oem'])):
                if not re.search(r'^(hex |torx |self-locking |fillister|screw|bolt|nut|washer|clip)',p['name'].lower()) or re.search('bolt|nut|screw',alt): cand.append(p)
    words=set(re.split('[-_]',det))|({'front'} if 'front' in z else {'rear'} if 'rear' in z else set())
    def clash(p):   # front/rear, upper/lower, inner/outer, intake/exhaust must not contradict the node
        w=set(re.findall('[a-z]+',p['name'].lower())); c=0
        for a,b in(('front','rear'),('upper','lower'),('inner','outer'),('intake','exhaust'),('input','output')):
            x=words&{a,b}
            if len(x)==1: o=({a,b}-x).pop(); c+= (o in w and not x&w)*2-(bool(x&w))
        return c
    # exact rows with a number first, then the matching side
    cand=list({p['id']:p for p in cand}.values()); cand.sort(key=lambda p:(max(0,clash(p)),p['conf']!='exact',p['oem'] is None,p['side']!=side if side else False,clash(p)))
    if cand: out[n]=[p['id'] for p in cand[:3]]
    else: miss.append(n)
files=[{'url':f'/models/{f}.glb?v={int(os.path.getmtime(R+f"static/models/{f}.glb"))}','bytes':os.path.getsize(R+f'static/models/{f}.glb')} for f in('body','mech')]
json.dump({'files':files,'nodes':out},open(R+'static/models/models.json','w'),indent=0)
print(len(nodes),'nodes,',len(out),'linked'); print('unlinked:',miss)
P={p['id']:p for _,p in ALL}
for n in out: print(n,'->',P[out[n][0]]['name'][:60],P[out[n][0]]['oem'])
