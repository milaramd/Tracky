// Every clickable zone: label, home layer, zones that belong with it.
// Sided zones (door-fl, headlight-l ...) share one parts group; the side filters the rows.

export const LAYERS = [
  { id: 'body', label: 'Body' },
  { id: 'under', label: 'Underside' },
  { id: 'wheels', label: 'Wheels & brakes' },
  { id: 'engine', label: 'Engine' },
  { id: 'interior', label: 'Interior' },
];

const Z = {};
const add = (layer, defs) => { for (const [id, label, related = []] of defs) Z[id] = { id, label, layer, related }; };

const doorKit = ['window-regulator', 'glass-side', 'door-panels', 'locks', 'speakers'];
add('body', [
  ['hood', 'Bonnet', ['grille', 'badges']],
  ['bumper-front', 'Front bumper', ['fog-l', 'fog-r', 'grille']],
  ['grille', 'Kidney grilles', ['bumper-front']],
  ['headlight-l', 'Headlight, left', ['indicator']], ['headlight-r', 'Headlight, right', ['indicator']],
  ['fog-l', 'Fog light, left'], ['fog-r', 'Fog light, right'],
  ['indicator', 'Indicators', ['headlight-l', 'headlight-r']],
  ['fender-fl', 'Front wing, left', ['indicator', 'underbody-shield']], ['fender-fr', 'Front wing, right', ['indicator', 'underbody-shield']],
  ['windscreen', 'Windscreen', ['wipers', 'cabin-filter']],
  ['wipers', 'Wipers & washers', ['windscreen']],
  ['door-fl', 'Front door, left', [...doorKit, 'mirror-l']], ['door-fr', 'Front door, right', [...doorKit, 'mirror-r']],
  ['door-rl', 'Rear door, left', doorKit], ['door-rr', 'Rear door, right', doorKit],
  ['glass-side', 'Side windows', ['window-regulator']],
  ['mirror-l', 'Mirror, left'], ['mirror-r', 'Mirror, right'],
  ['roof', 'Roof', ['lighting-int']],
  ['rear-window', 'Rear window'],
  ['trunk', 'Boot lid', ['badges', 'battery', 'taillight-l', 'taillight-r']],
  ['bumper-rear', 'Rear bumper', ['exhaust-rear']],
  ['taillight-l', 'Tail light, left'], ['taillight-r', 'Tail light, right'],
  ['quarter-l', 'Rear quarter, left'], ['quarter-r', 'Rear quarter, right', ['fuel-tank']],
  ['sill', 'Sills & jacking points'],
  ['badges', 'Badges'],
]);
add('wheels', [
  ['wheel', 'Wheels', ['tyre', 'hub-front', 'hub-rear']],
  ['tyre', 'Tyres', ['wheel']],
  ['brake-front', 'Front brakes', ['brake-lines', 'brake-booster', 'hub-front']],
  ['brake-rear', 'Rear brakes', ['handbrake', 'brake-lines', 'hub-rear']],
  ['hub-front', 'Front hub & bearing', ['brake-front', 'strut-front']],
  ['hub-rear', 'Rear hub & bearing', ['brake-rear', 'halfshaft']],
  ['handbrake', 'Handbrake', ['brake-rear']],
]);
add('under', [
  ['subframe-front', 'Front subframe', ['engine-mount', 'control-arm-front', 'steering-rack']],
  ['control-arm-front', 'Front control arms & bushings', ['tie-rod', 'swaybar-front']],
  ['tie-rod', 'Tie rods', ['steering-rack', 'control-arm-front']],
  ['steering-rack', 'Steering rack', ['tie-rod', 'power-steering']],
  ['swaybar-front', 'Front anti-roll bar & links', ['control-arm-front']],
  ['strut-front', 'Front struts & springs', ['hub-front']],
  ['engine-mount', 'Engine mounts', ['gearbox-mount']],
  ['sump', 'Oil sump', ['oil-filter', 'fluids']],
  ['gearbox', 'Gearbox', ['gearbox-mount', 'clutch', 'shifter-linkage', 'propshaft']],
  ['gearbox-mount', 'Gearbox mounts', ['gearbox', 'engine-mount']],
  ['clutch', 'Clutch & flywheel', ['gearbox', 'pedals']],
  ['shifter-linkage', 'Shifter linkage', ['gearbox', 'shifter']],
  ['propshaft', 'Propshaft & guibo', ['gearbox', 'diff']],
  ['exhaust-front', 'Manifolds & catalysts', ['exhaust-mid', 'sensors']],
  ['exhaust-mid', 'Exhaust, middle', ['exhaust-front', 'exhaust-rear']],
  ['exhaust-rear', 'Rear silencer', ['exhaust-mid']],
  ['fuel-tank', 'Fuel tank, pump & filter'],
  ['brake-lines', 'Brake lines & hoses', ['brake-front', 'brake-rear']],
  ['subframe-rear', 'Rear subframe', ['diff', 'control-arm-rear']],
  ['diff', 'Differential', ['subframe-rear', 'halfshaft', 'propshaft']],
  ['halfshaft', 'Halfshafts', ['diff', 'hub-rear']],
  ['control-arm-rear', 'Rear control arms', ['trailing-arm']],
  ['trailing-arm', 'Trailing arms & RTABs', ['control-arm-rear', 'hub-rear']],
  ['swaybar-rear', 'Rear anti-roll bar'],
  ['spring-rear', 'Rear springs', ['shock-rear']],
  ['shock-rear', 'Rear shocks & mounts', ['spring-rear']],
  ['underbody-shield', 'Splash guards & arch liners'],
  ['heatshield', 'Heat shields'],
  ['floor', 'Floor pan & rails', ['sill', 'underbody-shield']],
]);
add('engine', [
  ['engine-block', 'Engine block', ['cylinder-head', 'sump']],
  ['cylinder-head', 'Cylinder head', ['valve-cover', 'vanos']],
  ['valve-cover', 'Valve cover', ['ignition', 'ccv']],
  ['vanos', 'VANOS'],
  ['intake', 'Intake manifold', ['throttle', 'ccv', 'airbox']],
  ['airbox', 'Air filter, MAF & boots'],
  ['throttle', 'Throttle body & idle valve'],
  ['injectors', 'Injectors & fuel rail'],
  ['ignition', 'Coils & spark plugs'],
  ['radiator', 'Radiator & fan', ['expansion-tank', 'water-pump']],
  ['expansion-tank', 'Expansion tank', ['radiator']],
  ['water-pump', 'Water pump & thermostat', ['belts', 'radiator']],
  ['belts', 'Belts & tensioners', ['alternator', 'water-pump']],
  ['alternator', 'Alternator'], ['starter', 'Starter'],
  ['power-steering', 'Power steering pump', ['steering-rack']],
  ['ccv', 'Crankcase ventilation', ['valve-cover']],
  ['oil-filter', 'Oil filter housing', ['fluids']],
  ['dme', 'Engine control unit', ['fuses']],
  ['brake-booster', 'Brake booster & master cylinder', ['brake-lines']],
  ['cabin-filter', 'Cabin filter', ['heater']],
  ['sensors', 'Engine sensors'], ['ac', 'Air conditioning'],
  ['fluids', 'Fluids & service kits'],
]);
add('interior', [
  ['steering-wheel', 'Steering wheel', ['airbags']], ['dash', 'Dashboard', ['cluster', 'radio', 'heater']],
  ['cluster', 'Instrument cluster'], ['radio', 'Radio', ['speakers']],
  ['shifter', 'Gear knob & boot', ['shifter-linkage']], ['pedals', 'Pedals', ['clutch']],
  ['seats', 'Seats', ['seatbelts']], ['seatbelts', 'Seat belts'],
  ['window-regulator', 'Window regulators & motors', ['glass-side', 'door-panels']],
  ['door-panels', 'Door cards', ['window-regulator', 'speakers']],
  ['console', 'Centre console', ['shifter']], ['speakers', 'Speakers', ['radio']],
  ['lighting-int', 'Interior lights & mirror'], ['heater', 'Heater & blower', ['cabin-filter']],
  ['airbags', 'Airbags'], ['locks', 'Locks & handles'],
  ['battery', 'Battery'], ['fuses', 'Fuses & relays'],
]);
export const ZONES = Z;

