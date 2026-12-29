// Side panel (bottom sheet on a phone): zone, work list, catalogue, damage, car.
import { h, icon, toast, guard, dialog, confirmBox, field, select, today, km, euro, cents, fmtRef, copy } from './ui.js';
import * as api from './api.js';
import * as shopping from './shopping.js';
import * as account from './account.js';
import { ZONES, LAYERS, STATUS, STATUS_RANK, DAMAGE, SEVERITY, groupOf, sideOf, zoneName } from './zones.js';

const { store } = api;
const CONF = { exact: ['Exact car', 'Listed by RealOEM for type AM11'], e46: ['E46, check', 'Listed for the E46, not confirmed for this exact car. Check by VIN'], unverified: ['Unconfirmed', 'No source confirms this number. Check by VIN before buying'] };

export class Panel {
  constructor(root, app) { this.root = root; this.app = app; this.open = new Set(); this.view = { name: 'work' }; this.bothSides = false; api.onChange(() => this.render(true)); }

  show(view) { this.view = view; this.render(); this.root.scrollTop = 0; }
  render(keep = false) {
    if (!store.state) return;
    const top = this.root.scrollTop, focus = keep ? document.activeElement?.id : null;
    const f = { zone: () => this.zone(this.view.zone), work: () => this.work(), shopping: () => shopping.view(this), catalog: () => this.catalogue(this.view.mg), diagram: () => this.diagramPage(this.view.id), damage: () => this.damage(), pin: () => this.pin(this.view.id), car: () => this.car(), look: () => this.app.skin.view(), tune: () => this.app.tune.view(), settings: () => this.app.settings.view(), profile: () => account.profile(this), search: () => this.search(this.view.q) }[this.view.name];
    this.root.replaceChildren(...f().flat(9).filter(Boolean)); if (keep) { this.root.scrollTop = top; if (focus) document.getElementById(focus)?.focus({ preventScroll: true }); }
    document.querySelectorAll('#tabs button').forEach(b => b.setAttribute('aria-current', String(b.dataset.tab === this.tab())));
  }
  tab() { return { zone: '', pin: 'damage', diagram: 'catalog', search: '', look: '', tune: '', settings: '', profile: '' }[this.view.name] ?? this.view.name; }

  // ---------- zone ----------
  rowsFor(zone) {
    const g = groupOf(zone), side = this.bothSides ? null : sideOf(zone);
    return (store.byGroup.get(g) ?? []).map(d => ({ d, parts: d.parts.filter(p => !side || !p.side || p.side === side) })).filter(x => x.parts.length);
  }
  zone(zone) {
    const Zn = ZONES[zone], rows = this.rowsFor(zone), side = sideOf(zone), custom = api.customParts().filter(p => p.zone === zone), pins = store.state.pins.filter(p => p.zone === zone);
    return [
      h('div', { class: 'head' },
        h('div', {}, h('h1', {}, zoneName(zone)), h('p', { class: 'sub' }, `${LAYERS.find(l => l.id === Zn?.layer)?.label ?? ''}, ${this.count(rows.flatMap(r => r.parts))}`)),
        h('button', { type: 'button', class: 'plain', 'aria-label': 'Close section', onclick: () => this.app.clear() }, icon('close'))),
      h('div', { class: 'actions' },
        h('button', { type: 'button', onclick: () => this.app.focus(zone) }, icon('target'), 'Go to'),
        h('button', { type: 'button', id: 'isolate', 'aria-pressed': String(this.app.stage.isolate), onclick: () => this.app.isolate() }, icon('layers'), 'Isolate'),
        h('button', { type: 'button', id: 'hide', onclick: () => this.app.hide(zone) }, this.app.isHidden(zone) ? 'Show' : 'Hide'),
        this.photoButton('zone', zone),
        h('button', { type: 'button', onclick: () => this.app.startPin() }, icon('pin'), 'Mark damage')),
      Zn?.related.length ? h('div', { class: 'chips' }, Zn.related.map(z => h('button', { type: 'button', onclick: () => this.app.select(z, { fly: true }) }, zoneName(z)))) : null,
      this.gallery('zone', zone),
      pins.length ? h('section', {}, h('h2', {}, 'Damage here'), pins.map(p => this.pinRow(p))) : null,
      side ? h('label', { class: 'switch' }, h('input', { type: 'checkbox', id: 'both', checked: this.bothSides, onchange: e => { this.bothSides = e.target.checked; this.render(true); } }), `Show both sides (now ${this.bothSides ? 'both' : side === 'L' ? 'left only' : 'right only'})`) : null,
      rows.map(({ d, parts }) => this.diagram(d, parts)),
      rows.length ? null : h('p', { class: 'empty' }, 'No catalogue parts for this section. You can still add your own, photos and damage.'),
      h('section', {}, h('h2', {}, 'Your own parts'), custom.map(p => this.part(p)),
        h('button', { type: 'button', class: 'wide-btn', onclick: () => this.customForm(zone) }, icon('plus'), 'Add a part')),
    ];
  }
  count(parts) { const t = parts.filter(p => api.partState(p.id).status === 'todo').length; return `${parts.length} part${parts.length === 1 ? '' : 's'}${t ? `, ${t} to replace` : ''}`; }
  diagram(d, parts = d.parts) {
    return h('section', { class: 'diagram' }, h('div', { class: 'dhead' }, h('h2', {}, d.name), d.url && h('a', { href: d.url, target: '_blank', rel: 'noopener' }, 'Drawing', icon('link'))), parts.map(p => this.part(p)));
  }

