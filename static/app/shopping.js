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

const NONE = 'No category', category = x => x.category ?? x.default_category ?? '', lower = t => t.toLowerCase(), byName = (a, b) => !a - !b || a.localeCompare(b);
/** Of alternatives only the cheapest counts, and none once one is bought. */
const counts = x => x.pick !== 'other' && x.pick !== 'not_needed';
const unpriced = list => list.filter(x => x.unit_cents == null).length;

export const totals = () => {
  const all = store.state.purchases, buy = all.filter(x => x.status === 'to_buy' && counts(x)), bought = all.filter(x => x.status === 'bought');
  const need = buy.filter(x => !x.optional), wish = buy.filter(x => x.optional);
  return { need, wish, bought, left: sum(need), optional: sum(wish), spent: sum(bought) };
};

async function send(method, url, body) {
  const json = !(body instanceof Blob);
  const res = await fetch(url, { method, body: json ? JSON.stringify(body) : body, headers: json ? { 'content-type': 'application/json' } : {} }).catch(() => { throw new Error('The server is not answering. Nothing was saved.'); });
  if (res.status === 401) location.href = '/login';
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.error ?? `Request failed (${res.status})`);
  return data;
}

/** Marks something as bought; asks for the price when it is not known yet. */
function setBought(panel, x) {
  if (x.unit_cents == null) return form(panel, { ...x, status: 'bought', bought_on: today() });
  return guard(async () => {
    await api.patchPurchase(x.id, { status: 'bought', bought_on: today() });
    toast(`Bought: ${nameOf(x)}, ${euro(lineTotal(x))}`, { label: 'Undo', run: guard(() => api.patchPurchase(x.id, { status: 'to_buy' })) });
  })();
}