// Zones that have no mesh of their own get a marker. Position in glTF space: +x left, +y up, +z front.
export const MARKERS = [
  ['window-regulator', [.80, .62, .15]], ['window-regulator', [-.80, .62, .15]], ['window-regulator', [.80, .62, -.72]], ['window-regulator', [-.80, .62, -.72]],
  ['speakers', [.72, .46, .52]], ['speakers', [-.72, .46, .52]], ['pedals', [.36, .42, .78]], ['shifter', [0, .66, .02]],
  ['airbags', [-.36, .86, .50]], ['seatbelts', [.62, .92, -.36]], ['seatbelts', [-.62, .92, -.36]], ['fuses', [-.42, .72, .52]],
  ['heater', [0, .62, .62]], ['locks', [.84, .86, -.08]], ['locks', [-.84, .86, -.08]], ['battery', [-.52, .52, -1.80]],
];

/** Group name shared by left/right/front/rear variants: headlight-l -> headlight, door-fl -> door-f */
export const groupOf = z => /^(headlight|fog|mirror|taillight|quarter)-[lr]$/.test(z) ? z.slice(0, -2)
  : /^(door-[fr]|fender-f)[lr]$/.test(z) ? z.slice(0, -1) : z;
export const sideOf = z => /^(headlight|fog|mirror|taillight|quarter)-[lr]$|^(door-[fr]|fender-f)[lr]$/.test(z) ? z.slice(-1).toUpperCase() : null;
export const zoneName = z => Z[z]?.label ?? z;

export const STATUS = {
  none: { label: 'Not checked' }, ok: { label: 'Good' }, watch: { label: 'Keep an eye on' },
  todo: { label: 'To replace' }, ordered: { label: 'Bought' }, replaced: { label: 'Replaced' },
};
export const STATUS_RANK = ['none', 'ok', 'replaced', 'watch', 'ordered', 'todo'];
export const DAMAGE = { dent: 'Dent', scratch: 'Scratch', rust: 'Rust', crack: 'Crack', chip: 'Stone chip', leak: 'Leak', wear: 'Wear', other: 'Other' };
export const SEVERITY = ['', 'Minor', 'Medium', 'Bad'];