  // ---------- part ----------
  part(p, { where = false } = {}) {
    const st = api.partState(p.id), opened = this.open.has(p.id), ref = st.oem_override || p.oem, info = api.lookup(p.id);
    const row = h('article', { class: 'part', id: `part-${p.id.replace(/\W/g, '_')}`, data: { status: st.status } },
      h('button', { type: 'button', class: 'line', 'aria-expanded': String(opened), id: `line-${p.id.replace(/\W/g, '_')}`, onclick: () => { opened ? this.open.delete(p.id) : this.open.add(p.id); this.render(true); if (!opened) this.app.showPart(p.id); } },
        h('span', { class: 'pos' }, p.pos ?? '+'),
        h('span', { class: 'what' }, h('strong', {}, p.name), h('span', { class: 'ref' }, ref ? fmtRef(ref) : 'No number found', p.side ? ` · ${p.side === 'L' ? 'Left' : 'Right'}` : '', p.qty > 1 ? ` · ×${p.qty}` : ''),
          where && h('span', { class: 'where' }, zoneName(info?.zone))),
        h('span', { class: 'state', data: { status: st.status } }, STATUS[st.status].label)),
      opened && this.partBody(p, st, ref, info));
    return row;
  }
  partBody(p, st, ref, info) {
    const save = patch => guard(async () => { const before = { ...st }; await api.setPart(p.id, patch);
      if (patch.status) toast(`${p.name}: ${STATUS[patch.status].label}`, { label: 'Undo', run: guard(() => api.setPart(p.id, { status: before.status })) }); })();
    const log = h('div', { class: 'log' }, h('p', { class: 'muted' }, 'Loading history'));
    this.history(p.id, log);
    const search = ref || p.name;
    return h('div', { class: 'body' },
      h('div', { class: 'statuses', role: 'group', 'aria-label': 'Status' }, Object.entries(STATUS).map(([k, v]) => h('button', { type: 'button', data: { status: k }, 'aria-pressed': String(st.status === k), onclick: () => st.status !== k && k === 'replaced' ? this.eventForm(p, 'replaced') : st.status !== k && k === 'ordered' ? shopping.buyPart(this, p) : save({ status: k }) }, v.label))),
      p.conf && h('p', { class: 'conf', data: { conf: st.oem_override ? 'own' : p.conf } }, h('b', {}, st.oem_override ? 'Your number' : CONF[p.conf][0]), ' ', st.oem_override ? `The catalogue says ${p.oem ? fmtRef(p.oem) : 'nothing'}` : p.oem ? CONF[p.conf][1] : 'The part exists on this car, but no number was found'),
      p.notes && h('p', {}, p.notes),
      p.old_refs?.length ? h('p', { class: 'muted' }, 'Replaces ', p.old_refs.map(fmtRef).join(', ')) : null,
      p.alt?.length ? h('ul', { class: 'alts' }, p.alt.map(a => h('li', {}, h('b', {}, a.brand), ' ', a.ref, h('button', { type: 'button', class: 'plain', 'aria-label': `Copy ${a.ref}`, onclick: () => copy(a.ref) }, icon('copy'))))) : null,
      h('div', { class: 'actions' },
        ref && h('button', { type: 'button', onclick: () => copy(ref) }, icon('copy'), 'Copy number'),
        info?.diagram?.url && h('a', { class: 'btn', href: info.diagram.url, target: '_blank', rel: 'noopener' }, icon('link'), 'RealOEM'),
        h('a', { class: 'btn', href: `https://duckduckgo.com/?q=${encodeURIComponent(`BMW E46 ${search}`)}`, target: '_blank', rel: 'noopener' }, icon('search'), 'Find a shop'),
        this.photoButton('part', p.id)),
      this.gallery('part', p.id),
      shopping.inPart(this, p),
      field('Priority', select(`prio-${p.id}`, { 0: 'None', 1: 'Low', 2: 'Medium', 3: 'Urgent' }, st.priority ?? 0, e => save({ priority: +e.target.value }))),
      field('Notes', h('textarea', { id: `note-${p.id}`, rows: 2, maxLength: 4000, value: st.note ?? '', onchange: e => save({ note: e.target.value }) })),
      h('details', {}, h('summary', {}, 'Correct the number'),
        field('Number on your old part', h('input', { id: `oem-${p.id}`, value: st.oem_override ?? '', maxLength: 40, placeholder: p.oem ?? '', onchange: e => save({ oem_override: e.target.value.replace(/\s/g, '') || null }) })),
        h('label', { class: 'switch' }, h('input', { type: 'checkbox', id: `chk-${p.id}`, checked: !!st.ref_checked, onchange: e => save({ ref_checked: e.target.checked }) }), 'I compared this number with the car')),
      h('div', { class: 'actions' }, h('button', { type: 'button', class: 'primary', onclick: () => this.eventForm(p, 'replaced') }, 'Log a replacement'), h('button', { type: 'button', onclick: () => this.eventForm(p, 'inspected') }, 'Log a check'),
        p.id.startsWith('custom/') && h('button', { type: 'button', class: 'danger', onclick: guard(async () => { if (await confirmBox(`Delete ${p.name} and its history?`, 'Delete part')) await api.deleteCustom(p.id); }) }, 'Delete part')),
      log);
  }
  async history(id, box) {
    let ev; try { ev = await api.events(id); } catch (e) { box.replaceChildren(h('p', { class: 'muted' }, e.message)); return; }
    if (!ev.length) { box.replaceChildren(h('p', { class: 'muted' }, 'No history yet.')); return; }
    box.replaceChildren(h('h3', {}, 'History'), h('ol', {}, ev.map(e => this.eventRow(e, () => this.render(true)))));
  }
  eventRow(e, after, name) {
    const K = { replaced: 'Replaced', ordered: 'Bought', inspected: 'Checked', note: 'Note' };
    return h('li', {}, h('div', {}, h('b', {}, name ?? K[e.kind]), h('span', {}, [name && K[e.kind], e.date, km(e.km), [e.brand, e.ref].filter(Boolean).join(' '), euro(e.cost_cents)].filter(Boolean).join(' · ')), e.note && h('p', {}, e.note)),
      h('button', { type: 'button', class: 'plain', 'aria-label': 'Delete entry', onclick: guard(async () => { if (await confirmBox('Delete this history entry?', 'Delete entry')) { await api.deleteEvent(e.id); after(); } }) }, icon('trash')));
  }
  eventForm(p, kind) {
    const st = api.partState(p.id), own = store.state.purchases.filter(x => x.part_id === p.id), offer = own.find(x => x.status === 'bought') ?? own[0], paid = own.some(x => x.status === 'bought');
    const f = h('form', {},
      h('div', { class: 'grid2' }, field('Date', h('input', { id: 'ev-date', type: 'date', required: true, value: today() })), field('Odometer (km)', h('input', { id: 'ev-km', inputMode: 'numeric', value: store.state.car.km ?? '' })),
        kind === 'replaced' && [field('Brand', h('input', { id: 'ev-brand', value: offer?.brand ?? st.chosen_brand ?? '', maxLength: 80 })), field('Part number fitted', h('input', { id: 'ev-ref', value: offer?.ref ?? st.chosen_ref ?? st.oem_override ?? p.oem ?? '', maxLength: 80 })), !paid && field('Price paid (€)', h('input', { id: 'ev-cost', inputMode: 'decimal', value: offer?.unit_cents != null ? (offer.unit_cents * offer.qty / 100).toFixed(2) : '' }))]),
      field('Notes', h('textarea', { id: 'ev-note', rows: 3, maxLength: 4000 })), h('footer', {}, h('button', { type: 'submit', class: 'primary' }, kind === 'replaced' ? 'Save replacement' : 'Save check')));
    const d = dialog(p.name, f), v = id => f.querySelector(`#${id}`)?.value.trim() || null;
    f.addEventListener('submit', guard(async e => {
      const n = v('ev-km') && parseInt(v('ev-km').replace(/\D/g, ''), 10);
      await api.addEvent({ part_id: p.id, kind, date: v('ev-date'), km: n || null, brand: v('ev-brand'), ref: v('ev-ref'), note: v('ev-note') ?? '' });
      // money lives in the shopping list only, so it is counted once
      const cost = v('ev-cost') && cents(v('ev-cost'));
      if (cost != null) await (offer ? api.patchPurchase(offer.id, { status: 'bought', bought_on: v('ev-date'), qty: 1, unit_cents: cost }) : api.addPurchase({ part_id: p.id, kind: 'part', brand: v('ev-brand'), ref: v('ev-ref'), unit_cents: cost, status: 'bought', bought_on: v('ev-date') }));
      d.close(); toast(`Saved: ${p.name}`);
    }));
  }
  customForm(zone) {
    const f = h('form', {}, field('Name', h('input', { id: 'cp-name', required: true, maxLength: 120 })), h('div', { class: 'grid2' }, field('Part number', h('input', { id: 'cp-oem', maxLength: 40 })), field('Side', select('cp-side', { '': 'Not sided', L: 'Left', R: 'Right' }, sideOf(zone) ?? ''))),
      field('Notes', h('textarea', { id: 'cp-notes', rows: 2, maxLength: 2000 })), h('footer', {}, h('button', { type: 'submit', class: 'primary' }, 'Add part')));
    const d = dialog(`Add a part to ${zoneName(zone).toLowerCase()}`, f), v = id => f.querySelector(id).value.trim();
    f.addEventListener('submit', guard(async () => { const p = await api.addCustom({ zone, name: v('#cp-name'), oem: v('#cp-oem') || null, side: v('#cp-side') || null, qty: 1, notes: v('#cp-notes') }); this.open.add(p.id); d.close(); this.render(true); }));
  }