export function row(panel, x, { inPart = false, grouped = false } = {}) {
  const where = [!inPart && !grouped && category(x), [x.brand, x.ref && fmtRef(x.ref)].filter(Boolean).join(' '), x.shop, x.bought_on, x.qty > 1 && x.unit_cents != null && `${x.qty} × ${euro(x.unit_cents)}`, x.qty > 1 && x.unit_cents == null && `×${x.qty}`].filter(Boolean).join(' · ');
  const buy = x.status === 'to_buy';
  return h('article', { class: 'buy', id: `buy-${x.id}`, data: { pick: x.pick ?? '' } },
    h('button', { type: 'button', class: 'buy-main', 'aria-label': `Edit ${nameOf(x)}`, onclick: () => form(panel, x) },
      h('span', { class: 'what' }, h('strong', {}, inPart ? (buy ? 'To buy' : 'Bought') : nameOf(x), x.optional && [' ', h('span', { class: 'tag' }, 'Optional')]), x.pick === 'not_needed' && h('span', { class: 'ref' }, `Not needed, you bought another: ${x.choice}`), where && h('span', { class: 'ref' }, where), x.note && h('span', { class: 'where' }, x.note)),
      h('span', { class: 'price', data: { none: String(x.unit_cents == null) } }, x.unit_cents == null ? 'No price' : euro(lineTotal(x)))),
    (x.url || buy) && h('div', { class: 'actions' },
      x.url && h('a', { class: 'btn', href: x.url, target: '_blank', rel: 'noopener' }, icon('link'), x.shop || shopName(x.url) || 'Open shop'),
      buy && x.pick !== 'not_needed' && h('button', { type: 'button', onclick: () => setBought(panel, x) }, 'Mark as bought')));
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

// ---------- list ----------
const SORT = { priority: 'Priority', category: 'Category', price: 'Price, highest first', name: 'Name', date: 'Date, newest first' };
const SHOW = { all: 'All', to_buy: 'To buy', bought: 'Bought' };
const day = x => x.bought_on ?? x.created_at?.slice(0, 10) ?? '';
const newest = (a, b) => day(b).localeCompare(day(a)) || b.id - a.id;
const ORDER = { priority: (a, b) => (a.status === 'bought' ? newest(a, b) : priority(b) - priority(a)), price: (a, b) => (lineTotal(b) ?? -1) - (lineTotal(a) ?? -1), name: (a, b) => nameOf(a).localeCompare(nameOf(b)), date: newest };
ORDER.category = ORDER.priority;

let saving = Promise.resolve(), chipsLeft = 0;
function setView(panel, patch) {
  const view = Object.assign(store.state.shopping_view, patch); panel.render(true);
  // a filter that is not remembered is no reason to interrupt
  saving = saving.then(() => send('PUT', '/api/settings/shopping', view)).catch(() => {});
}

/** Parts to replace that nobody has looked up yet, in the shape of a purchase. */
function missingParts(planned) {
  return Object.entries(store.state.parts).filter(([id, s]) => s.status === 'todo' && !planned.has(id) && api.lookup(id))
    .map(([id]) => ({ part_id: id, missing: true, status: 'to_buy', qty: 1, unit_cents: null, default_category: store.state.part_categories[id] })).sort(ORDER.priority);
}
function missingRow(panel, x, grouped) {
  const { part, zone } = api.lookup(x.part_id);
  return h('article', { class: 'buy' }, h('button', { type: 'button', class: 'buy-main', onclick: () => form(panel, blank(part)) },
    h('span', { class: 'what' }, h('strong', {}, part.name + side(part)), h('span', { class: 'ref' }, [!grouped && category(x), part.oem && fmtRef(part.oem), part.qty > 1 && `×${part.qty}`, zoneName(zone)].filter(Boolean).join(' · '))), h('span', { class: 'price', data: { none: 'true' } }, 'Add price')));
}
/** Rows in order, with alternatives moved up to the first of them. */
function rows(panel, list, grouped) {
  const done = new Set();
  return list.map(x => {
    if (x.missing) return missingRow(panel, x, grouped);
    if (done.has(x)) return null;
    const same = x.pick && x.pick !== 'not_needed' ? list.filter(y => y.pick && y.pick !== 'not_needed' && lower(y.choice) === lower(x.choice)).sort((a, b) => (b.pick === 'counted') - (a.pick === 'counted')) : [];
    if (same.length < 2) return row(panel, x, { grouped });
    same.forEach(y => done.add(y));
    return h('div', { class: 'choice', role: 'group', 'aria-label': `Pick one: ${x.choice}` }, h('p', {}, h('b', {}, 'Pick one: '), x.choice, h('small', {}, 'Only the cheapest is in the total')), same.map(y => row(panel, y, { grouped })));
  });
}
function section(panel, title, list, grouped) {
  if (!list.length) return null;
  const on = list.filter(counts), of = (st, wish) => sum(on.filter(x => x.status === st && (wish == null || !!x.optional === wish)));
  const parts = [[of('to_buy', false), 'to buy'], [of('to_buy', true), 'optional'], [of('bought'), 'bought']].filter(p => p[0]);
  return h('section', { class: 'shop-group' }, h('h2', {}, h('span', {}, `${title} (${list.length})`), parts.length ? h('small', {}, parts.map(([c, l]) => `${euro(c)} ${l}`).join(' · ')) : null), rows(panel, list, grouped));
}

function tools(panel, all, passes) {
  const v = store.state.shopping_view, names = new Map(), on = new Set(v.categories.map(lower));
  for (const x of all) { const k = lower(category(x)), n = names.get(k) ?? { name: category(x), count: 0 }; if (passes(x)) n.count++; names.set(k, n); }
  const list = [...names].filter(([k, n]) => n.count || on.has(k)).sort((a, b) => byName(a[1].name, b[1].name)), active = [...on].some(k => names.has(k));
  const toggle = (k, name) => setView(panel, { categories: on.has(k) ? v.categories.filter(c => lower(c) !== k) : [...v.categories.filter(c => names.has(lower(c))), name] });
  const chip = (id, text, pressed, onclick, count) => h('button', { type: 'button', id, 'aria-pressed': String(pressed), onclick }, text, count ? h('span', { class: 'count' }, count) : null);
  const chips = h('div', { class: 'shop-chips', role: 'group', 'aria-label': 'Categories', onscroll: () => { chipsLeft = chips.scrollLeft; } },
    chip('sc-all', 'All', !active, () => setView(panel, { categories: [] })), list.map(([k, n]) => chip(`sc-${k}`, n.name || NONE, on.has(k), () => toggle(k, n.name), n.count)));
  const left = chipsLeft; requestAnimationFrame(() => { chips.scrollLeft = left; });
  return h('div', { class: 'shop-tools' }, list.length > 1 || active ? chips : null,
    h('div', { class: 'shop-row' }, h('div', { class: 'shop-seg', role: 'group', 'aria-label': 'Show' }, Object.entries(SHOW).map(([k, l]) => chip(`ss-${k}`, l, v.show === k, () => setView(panel, { show: k })))),
      all.some(x => x.optional) ? chip('ss-optional', 'Optional', v.optional, () => setView(panel, { optional: !v.optional })) : null),
    h('label', { class: 'shop-sort' }, h('span', {}, 'Sort by'), select('ss-sort', SORT, v.sort, e => setView(panel, { sort: e.target.value }))));
}

const money = (label, id, cents, without) => h('div', {}, h('dt', {}, label), h('dd', { id }, euro(cents)), without ? h('small', {}, `${without} without a price`) : null);
const optionalMoney = (cents, without) => h('div', { class: 'wish' }, h('dt', {}, 'Optional'), h('dd', { id: 'optional' }, euro(cents)), h('small', {}, ['Not in the amount above', without && `${without} without a price`].filter(Boolean).join(', ')));

export function view(panel) {
  const t = totals(), v = store.state.shopping_view, purchases = store.state.purchases;
  const missing = missingParts(new Set(purchases.filter(x => x.status === 'to_buy').map(x => x.part_id))), all = [...purchases, ...missing];
  const passes = x => (v.show === 'all' || x.status === v.show) && (v.optional || !x.optional);
  const known = new Set(all.map(x => lower(category(x)))), wanted = new Set(v.categories.map(lower).filter(k => known.has(k)));
  const list = all.filter(x => passes(x) && (!wanted.size || wanted.has(lower(category(x))))), pick = f => list.filter(f).sort(ORDER[v.sort] ?? ORDER.priority);
  const kinds = Object.entries(KINDS).map(([k, l]) => [l, sum(t.bought.filter(x => x.kind === k))]).filter(x => x[1]);
  const parts = [pick(x => x.status === 'to_buy' && !x.missing && x.pick !== 'not_needed'), pick(x => x.missing), pick(x => x.status === 'bought'), pick(x => x.pick === 'not_needed')];
  const groups = new Map(); if (v.sort === 'category') for (const x of parts.flat()) { const k = lower(category(x)); groups.set(k, [...(groups.get(k) ?? []), x]); }
  return [
    h('div', { class: 'head' }, h('h1', {}, 'Shopping')),
    h('dl', { class: 'totals' }, money('Spent', 'spent', t.spent, unpriced(t.bought)), money('Left to buy', 'left', t.left, unpriced(t.need) + missing.length), t.wish.length ? optionalMoney(t.optional, unpriced(t.wish)) : null),
    kinds.length > 1 ? h('p', { class: 'muted' }, kinds.map(([l, c]) => `${l} ${euro(c)}`).join(' · ')) : null,
    h('div', { class: 'actions' }, h('button', { type: 'button', class: 'primary', onclick: () => form(panel, blank()) }, icon('plus'), 'Add item'), importButton(), h('a', { class: 'btn', href: '/api/purchases.csv', download: 'e46-shopping.csv' }, 'Download CSV')),
    all.length ? tools(panel, all, passes) : h('p', { class: 'empty' }, 'Nothing here yet. Add an item, or import a CSV with the parts you need.'),
    v.sort === 'category' ? [...groups.values()].sort((a, b) => byName(category(a[0]), category(b[0]))).map(g => section(panel, category(g[0]) || NONE, g, true))
      : ['To buy', 'To replace, no price yet', 'Bought', 'Not needed'].map((title, i) => section(panel, title, parts[i])),
    all.length && !list.length ? h('div', { class: 'empty' }, h('p', {}, 'Nothing matches these filters.'), h('button', { type: 'button', class: 'wide-btn', onclick: () => setView(panel, { categories: [], show: 'all', optional: true }) }, 'Show everything')) : null,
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

/** Buttons that fill in what other items already use. */
function suggest(input, values) {
  const seen = new Map(values.filter(Boolean).map(v => [lower(v), v]));
  return seen.size ? h('div', { class: 'shop-chips' }, [...seen.values()].sort(byName).map(v => h('button', { type: 'button', onclick: () => { input.value = v; } }, v))) : null;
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
  const others = store.state.purchases, group = input('category', x.category, { maxLength: 60, placeholder: x.default_category ?? 'Set by the part' }), choice = input('choice', x.choice, { maxLength: 100 }), optional = h('input', { type: 'checkbox', id: 'pu-optional', checked: !!x.optional });
  const f = h('form', { noValidate: true }, part.box, name,
    h('div', { class: 'grid2' }, field('Price each (€)', input('price', euroText(x.unit_cents), { inputMode: 'decimal', oninput: () => sync() })), field('Quantity', input('qty', x.qty, { inputMode: 'numeric', oninput: () => sync() })), field('Status', status), date), total,
    field('Shop link', url), finder,
    h('div', { class: 'grid2' }, field('Shop', input('shop', x.shop, { maxLength: 100 })), field('Type', select('pu-kind', KIND, x.kind)), field('Brand', input('brand', x.brand, { maxLength: 100 })), field('Its number', input('ref', x.ref, { maxLength: 100 }))),
    h('div', { class: 'shop-field' }, field('Category', group), suggest(group, others.map(category))), h('label', { class: 'switch' }, optional, 'Optional, nice to have'),
    h('div', { class: 'shop-field' }, field('One of several', choice, 'Give alternatives the same text here. Only the cheapest counts until you buy one'), suggest(choice, others.map(y => y.choice))),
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
    const body = { part_id: part.id, name: part.id && part.id !== x.part_id ? null : v('name') || null, kind: v('kind'), brand: v('brand') || null, ref: v('ref') || null, shop: v('shop') || null, url: v('url') || null, qty: qty(), unit_cents: price, status: status.value, bought_on: status.value === 'bought' ? v('date') || null : null, note: v('note'), category: v('category') || null, optional: optional.checked, choice: v('choice') || null };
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
/** For the settings page: the owner's eBay developer keys. */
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
const MODES = { add: ['Only add', 'What is already in the list stays as it is. Those rows are skipped.'], update: ['Update and add', 'Rows already in the list take over the filled cells of the file.'] };
const readCsv = (file, mode, dry) => send('POST', `/api/purchases/import?mode=${mode}${dry ? '&dry_run=1' : ''}`, file);

function importButton() {
  return h('label', { class: 'btn' }, 'Import CSV', h('input', { type: 'file', id: 'csv-file', accept: '.csv,text/csv,text/comma-separated-values,text/plain', class: 'vh', onchange: guard(async e => {
    const input = e.target, file = input.files[0]; if (!file) return;
    try { preview(file, await readCsv(file, 'add', true)); } finally { input.value = ''; }
  }) }));
}
const lacking = rows => { const k = ['category', 'optional', 'choice'].filter(c => rows.some(x => x.lacks.includes(c))); return k.length > 1 ? `${k.slice(0, -1).join(', ')} or ${k.at(-1)}` : k[0]; };
function preview(file, first) {
  const box = h('div', { class: 'import' }), d = dialog(`Import ${file.name}`, box), plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  const text = { new: 'New', update: 'Update', exists: 'Already there, skipped', skip: 'Not usable' }, rank = x => ({ skip: 0, exists: 3 })[x.action] ?? (x.warnings.length ? 1 : 2);
  const switchTo = k => guard(async () => { draw(k, await readCsv(file, k, true)); box.querySelector(`#im-${k}`).focus(); });
  const draw = (mode, r) => {
    const s = r.summary, go = s.new + s.update, used = r.rows.filter(x => x.action === 'new' || x.action === 'update').map(x => x.purchase).filter(counts);
    const without = (st, wish) => unpriced(used.filter(x => x.status === st && (wish == null || x.optional === wish)));
    box.replaceChildren(
      h('div', { class: 'shop-seg', role: 'group', 'aria-label': 'What to do with the file' }, Object.entries(MODES).map(([k, [label]]) => h('button', { type: 'button', id: `im-${k}`, 'aria-pressed': String(k === mode), onclick: k === mode ? null : switchTo(k) }, label))),
      h('p', { class: 'muted' }, MODES[mode][1]),
      h('p', { id: 'im-summary' }, h('b', {}, [`${s.new} new`, s.update && plural(s.update, 'update'), s.exists && `${s.exists} already there, skipped`, s.skip && `${s.skip} not usable`].filter(Boolean).join(', '))),
      s.incomplete ? h('div', { class: 'conf shop-field', id: 'im-incomplete' }, h('p', {}, `${plural(s.incomplete, 'row')} already there without ${lacking(r.rows)}, which this file has.`), h('button', { type: 'button', onclick: switchTo('update') }, 'Use Update and add')) : '',
      h('dl', { class: 'totals' }, money('Bought', null, s.bought_cents, without('bought')), money('To buy', null, s.to_buy_cents, without('to_buy', false)), used.some(x => x.optional && x.status === 'to_buy') ? optionalMoney(s.optional_cents, without('to_buy', true)) : null),
      r.ignored_columns.length ? h('p', { class: 'conf', data: { conf: 'e46' } }, h('b', {}, 'Columns not used: '), r.ignored_columns.join(', ')) : '',
      h('ol', { class: 'rows' }, [...r.rows].sort((a, b) => rank(a) - rank(b) || a.line - b.line).map(x => h('li', { data: { action: x.action } }, h('span', { class: 'pos' }, x.line),
        h('span', { class: 'what' }, h('strong', {}, x.purchase.name || x.part && x.part.name + side(x.part) || 'Row not read'), x.part ? h('span', { class: 'ref' }, `On the car: ${x.part.name}${side(x.part)}`) : x.action !== 'skip' && h('span', { class: 'ref' }, 'Extra part, not in the catalogue'),
          x.action !== 'skip' && h('span', { class: 'ref' }, [category(x.purchase), x.purchase.optional && 'optional', x.purchase.choice && `one of: ${x.purchase.choice}`].filter(Boolean).join(' · ')), x.problems.map(p => h('span', { class: 'bad' }, p)), x.warnings.map(w => h('span', { class: 'warn' }, w))),
        h('span', { class: 'state' }, text[x.action], x.purchase.unit_cents != null ? h('span', {}, euro(lineTotal(x.purchase))) : null)))),
      h('footer', {}, h('button', { type: 'button', onclick: () => d.close() }, 'Cancel'), h('button', { type: 'button', class: 'primary', disabled: !go, onclick: guard(async () => { await readCsv(file, mode, false); await api.refresh(); d.close(); toast(`Imported ${plural(go, 'row')}`); }) }, go ? `Import ${plural(go, 'row')}` : 'Nothing to import')));
  };
  draw('add', first);
}
