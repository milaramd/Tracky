// Shopping list and spending: the Shopping tab, the purchases inside a part, the edit form and the CSV import.
import { h, icon, toast, guard, dialog, confirmBox, field, select, today, euro, cents, fmtRef } from './ui.js';
import * as api from './api.js';
import { zoneName } from './zones.js';

const { store } = api;
const KIND = { part: 'Part', fluid: 'Fluid or consumable', labour: 'Labour', shipping: 'Shipping', other: 'Other' };
const KINDS = { part: 'Parts', fluid: 'Fluids', labour: 'Labour', shipping: 'Shipping', other: 'Other' };
const SHOPS = { 'autodoc': 'Autodoc', 'auto-doc': 'Autodoc', 'amazon': 'Amazon', 'leebmann24': 'Leebmann24', 'ebay': 'eBay', 'oscaro': 'Oscaro', 'mecatechnic': 'Mecatechnic', 'wallapop': 'Wallapop', 'aliexpress': 'AliExpress' };

const lineTotal = x => x.unit_cents == null ? null : x.unit_cents * x.qty;
const sum = list => list.reduce((a, x) => a + (lineTotal(x) ?? 0), 0);
const partOf = x => x.part_id ? api.lookup(x.part_id) : null;
const side = p => { const w = { L: 'left', R: 'right' }[p?.side]; return w && !p.name.toLowerCase().includes(w) ? `, ${w}` : ''; };
const nameOf = x => { const p = partOf(x)?.part; return x.name || (p ? p.name + side(p) : 'Unnamed item'); };
const priority = x => api.partState(x.part_id).priority ?? 0;
const euroText = c => c == null ? '' : (c / 100).toFixed(2);
const shopName = url => { try { const w = new URL(url).hostname.replace(/^(www|m)\./, '').split('.'); const n = w.at(-2) === 'co' || w.at(-2) === 'com' ? w.at(-3) : w.at(-2); return SHOPS[n] ?? n[0].toUpperCase() + n.slice(1); } catch { return ''; } };

export const totals = () => {
  const all = store.state.purchases, buy = all.filter(x => x.status === 'to_buy'), bought = all.filter(x => x.status === 'bought');
  return { buy, bought, left: sum(buy), spent: sum(bought) };
};

/** Marks something as bought; asks for the price when it is not known yet. */
function setBought(panel, x) {
  if (x.unit_cents == null) return form(panel, { ...x, status: 'bought', bought_on: today() });
  return guard(async () => {
    await api.patchPurchase(x.id, { status: 'bought', bought_on: today() });
    toast(`Bought: ${nameOf(x)}, ${euro(lineTotal(x))}`, { label: 'Undo', run: guard(() => api.patchPurchase(x.id, { status: 'to_buy' })) });
  })();
}

export function row(panel, x, { inPart = false } = {}) {
  const where = [[x.brand, x.ref && fmtRef(x.ref)].filter(Boolean).join(' '), x.shop, x.bought_on, x.qty > 1 && x.unit_cents != null && `${x.qty} × ${euro(x.unit_cents)}`, x.qty > 1 && x.unit_cents == null && `×${x.qty}`].filter(Boolean).join(' · ');
  const buy = x.status === 'to_buy';
  return h('article', { class: 'buy', id: `buy-${x.id}` },
    h('button', { type: 'button', class: 'buy-main', 'aria-label': `Edit ${nameOf(x)}`, onclick: () => form(panel, x) },
      h('span', { class: 'what' }, h('strong', {}, inPart ? (buy ? 'To buy' : 'Bought') : nameOf(x)), where && h('span', { class: 'ref' }, where), x.note && h('span', { class: 'where' }, x.note)),
      h('span', { class: 'price', data: { none: String(x.unit_cents == null) } }, x.unit_cents == null ? 'No price' : euro(lineTotal(x)))),
    (x.url || buy) && h('div', { class: 'actions' },
      x.url && h('a', { class: 'btn', href: x.url, target: '_blank', rel: 'noopener' }, icon('link'), x.shop || shopName(x.url) || 'Open shop'),
      buy && h('button', { type: 'button', onclick: () => setBought(panel, x) }, 'Mark as bought')));
}