  // ---------- work list ----------
  work() {
    const by = s => Object.entries(store.state.parts).filter(([, v]) => v.status === s).map(([id, v]) => ({ ...api.lookup(id), st: v })).filter(x => x.part);
    const todo = by('todo').sort((a, b) => (b.st.priority ?? 0) - (a.st.priority ?? 0)), ordered = by('ordered'), watch = by('watch'), replaced = by('replaced'), damage = store.state.pins.filter(p => p.status !== 'fixed');
    const money = shopping.totals(), names = { 3: 'Urgent', 2: 'Medium', 1: 'Low', 0: 'No priority set' };
    const box = (title, list) => list.length ? h('section', {}, h('h2', {}, `${title} (${list.length})`), list.map(x => this.part(x.part, { where: true }))) : null;
    return [
      h('div', { class: 'head' }, h('div', {}, h('h1', {}, 'Work list'), h('p', { class: 'sub' }, `${todo.length} to replace, ${ordered.length} bought and waiting${money.left ? `, ${euro(money.left)} left to buy` : ''}`))),
      todo.length ? null : h('p', { class: 'empty' }, 'Nothing marked to replace. Tap a part of the car, open a row and set its status.'),
      [3, 2, 1, 0].map(p => box(names[p], todo.filter(x => (x.st.priority ?? 0) === p))), box('Bought, not fitted yet', ordered), box('Keep an eye on', watch),
      damage.length ? h('section', {}, h('h2', {}, `Body damage (${damage.length})`), damage.map(p => this.pinRow(p))) : null,
      box('Replaced', replaced),
      todo.length + ordered.length ? h('button', { type: 'button', class: 'wide-btn', onclick: () => copy([...todo, ...ordered].map(x => `${x.st.status === 'ordered' ? '[bought] ' : ''}${x.part.name}${x.part.side ? ` (${x.part.side})` : ''}: ${x.st.oem_override || x.part.oem || 'no number'}${x.part.qty > 1 ? ` x${x.part.qty}` : ''}`).join('\n')) }, icon('copy'), 'Copy as shopping list') : null,
    ];
  }

