// Thin client over the Rust API plus the in-memory store every view reads from.

export const headers = {};   // sent with every call
export async function call(method, url, body) {
  const opt = { method, headers: { ...headers } };
  if (body instanceof FormData || body instanceof Blob) opt.body = body;
  else if (body !== undefined) { opt.body = JSON.stringify(body); opt.headers['content-type'] = 'application/json'; }
  let res;
  try { res = await fetch(url, opt); } catch { throw new Error('The server is not answering. Nothing was saved.'); }
  if (res.status === 401) { location.href = '/login'; throw new Error('Signed out'); }
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* non-JSON error page */ }
  if (!res.ok) throw new Error(data?.error ?? `Request failed (${res.status})`);
  return data;
}
const enc = id => id.split('/').map(encodeURIComponent).join('/');

export const store = {
  catalog: null, state: null,
  parts: new Map(),        // part id -> {part, diagram, category, zone}
  byGroup: new Map(),      // zone group -> [diagram]
  listeners: new Set(),
};
export const onChange = fn => store.listeners.add(fn);
const changed = () => store.listeners.forEach(fn => fn());

export async function load(groupOf) {
  const [catalog, state] = await Promise.all([call('GET', '/api/catalog'), call('GET', '/api/state')]);
  store.catalog = catalog; store.state = state;
  const put = (zone, d) => { const g = groupOf(zone), l = store.byGroup.get(g) ?? []; if (!l.includes(d)) l.push(d); store.byGroup.set(g, l); };
  for (const category of catalog.categories) for (const d of category.diagrams) {
    d.category = category; put(d.zone, d);
    for (const p of d.parts) { const zone = p.zone ?? d.zone; put(zone, d); store.parts.set(p.id, { part: p, diagram: d, category, zone }); }
  }
}
const blank = { status: 'none', priority: 0, note: '' };
export const partState = id => store.state.parts[id] ?? blank;
export const customParts = () => store.state.custom_parts;
export function lookup(id) {
  if (store.parts.has(id)) return store.parts.get(id);
  const c = customParts().find(p => p.id === id);
  return c && { part: c, diagram: null, category: null, zone: c.zone };
}
export const photosOf = (type, id) => store.state.photos.filter(p => p.target_type === type && (type === 'car' || p.target_id === String(id)));

export async function setPart(id, patch) { store.state.parts[id] = await call('PUT', `/api/parts/${enc(id)}`, patch); changed(); return store.state.parts[id]; }
export const events = id => call('GET', `/api/events${id ? `?part_id=${encodeURIComponent(id)}` : ''}`);
export async function refresh() { store.state = await call('GET', '/api/state'); changed(); }
export async function addEvent(e) { const r = await call('POST', '/api/events', e); await refresh(); return r; }
export async function deleteEvent(id) { await call('DELETE', `/api/events/${id}`); }
export async function patchCar(p) { store.state.car = await call('PATCH', '/api/car', p) ?? { ...store.state.car, ...p }; changed(); }
export async function addCustom(p) { const r = await call('POST', '/api/custom-parts', p); store.state.custom_parts.push(r); changed(); return r; }
export async function deleteCustom(id) { await call('DELETE', `/api/custom-parts/${id.split('/')[1]}`); await refresh(); }
export async function addPin(p) { const r = await call('POST', '/api/pins', p); store.state.pins.push(r); changed(); return r; }
export async function patchPin(id, p) { const r = await call('PATCH', `/api/pins/${id}`, p); store.state.pins = store.state.pins.map(x => x.id === id ? r : x); changed(); return r; }
export async function deletePin(id) { await call('DELETE', `/api/pins/${id}`); await refresh(); }
export async function uploadPhotos(files, type, id, progress) {
  // one request per file, so one bad file does not lose the others
  const failed = []; let done = 0;
  for (const f of files) {
    const fd = new FormData(); fd.append('target_type', type); fd.append('target_id', String(id)); fd.append('file', f, f.name);
    try { store.state.photos.push(...await call('POST', '/api/photos', fd)); } catch (e) { failed.push(`${f.name}: ${e.message}`); }
    progress?.(++done, files.length);
  }
  changed();
  if (failed.length) throw new Error(failed.join('\n'));
}
export async function patchPhoto(id, p) { const r = await call('PATCH', `/api/photos/${id}`, p); store.state.photos = store.state.photos.map(x => x.id === id ? r : x); changed(); }
export async function deletePhoto(id) { await call('DELETE', `/api/photos/${id}`); store.state.photos = store.state.photos.filter(x => x.id !== id); changed(); }
export async function importBackup(file) {
  const fd = new FormData(); fd.append('file', file);
  await call('POST', '/api/import?confirm=replace', fd); await refresh();
}

// a purchase can move the status of its part, so the whole state is read again
export async function addPurchase(p) { const r = await call('POST', '/api/purchases', p); await refresh(); return r; }
export async function patchPurchase(id, p) { const r = await call('PATCH', `/api/purchases/${id}`, p); await refresh(); return r; }
export async function deletePurchase(id) { await call('DELETE', `/api/purchases/${id}`); await refresh(); }
export async function importCsv(file, dry) { const r = await call('POST', `/api/purchases/import${dry ? '?dry_run=1' : ''}`, file); if (!dry) await refresh(); return r; }

/** Parts whose number contains the query, or whose name, diagram or alternatives hold every word. */
export function findParts(q) {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean), clean = r => r.replace(/[\s/-]/g, '').toUpperCase(), digits = clean(q), isNum = /^\d{4,}/.test(digits), hits = [];
  const test = (p, extra) => isNum ? [p.oem, ...(p.old_refs ?? []), ...(p.alt ?? []).map(a => a.ref), partState(p.id).oem_override].some(r => r && clean(r).includes(digits))
    : words.every(w => `${p.name} ${extra} ${(p.alt ?? []).map(a => `${a.brand} ${a.ref}`).join(' ')}`.toLowerCase().includes(w));
  for (const { part, diagram } of store.parts.values()) if (test(part, diagram.name)) hits.push(part);
  for (const p of customParts()) if (test(p, '')) hits.push(p);
  return hits;
}

export const findPrices = q => call('GET', `/api/prices?q=${encodeURIComponent(q)}`);
export const saveTune = tune => call('PUT', '/api/settings/tune', tune);
export const savePrefs = prefs => call('PUT', '/api/settings/prefs', prefs);
export const saveLook = look => call('PUT', '/api/settings/look', look);
export const ebayKeys = keys => keys ? call('PUT', '/api/settings/ebay', keys) : call('GET', '/api/settings/ebay');
