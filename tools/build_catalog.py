"""research/*.json -> data/catalog.json. RealOEM exact rows win; older rows for the same diagram or part are dropped."""
import json,re,sys,collections,pathlib
R=pathlib.Path('/home/claude/research'); OUT=pathlib.Path('/home/claude/e46/data/catalog.json')
files=['engine','driveline','chassis','body','gaps_a','gaps_b','gaps_c']
MG={'00':'Fluids and service kits','11':'Engine','12':'Engine electrics','13':'Fuel preparation','16':'Fuel supply','17':'Cooling','18':'Exhaust','21':'Clutch','22':'Engine and gearbox mounts','23':'Manual gearbox','25':'Gear shift','26':'Propshaft','31':'Front axle','32':'Steering','33':'Rear axle','34':'Brakes','35':'Pedals and handbrake','36':'Wheels','41':'Body panels','51':'Trim, glass and locks','52':'Seats','54':'Sunroof','61':'Electrical system','62':'Instruments','63':'Lights','64':'Heating and A/C','65':'Audio','72':'Seat belts and airbags'}
ZONES=set(re.findall(r"\['([a-z0-9-]+)', '",open('/home/claude/e46/static/app/zones.js').read()))
num=re.compile(r'^[0-9A-Z]{11}$'); letters=re.compile(r'\b(\d{4,}[A-Z][0-9A-Z]{4,})\b')
D=[]
for f in files:
    p=R/f'{f}.json'
    if not p.exists(): print('missing',f); continue
    for c in json.load(open(p))['categories']:
        for d in c['diagrams']: d['mg']=str(c['mg']).zfill(2); d['_f']=f; D.append(d)
log=collections.Counter()
gap={d.get('realoem') for d in D if d['_f'].startswith('gaps') and d.get('realoem')}
exact_all=collections.Counter(p['oem'] for d in D for p in d['parts'] if p.get('conf')=='exact' and p.get('oem'))
def drop(d,p):
    if p.get('conf')=='exact': return d['_f'] in('engine','driveline','chassis','body') and d.get('realoem') in gap
    if p.get('oem') and exact_all[p['oem']]: return True
    n=(p['name']+' '+(p.get('notes') or '')).lower(); f=d['_f']; i=d['id']
    if i in SUPERSEDED: return True
    if f=='chassis' and d['mg']=='36' and i!='36-tyres' and re.search(STYLES,n): return True
    if re.search('viscous|fan blade',n) and not p.get('oem'): return True
    if (i=='16-filter' and p.get('oem')=='13327512019') or (i=='25-lever' and re.search('knob|boot',n)): return True
    return False
SUPERSEDED={'18-manifold','18-shields','12-starter','12-dme','35-handbrake','34-booster','61-battery','62-cluster','65-audio','72-restraints','51-trunk-grip','52-seats'}
STYLES=r'styl\w*\s*(42|43|45|54|55|88|136|169|44|119|133|137|170|171|73|79|98|68)\b'
names={d['id'] for d in D if d['_f'].startswith('gaps')}
cats={}; ids=set(); seen_re=set()
for d in D:
    keep=[]
    for p in d['parts']:
        if d['id'] in SUPERSEDED and d['_f'].startswith('gaps'): pass
        elif drop(d,p): log['dropped '+d['_f']]+=1; continue
        o=p.get('oem'); 
        if o: o=re.sub(r'\s','',str(o)).upper()
        if not o:
            m=letters.search(p.get('notes') or '')
            if m and num.match(m[1]): o=m[1]; log['letters']+=1
        if o and not num.match(o): print('BAD',d['id'],o); o=None
        z=p.get('zone')
        if z and z not in ZONES: print('ZONE',z); z=None
        side=p.get('side') if p.get('side') in('L','R') else None
        q={'pos':str(p.get('pos') or ''),'name':p['name'].strip(),'oem':o,'qty':p.get('qty') if isinstance(p.get('qty'),int) else 1,'side':side,'notes':(p.get('notes') or '').strip(),'old_refs':[re.sub(r'\s','',str(x)) for x in p.get('old_refs') or []],'alt':[{'brand':a['brand'],'ref':str(a['ref'])} for a in p.get('alt') or [] if a.get('ref') and re.sub(r'\s','',str(a['ref'])).upper()!=(o or '')],'conf':p.get('conf','unverified'),'source':p.get('source')}
        if z and z!=d['zone']: q['zone']=z
        keep.append(q)
    if not keep: log['empty diagrams']+=1; continue
    if d['zone'] not in ZONES: print('DZONE',d['id'],d['zone'])
    i=re.sub(r'[^a-z0-9-]','-',d['id'].lower()); 
    while i in ids: i+='-b'
    ids.add(i); n={}
    for q in keep:
        k=re.sub(r'[^A-Za-z0-9]','',q['pos']) or 'x'; n[k]=n.get(k,0)+1; q['id']=f"{i}/{k}"+(f"-{n[k]}" if n[k]>1 else '')
    out={'id':i,'name':d['name'],'zone':d['zone'],'parts':keep}
    if d.get('realoem'): out['realoem']=d['realoem']; out['url']=f"https://www.realoem.com/bmw/enUS/showparts?id=AM11-EUR---E46-BMW-320i&diagId={d['realoem']}"
    cats.setdefault(d['mg'],[]).append(out)
car={'name':'BMW E46 320i','model':'3 Series E46 320i','body':'Sedan','type_code':'AM11','market':'EUR','engine':'M52TU, 2.0 six cylinder, 150 hp','gearbox':'Getrag S5D 250G, 5-speed manual','steering':'Left-hand drive','built':'July 1999'}
cat={'car':car,'categories':[{'mg':m,'name':MG.get(m,m),'diagrams':cats[m]} for m in sorted(cats,key=lambda m:(m=='00',m))]}
OUT.parent.mkdir(exist_ok=True); json.dump(cat,open(OUT,'w'),ensure_ascii=False,indent=1)
P=[p for c in cat['categories'] for d in c['diagrams'] for p in d['parts']]; print(log); print('diagrams',len(ids),'parts',len(P),collections.Counter(p['conf'] for p in P),'null',sum(not p['oem'] for p in P),'distinct',len({p['oem'] for p in P if p['oem']}))
used={p.get('zone',d['zone']) for c in cat['categories'] for d in c['diagrams'] for p in d['parts']}; print('zones without parts',sorted(ZONES-used))
# same number under clearly different names points to a transcription slip
by=collections.defaultdict(set)
for p in P:
    if p['oem']: by[p['oem']].add(re.sub(r'[^a-z ]','',p['name'].lower()).split(',')[0][:28])
W=lambda a:set(re.findall('[a-z]{4,}',a)); S={'screw','bolt','washer','clip','clamp','nut','rivet','grommet','hose','plug','ring','seal'}
odd=[(o,sorted(n)) for o,n in by.items() if len(n)>1 and not set.intersection(*[W(x) for x in n])]
print('name clashes',len(odd)); [print('  ',x) for x in odd[:60]]