  // ---------- catalogue ----------
  catalogue(mg) {
    const cats = store.catalog.categories;
    if (!mg) return [h('div', { class: 'head' }, h('div', {}, h('h1', {}, 'Parts catalogue'), h('p', { class: 'sub' }, `${store.parts.size.toLocaleString('en-GB')} parts for type ${store.catalog.car.type_code}`))),
      h('nav', { class: 'list' }, cats.map(c => h('button', { type: 'button', onclick: () => this.show({ name: 'catalog', mg: c.mg }) }, h('span', { class: 'pos' }, c.mg), h('span', {}, h('strong', {}, c.name), h('small', {}, this.count(c.diagrams.flatMap(d => d.parts)))), icon('chevron'))))];
    const c = cats.find(x => x.mg === mg);
    return [this.back('All groups', { name: 'catalog' }), h('div', { class: 'head' }, h('div', {}, h('h1', {}, c.name), h('p', { class: 'sub' }, `Group ${c.mg}`))),
      h('nav', { class: 'list' }, c.diagrams.map(d => h('button', { type: 'button', onclick: () => { this.show({ name: 'diagram', id: d.id }); this.app.select(d.zone, { fly: true, panel: false }); } }, h('span', {}, h('strong', {}, d.name), h('small', {}, this.count(d.parts))), icon('chevron'))))];
  }
  diagramPage(id) { const d = store.catalog.categories.flatMap(c => c.diagrams).find(x => x.id === id); return [this.back(d.category.name, { name: 'catalog', mg: d.category.mg }), this.diagram(d)]; }
  back(label, view) { return h('button', { type: 'button', class: 'back', onclick: () => this.show(view) }, icon('back'), label); }