export function inPart(panel, p) {
  const list = store.state.purchases.filter(x => x.part_id === p.id);
  return h('section', {}, h('h3', {}, 'Price and links'), list.map(x => row(panel, x, { inPart: true })),
    h('button', { type: 'button', class: 'wide-btn', onclick: () => form(panel, blank(p)) }, icon('plus'), list.length ? 'Add another offer' : 'Add price or link'));
}
const blank = p => ({ part_id: p?.id ?? null, name: null, kind: 'part', qty: p?.qty || 1, status: 'to_buy' });

/** The part's "Bought" status goes through the form, so the price is recorded at the same time. */
export function buyPart(panel, p) {
  const planned = store.state.purchases.filter(x => x.part_id === p.id && x.status === 'to_buy');
  form(panel, { ...(planned.length === 1 ? planned[0] : blank(p)), status: 'bought', bought_on: today() });
}

export function view(panel) {
  const t = totals(), planned = new Set(t.buy.map(x => x.part_id)), unpriced = t.buy.filter(x => x.unit_cents == null).length;
  const missing = Object.entries(store.state.parts).filter(([id, s]) => s.status === 'todo' && !planned.has(id)).map(([id, s]) => ({ ...api.lookup(id), st: s })).filter(x => x.part).sort((a, b) => b.st.priority - a.st.priority);
  const buy = [...t.buy].sort((a, b) => priority(b) - priority(a)), bought = [...t.bought].sort((a, b) => (b.bought_on ?? '').localeCompare(a.bought_on ?? '') || b.id - a.id);
  const kinds = Object.entries(KINDS).map(([k, l]) => [l, sum(t.bought.filter(x => x.kind === k))]).filter(x => x[1]), noPrice = t.bought.filter(x => x.unit_cents == null).length;
  return [
    h('div', { class: 'head' }, h('h1', {}, 'Shopping')),
    h('dl', { class: 'totals' }, h('div', {}, h('dt', {}, 'Spent'), h('dd', { id: 'spent' }, euro(t.spent)), noPrice ? h('small', {}, `${noPrice} without a price`) : null),
      h('div', {}, h('dt', {}, 'Left to buy'), h('dd', { id: 'left' }, euro(t.left)), unpriced + missing.length ? h('small', {}, `${unpriced + missing.length} without a price`) : null)),
    kinds.length > 1 ? h('p', { class: 'muted' }, kinds.map(([l, c]) => `${l} ${euro(c)}`).join(' · ')) : null,
    h('div', { class: 'actions' }, h('button', { type: 'button', class: 'primary', onclick: () => form(panel, blank()) }, icon('plus'), 'Add item'), importButton(), h('a', { class: 'btn', href: '/api/purchases.csv', download: 'e46-shopping.csv' }, 'Download CSV')),
    buy.length ? h('section', {}, h('h2', {}, `To buy (${buy.length})`), buy.map(x => row(panel, x))) : null,
    missing.length ? h('section', {}, h('h2', {}, `To replace, no price yet (${missing.length})`), missing.map(({ part, zone }) => h('article', { class: 'buy' },
      h('button', { type: 'button', class: 'buy-main', onclick: () => form(panel, blank(part)) }, h('span', { class: 'what' }, h('strong', {}, part.name + side(part)), h('span', { class: 'ref' }, [part.oem && fmtRef(part.oem), part.qty > 1 && `×${part.qty}`, zoneName(zone)].filter(Boolean).join(' · '))), h('span', { class: 'price', data: { none: 'true' } }, 'Add price'))))) : null,
    bought.length ? h('section', {}, h('h2', {}, `Bought (${bought.length})`), bought.map(x => row(panel, x))) : null,
    store.state.purchases.length || missing.length ? null : h('p', { class: 'empty' }, 'Nothing here yet. Add an item, or import a CSV with the parts you need.'),
  ];
}