  search(q) {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean), isNum = /^\d{4,}/.test(q.replace(/[\s-]/g, '')), hits = api.findParts(q);
    const zones = Object.values(ZONES).filter(z => words.every(w => z.label.toLowerCase().includes(w))).slice(0, 6);
    return [h('div', { class: 'head' }, h('div', {}, h('h1', {}, `“${q}”`), h('p', { class: 'sub' }, `${hits.length} part${hits.length === 1 ? '' : 's'} found`)), h('button', { type: 'button', class: 'plain', 'aria-label': 'Close search', onclick: () => this.app.closeSearch() }, icon('close'))),
      zones.length && !isNum ? h('div', { class: 'chips' }, zones.map(z => h('button', { type: 'button', onclick: () => this.app.select(z.id, { fly: true }) }, z.label))) : null,
      hits.length ? hits.slice(0, 80).map(p => this.part(p, { where: true })) : h('p', { class: 'empty' }, 'Nothing matches. Try a shorter word, or part of the number.'),
      hits.length > 80 ? h('p', { class: 'muted' }, `Showing the first 80 of ${hits.length}.`) : null];
  }

  // ---------- damage ----------
  pinRow(p) {
    const ph = api.photosOf('pin', p.id)[0];
    return h('button', { type: 'button', class: 'pin-row', data: { fixed: String(p.status === 'fixed') }, onclick: () => this.app.openPin(p) }, ph ? h('img', { src: `/thumbs/${ph.id}.jpg`, alt: '', loading: 'lazy' }) : h('span', { class: 'num', data: { sev: p.severity } }, p.id),
      h('span', {}, h('strong', {}, p.title || DAMAGE[p.kind]), h('small', {}, [zoneName(p.zone), SEVERITY[p.severity], p.size_mm && `${p.size_mm} mm`, p.status === 'fixed' && 'Fixed'].filter(Boolean).join(' · '))), icon('chevron'));
  }
  damage() {
    const pins = [...store.state.pins].sort((a, b) => (a.status === 'fixed') - (b.status === 'fixed') || b.severity - a.severity), open = pins.filter(p => p.status !== 'fixed');
    return [h('div', { class: 'head' }, h('div', {}, h('h1', {}, 'Damage map'), h('p', { class: 'sub' }, pins.length ? `${open.length} open, ${pins.length - open.length} fixed` : 'Nothing marked yet'))),
      h('button', { type: 'button', class: 'primary wide-btn', onclick: () => this.app.startPin() }, icon('pin'), 'Mark damage on the car'),
      pins.length ? h('section', {}, pins.map(p => this.pinRow(p))) : h('p', { class: 'empty' }, 'Press the button, then tap the exact spot: a dent on a door, rust on a sill, a kerbed wheel, anything underneath. Each mark takes its own photos, size and notes.')];
  }
  pin(id) {
    const p = store.state.pins.find(x => x.id === id); if (!p) return this.damage();
    const save = patch => guard(() => api.patchPin(id, patch))();
    return [this.back('Damage map', { name: 'damage' }), h('div', { class: 'head' }, h('div', {}, h('h1', {}, p.title || DAMAGE[p.kind]), h('p', { class: 'sub' }, `Mark ${p.id}, ${zoneName(p.zone).toLowerCase()}`))),
      h('div', { class: 'actions' }, this.photoButton('pin', id), h('button', { type: 'button', onclick: () => this.app.stage.flyToPin(p) }, icon('target'), 'Go to'), h('button', { type: 'button', onclick: () => this.app.select(p.zone, {}) }, 'Parts here'), h('button', { type: 'button', 'aria-pressed': String(p.status === 'fixed'), onclick: () => save({ status: p.status === 'fixed' ? 'open' : 'fixed' }) }, p.status === 'fixed' ? 'Fixed' : 'Set as fixed')),
      this.gallery('pin', id),
      h('div', { class: 'grid2' }, field('Type', select('pin-kind', DAMAGE, p.kind, e => save({ kind: e.target.value }))), field('How bad', select('pin-sev', { 1: 'Minor', 2: 'Medium', 3: 'Bad' }, p.severity, e => save({ severity: +e.target.value }))),
        field('Size (mm)', h('input', { id: 'pin-size', inputMode: 'numeric', value: p.size_mm ?? '', onchange: e => save({ size_mm: parseInt(e.target.value, 10) || null }) }), 'The mark on the car is drawn at this size'), field('First seen', h('input', { id: 'pin-date', type: 'date', value: p.found_on ?? '', onchange: e => save({ found_on: e.target.value || null }) }))),
      field('Name', h('input', { id: 'pin-title', value: p.title ?? '', maxLength: 120, onchange: e => save({ title: e.target.value.trim() }) })), field('Notes', h('textarea', { id: 'pin-note', rows: 3, maxLength: 4000, value: p.note ?? '', onchange: e => save({ note: e.target.value }) })),
      h('button', { type: 'button', class: 'danger', onclick: guard(async () => { if (await confirmBox('Delete this mark and its photos?', 'Delete mark')) { await api.deletePin(id); this.show({ name: 'damage' }); } }) }, icon('trash'), 'Delete mark')];
  }

  // ---------- photos ----------
  photoButton(type, id) {
    const input = h('input', { type: 'file', accept: 'image/jpeg,image/png,image/webp', multiple: true, class: 'vh', 'aria-label': 'Add photos', onchange: guard(async () => {
      const files = [...input.files]; if (!files.length) return; toast(`Uploading ${files.length} photo${files.length > 1 ? 's' : ''}`);
      await api.uploadPhotos(files, type, id, (a, b) => toast(`Uploaded ${a} of ${b}`)); }) });
    return h('label', { class: 'btn' }, icon('camera'), 'Add photos', input);
  }
  gallery(type, id) {
    const list = api.photosOf(type, id); if (!list.length) return null;
    return h('div', { class: 'gallery' }, list.map((p, i) => h('button', { type: 'button', 'aria-label': p.caption || `Photo ${i + 1}`, onclick: () => this.viewer(list, i) }, h('img', { src: `/thumbs/${p.id}.jpg`, alt: p.caption || '', loading: 'lazy' }))));
  }
  viewer(list, i) {
    const strip = h('div', { class: 'strip', tabIndex: 0 }, list.map(p => h('figure', {}, h('img', { src: `/photos/${p.id}.jpg`, alt: p.caption || '', loading: 'lazy' }),
      h('figcaption', {}, h('input', { id: `cap-${p.id}`, value: p.caption ?? '', placeholder: 'Caption', 'aria-label': 'Caption', maxLength: 300, onchange: e => guard(() => api.patchPhoto(p.id, { caption: e.target.value }))() }), h('span', { class: 'muted' }, p.taken_on ?? ''), h('button', { type: 'button', class: 'plain', 'aria-label': 'Delete photo', onclick: guard(async () => { if (await confirmBox('Delete this photo?', 'Delete photo')) { await api.deletePhoto(p.id); d.close(); } }) }, icon('trash'))))));
    const step = n => strip.scrollBy({ left: n * strip.clientWidth, behavior: 'smooth' });
    const d = dialog(list.length > 1 ? `${list.length} photos` : 'Photo', h('div', {}, strip, list.length > 1 && h('footer', {}, h('button', { type: 'button', onclick: () => step(-1) }, 'Previous'), h('button', { type: 'button', onclick: () => step(1) }, 'Next'))), { wide: true });
    strip.children[i].scrollIntoView({ block: 'nearest', inline: 'start' }); strip.addEventListener('keydown', e => { if (e.target === strip && e.key === 'ArrowRight') step(1); if (e.target === strip && e.key === 'ArrowLeft') step(-1); });
  }

  // ---------- car ----------
  car() {
    const c = { ...store.catalog.car, ...store.state.car }, bar = (a, b, text) => h('div', { class: 'bar' }, h('p', {}, h('b', {}, a.toLocaleString('en-GB')), ` of ${b.toLocaleString('en-GB')} ${text}`), h('div', {}, h('i', { style: `width:${a / b * 100}%` })));
    const save = patch => guard(() => api.patchCar(patch))(), log = h('div', { class: 'log' });
    api.events().then(ev => log.replaceChildren(...(ev.length ? [h('ol', {}, ev.map(e => this.eventRow(e, () => this.render(true), api.lookup(e.part_id)?.part.name)))] : [h('p', { class: 'muted' }, 'Replacements and checks you log appear here.')])), () => {});
    return [h('div', { class: 'head' }, h('div', {}, h('h1', {}, account.carName() ?? c.name), h('p', { class: 'sub' }, [c.body, c.built && `built ${account.built(c.built)}`].filter(Boolean).join(', ')))),
      account.switcher(this),
      h('dl', {}, [['Model', c.model], ['Type code', [c.type_code, c.market].filter(Boolean).join(', ')], ['Engine', c.engine], ['Gearbox', c.gearbox], ['Steering', c.steering], c.vin ? ['VIN', c.vin] : ['VIN serial', c.vin7]].map(([a, b]) => b && [h('dt', {}, a), h('dd', {}, b)])),
      c.production && h('section', {}, h('h2', {}, 'Where it sits in production'), bar(c.production.month_no, c.production.month_total, `${c.type_code} cars built in July 1999`), bar(c.production.total_no, c.production.total, `across all ${c.type_code} production`)),
      h('section', {}, h('div', { class: 'grid2' }, field('Odometer (km)', h('input', { id: 'car-km', inputMode: 'numeric', value: c.km ?? '', onchange: e => save({ km: parseInt(e.target.value.replace(/\D/g, ''), 10) || null }) })), field('Paint shown on the model', h('input', { id: 'car-paint', type: 'color', value: c.paint ?? '#0b0b0d', onchange: e => save({ paint: e.target.value }) }))),
        field('Number plate', h('input', { id: 'car-plate', value: c.plate ?? '', maxLength: 12, onchange: e => save({ plate: e.target.value.trim().toUpperCase() }) })),
        field('Notes', h('textarea', { id: 'car-notes', rows: 3, maxLength: 4000, value: c.notes ?? '', onchange: e => save({ notes: e.target.value }) }))),
      h('section', {}, h('div', { class: 'dhead' }, h('h2', {}, 'Photos of the car'), this.photoButton('car', 'car')), this.gallery('car', 'car')),
      h('section', {}, h('h2', {}, 'Service history'), log),
      account.model()];
  }
  backup() {
    return h('section', {}, h('h2', {}, 'Backup'), h('p', { class: 'muted' }, 'One zip with every status, history entry, mark and photo.'), h('div', { class: 'actions' }, h('a', { class: 'btn', href: '/api/export', download: '' }, 'Download backup'),
        h('label', { class: 'btn' }, 'Restore backup', h('input', { type: 'file', accept: '.zip', class: 'vh', onchange: guard(async e => { const f = e.target.files[0]; if (f && await confirmBox('Replace everything here with this backup?', 'Replace everything')) { await api.importBackup(f); toast('Backup restored'); } }) }))));
  }
}