// ---------- form ----------
function partPicker(x) {
  const out = { id: x.part_id ?? null }, box = h('div', { class: 'picker' });
  const chosen = () => {
    const p = api.lookup(out.id);
    box.replaceChildren(h('span', {}, h('strong', {}, p.part.name + side(p.part)), h('small', {}, [p.part.oem && fmtRef(p.part.oem), zoneName(p.zone)].filter(Boolean).join(' · '))), h('button', { type: 'button', onclick: () => { out.id = null; find(); out.changed?.(); } }, 'Change'));
  };
  const find = () => {
    const list = h('div', { class: 'hits' }), input = h('input', { id: 'pu-find', type: 'search', placeholder: 'Name or number, or leave empty', autocomplete: 'off', oninput: () => {
      const q = input.value.trim(); list.replaceChildren(...(q.length < 2 ? [] : api.findParts(q).slice(0, 6).map(p => h('button', { type: 'button', onclick: () => { out.id = p.id; chosen(); out.changed?.(); } }, h('span', {}, h('strong', {}, p.name + side(p)), h('small', {}, [p.oem && fmtRef(p.oem), zoneName(api.lookup(p.id)?.zone)].filter(Boolean).join(' · ')))))));
    } });
    box.replaceChildren(h('label', { class: 'field' }, h('span', {}, 'Part on the car'), input), list);
  };
  if (out.id && api.lookup(out.id)) chosen(); else { out.id = null; find(); }
  out.box = box; return out;
}