/** worst status per zone and per mesh node, for tinting the model */
export function statusByZone(nodes) {
  const main = new Map(), linked = new Set();   // a mesh takes the colour of the part it mainly stands for
  for (const [node, ids] of Object.entries(nodes)) { main.set(ids[0], [...(main.get(ids[0]) ?? []), node]); linked.add(groupOf(node.split('__')[0])); }
  const out = new Map(), put = (k, s) => { if (STATUS_RANK.indexOf(s) > STATUS_RANK.indexOf(out.get(k) ?? 'none')) out.set(k, s); };
  for (const [id, st] of Object.entries(store.state.parts)) {
    const x = api.lookup(id); if (!x?.part || st.status === 'none') continue;
    const own = main.get(id);
    if (own) own.forEach(n => put(n, st.status));
    else if (linked.has(groupOf(x.zone))) continue;   // bolts and clips do not colour the whole section
    else if (x.part.side && ZONES[`${groupOf(x.zone)}-${x.part.side.toLowerCase()}`]) put(`${groupOf(x.zone)}-${x.part.side.toLowerCase()}`, st.status);
    else if (/^(door-[fr]|fender-f)$/.test(groupOf(x.zone))) (x.part.side ? [x.part.side.toLowerCase()] : ['l', 'r']).forEach(s => put(groupOf(x.zone) + s, st.status));
    else put(x.zone, st.status);
  }
  return out;
}