export function form(panel, x) {
  const part = partPicker(x), input = (id, value, more = {}) => h('input', { id: `pu-${id}`, value: value ?? '', ...more });
  const name = field('Name', input('name', x.name, { maxLength: 200 }), 'Only needed when it is not linked to a part'), date = field('Bought on', input('date', x.bought_on ?? (x.id && x.status === 'bought' ? '' : today()), { type: 'date' }));
  const total = h('p', { class: 'muted', id: 'pu-total' }), status = select('pu-status', { to_buy: 'To buy', bought: 'Bought' }, x.status, () => sync());
  const url = input('url', x.url, { type: 'url', inputMode: 'url', placeholder: 'https://', maxLength: 2000, onchange: e => { let u = e.target.value.trim(); if (u && !/^https?:\/\//i.test(u)) e.target.value = u = `https://${u}`; const s = f.querySelector('#pu-shop'); if (u && !s.value) s.value = shopName(u); } });
  const oem = () => { const p = part.id && api.lookup(part.id)?.part, n = p && (api.partState(p.id).oem_override || p.oem); return /^\d{11}$/.test(n ?? '') ? n : null; };
  const finder = offers(() => v('ref') || oem() || v('name') || (part.id && api.lookup(part.id).part.name) || '', oem, o => {
    for (const [k, val] of [['price', euroText(o.price_cents)], ['url', o.url], ['shop', 'eBay'], ['qty', 1]]) f.querySelector(`#pu-${k}`).value = val;
    sync(); toast(o.shipping_cents ? `Filled in. Shipping is ${euro(o.shipping_cents)} extra` : 'Filled in from eBay');
  });
  const f = h('form', { noValidate: true }, part.box, name,
    h('div', { class: 'grid2' }, field('Price each (€)', input('price', euroText(x.unit_cents), { inputMode: 'decimal', oninput: () => sync() })), field('Quantity', input('qty', x.qty, { inputMode: 'numeric', oninput: () => sync() })), field('Status', status), date), total,
    field('Shop link', url), finder,
    h('div', { class: 'grid2' }, field('Shop', input('shop', x.shop, { maxLength: 100 })), field('Type', select('pu-kind', KIND, x.kind)), field('Brand', input('brand', x.brand, { maxLength: 100 })), field('Its number', input('ref', x.ref, { maxLength: 100 }))),
    field('Notes', h('textarea', { id: 'pu-note', rows: 2, maxLength: 4000, value: x.note ?? '' })),
    h('footer', {}, x.id && h('button', { type: 'button', class: 'danger', onclick: guard(async () => { if (await confirmBox(`Delete ${nameOf(x)} from the list?`, 'Delete item')) { await api.deletePurchase(x.id); d.close(); } }) }, 'Delete'), h('button', { type: 'submit', class: 'primary' }, 'Save')));
  const v = id => f.querySelector(`#pu-${id}`).value.trim(), qty = () => Math.max(1, parseInt(v('qty'), 10) || 1);
  const sync = () => {
    name.hidden = !!part.id; date.hidden = status.value !== 'bought';
    const c = v('price') ? cents(v('price')) : null; total.hidden = c == null || qty() < 2; total.textContent = total.hidden ? '' : `${qty()} × ${euro(c)} = ${euro(c * qty())}`;
  };
  part.changed = sync;
  const d = dialog(x.id ? 'Edit item' : 'Add item', f); sync();
  f.addEventListener('submit', guard(async () => {
    const price = v('price') ? cents(v('price')) : null;
    if (v('price') && price == null) throw new Error('That price is not a number');
    if (!part.id && !v('name')) throw new Error('Give it a name, or link it to a part');
    const body = { part_id: part.id, name: part.id && part.id !== x.part_id ? null : v('name') || null, kind: v('kind'), brand: v('brand') || null, ref: v('ref') || null, shop: v('shop') || null, url: v('url') || null, qty: qty(), unit_cents: price, status: status.value, bought_on: status.value === 'bought' ? v('date') || null : null, note: v('note') };
    await (x.id ? api.patchPurchase(x.id, body) : api.addPurchase(body));
    d.close(); toast('Saved');
  }));
}

// ---------- price search ----------
const SEARCH = { Autodoc: (q, oe) => oe && `https://www.autodoc.es/repuestos/oem/${oe}`, Amazon: q => `https://www.amazon.es/s?k=${q}`, eBay: q => `https://www.ebay.es/sch/i.html?_nkw=${q}&LH_BIN=1&LH_ItemCondition=1000&_sop=15` };
function offers(query, oem, pick) {
  const list = h('div', { class: 'hits' });
  const go = guard(async () => {
    const q = query(); if (!q) throw new Error('Pick a part or enter a number first');
    const r = await api.findPrices(q);
    list.replaceChildren(...(!r.configured ? [h('p', { class: 'muted' }, 'Prices inside the app come from eBay and need your own free eBay developer keys. Add them under Car, Price search.')]
      : !r.offers.length ? [h('p', { class: 'muted' }, `eBay has no new offers for ${q}.`)]
      : r.offers.map(o => h('div', { class: 'offer' }, h('button', { type: 'button', onclick: () => pick(o) }, h('span', {}, h('strong', {}, o.title), h('small', {}, [o.seller, o.shipping_cents == null ? 'shipping not stated' : o.shipping_cents ? `+ ${euro(o.shipping_cents)} shipping` : 'free shipping'].filter(Boolean).join(' · '))), h('span', { class: 'price' }, euro(o.price_cents))), h('a', { class: 'btn', href: o.url, target: '_blank', rel: 'noopener', 'aria-label': `Open ${o.title} on eBay` }, icon('link'))))));
  });
  const links = Object.entries(SEARCH).map(([n, url]) => h('a', { class: 'btn', href: '#', target: '_blank', rel: 'noopener', onclick: e => {
    const q = query(), to = q && url(encodeURIComponent(q), oem()); if (to) { e.currentTarget.href = to; return; }
    e.preventDefault(); toast(q ? `${n} needs a BMW number. Link the item to a part first` : 'Pick a part or enter a number first');
  } }, icon('link'), n));
  return h('div', { class: 'finder' }, h('div', { class: 'actions' }, h('button', { type: 'button', onclick: go }, icon('search'), 'Find prices'), links), list);
}
/** For the Car tab: the owner's eBay developer keys. */
export function priceSettings() {
  const box = h('section', {}, h('h2', {}, 'Price search'));
  const draw = on => {
    const id = h('input', { id: 'eb-id', autocomplete: 'off', spellcheck: false }), secret = h('input', { id: 'eb-secret', type: 'password', autocomplete: 'off' });
    box.replaceChildren(h('h2', {}, 'Price search'), h('p', { class: 'muted' }, on ? 'Connected to eBay. "Find prices" on an item shows new offers that ship to Spain.' : 'Shows new eBay offers for a part number. Needs the App ID and Cert ID of a free eBay developer account (production keys).'),
      on ? h('div', { class: 'actions' }, h('button', { type: 'button', class: 'danger', onclick: guard(async () => draw((await api.ebayKeys({ client_id: '', client_secret: '' })).configured)) }, 'Remove keys'))
        : h('details', {}, h('summary', {}, 'Add eBay keys'), field('App ID (Client ID)', id), field('Cert ID (Client Secret)', secret), h('div', { class: 'actions' }, h('button', { type: 'button', class: 'primary', onclick: guard(async () => { draw((await api.ebayKeys({ client_id: id.value.trim(), client_secret: secret.value.trim() })).configured); toast('eBay connected'); }) }, 'Connect'), h('a', { class: 'btn', href: 'https://developer.ebay.com/my/keys', target: '_blank', rel: 'noopener' }, icon('link'), 'Get keys'))));
  };
  api.ebayKeys().then(r => draw(r.configured), () => {});
  return box;
}

// ---------- CSV ----------
function importButton() {
  return h('label', { class: 'btn' }, 'Import CSV', h('input', { type: 'file', id: 'csv-file', accept: '.csv,text/csv,text/comma-separated-values,text/plain', class: 'vh', onchange: guard(async e => {
    const input = e.target, file = input.files[0]; if (!file) return;
    try { preview(file, await api.importCsv(file, true)); } finally { input.value = ''; }
  }) }));
}
function preview(file, r) {
  const s = r.summary, go = s.new + s.update, plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  const text = { new: 'New', update: 'Update', skip: 'Skipped' };
  const unpriced = st => { const n = r.rows.filter(x => x.action !== 'skip' && x.purchase?.status === st && x.purchase.unit_cents == null).length; return n ? h('small', {}, `${n} without a price`) : null; };
  const rows = [...r.rows].sort((a, b) => (b.action === 'skip') - (a.action === 'skip') || !!b.warnings.length - !!a.warnings.length || a.line - b.line);
  const d = dialog(`Import ${file.name}`, h('div', { class: 'import' },
    h('p', {}, [`${s.new} new`, s.update && `${plural(s.update, 'update')}`, s.skip && `${s.skip} skipped`].filter(Boolean).join(', ')),
    h('dl', { class: 'totals' }, h('div', {}, h('dt', {}, 'Bought'), h('dd', {}, euro(s.bought_cents)), unpriced('bought')), h('div', {}, h('dt', {}, 'To buy'), h('dd', {}, euro(s.to_buy_cents)), unpriced('to_buy'))),
    r.ignored_columns.length ? h('p', { class: 'conf', data: { conf: 'e46' } }, h('b', {}, 'Columns not used: '), r.ignored_columns.join(', ')) : null,
    h('ol', { class: 'rows' }, rows.map(x => h('li', { data: { action: x.action } }, h('span', { class: 'pos' }, x.line),
      h('span', { class: 'what' }, h('strong', {}, x.purchase?.name || x.part && x.part.name + side(x.part) || 'Row not read'), x.part ? h('span', { class: 'ref' }, `On the car: ${x.part.name}${side(x.part)}`) : null, x.problems.map(p => h('span', { class: 'bad' }, p)), x.warnings.map(w => h('span', { class: 'warn' }, w))),
      h('span', { class: 'state' }, text[x.action], x.purchase?.unit_cents != null ? h('span', {}, euro(lineTotal(x.purchase))) : null)))),
    h('footer', {}, h('button', { type: 'button', onclick: () => d.close() }, 'Cancel'), h('button', { type: 'button', class: 'primary', disabled: !go, onclick: guard(async () => { await api.importCsv(file, false); d.close(); toast(`Imported ${plural(go, 'row')}`); }) }, `Import ${plural(go, 'row')}`))));
}
