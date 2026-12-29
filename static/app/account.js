// Accounts, cars and own 3D models. Only on a server with accounts: it marks the page, everywhere else nothing here shows.
import { h, icon, toast, guard, dialog, confirmBox, field, copy, km, today } from './ui.js';
import * as api from './api.js';

const { accounts, car } = document.documentElement.dataset;
if (car) api.headers['x-e46-car'] = car;   // two tabs with different cars must not write to each other's

const get = url => api.call('GET', url), send = (method, url, body) => api.call(method, url, body ?? {});
const mb = n => n < 1e9 ? `${Math.ceil(n / 1048576)} MB` : `${(n / 1073741824).toFixed(1)} GB`;
const long = t => new Date(t).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
const day = t => new Date(t).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
let fetched = 0, me = null, people = null, links = null, panel = null;

const redraw = () => { if (['car', 'profile'].includes(panel?.view.name)) panel.render(true); };
async function reload() {
  fetched = Date.now(); me = await get('/api/account');
  if (me.admin) [people, links] = await Promise.all([get('/api/people'), get('/api/links')]);
  redraw();
}
const leave = url => { location.href = url; };
const row = (title, sub, ...tools) => h('li', {}, h('div', {}, h('b', {}, title), h('span', {}, sub)), h('div', { class: 'tools' }, tools));
const button = (label, run, cls) => h('button', { type: 'button', class: cls, onclick: guard(run) }, label);
const secret = (id, label, fresh, hint) => field(label, h('input', { id, type: 'password', required: true, maxLength: 256, minLength: fresh ? 13 : 1, autocomplete: fresh ? 'new-password' : 'current-password' }), hint);

/** name of the open car; undefined without accounts */
export const carName = () => me?.cars.find(c => c.id === me.car)?.name;

/** below the title of the car tab: which car is shown */
export function switcher(p) {
  if (!accounts) return null;
  watch(p);
  if (!me) return null;
  return h('div', { class: 'cars' },
    me.cars.length > 1 && field('Car', h('select', { id: 'car-open', onchange: guard(e => openCar(e.target.value)) }, me.cars.map(c => h('option', { value: c.id, selected: c.id === me.car }, c.name)))),
    h('div', { class: 'actions' }, button([icon('pencil'), 'Edit details'], detailsForm), button([icon('car'), 'All your cars'], () => p.show({ name: 'profile' }))));
}
async function openCar(id) { await send('POST', `/api/cars/${id}/open`); leave('/'); }

/** A toast sits behind an open dialog, so a form shows its own errors. */
function formDialog(title, yes, save, ...kids) {
  const bad = h('p', { role: 'alert', class: 'model-error' }), go = h('button', { type: 'submit', class: 'primary' }, yes), f = h('form', {}, kids, bad, h('footer', {}, go)), d = dialog(title, f);
  f.addEventListener('submit', async e => {
    e.preventDefault(); go.disabled = true; bad.textContent = '';
    try { await save(id => f.querySelector(`#${id}`).value); d.close(); } catch (err) { bad.textContent = err.message; } finally { go.disabled = false; }
  });
}
function nameForm(title, value, save, hint) {
  formDialog(title, 'Save', v => save(v('acc-name').trim()), field('Name', h('input', { id: 'acc-name', required: true, maxLength: 60, value }), hint));
}

const isDate = v => /^\d{4}-\d\d-\d\d$/.test(v ?? '');
/** The build date used to be free text, like July 1999. */
export const built = v => isDate(v) ? long(`${v}T00:00`) : v;
const openInfo = () => ({ ...api.store.catalog.car, ...api.store.state.car });
/** of the open car */
function detailsForm() {
  const c = openInfo(), F = { model: 'Model', body: 'Body', engine: 'Engine', gearbox: 'Gearbox', steering: 'Steering', type_code: 'Type code' }, was = { ...c, built: isDate(c.built) ? c.built : null };
  const vin = h('input', { id: 'det-vin', maxLength: 17, value: c.vin ?? '', pattern: '[A-HJ-NPR-Za-hj-npr-z0-9]{17}', title: '17 letters and numbers, without I, O and Q', autocomplete: 'off', spellcheck: false });
  formDialog('Details of the car', 'Save', async v => {
    const patch = {};   // only what was changed: the rest stays with the catalogue
    for (const k of ['plate', 'built', 'vin', ...Object.keys(F)]) { let x = v(`det-${k}`).trim() || null; if (x && (k === 'plate' || k === 'vin')) x = x.toUpperCase(); if (x !== (was[k] ?? null)) patch[k] = x; }
    await api.patchCar(patch);
  }, h('div', { class: 'grid2', style: 'align-items:start' }, field('Number plate', h('input', { id: 'det-plate', maxLength: 12, value: c.plate ?? '' })), field('Build date', h('input', { id: 'det-built', type: 'date', max: today(), value: was.built ?? '' }), c.built && !was.built && `Now: ${c.built}`)),
  field('VIN', vin, `17 letters and numbers, without I, O and Q${c.vin7 && !c.vin ? `. So far only the serial, ${c.vin7}` : ''}`),
  h('div', { class: 'grid2' }, Object.entries(F).map(([k, l]) => field(l, h('input', { id: `det-${k}`, maxLength: 80, value: c[k] ?? '' })))));
}

/** One car of the profile page. The open one comes from memory, so that a change shows at once. */
function card(c) {
  const open = !me || c.id === me.car, { parts, pins } = api.store.state, i = open ? openInfo() : c.info;
  const todo = open ? Object.values(parts).filter(s => s.status === 'todo').length : c.todo, damage = open ? pins.filter(p => p.status !== 'fixed').length : c.damage;
  const rows = [['Build date', built(i.built) ?? 'Not set'], ['Number plate', i.plate || 'Not set'], ['VIN', i.vin ?? (i.vin7 ? `Serial ${i.vin7}` : 'Not set')], ['Model', i.model], ['Body', i.body], ['Engine', i.engine], ['Gearbox', i.gearbox], ['Steering', i.steering], ['Type code', i.type_code], ['Odometer', km(i.km)]];
  return h('article', { class: 'car-card', data: { open } },
    h('header', {}, icon('car'), h('div', {}, h('h3', {}, c.name), h('small', {}, `${todo} to replace, ${damage} open damage mark${damage === 1 ? '' : 's'}`)), me && open && h('span', { class: 'tag' }, 'Open now')),
    h('dl', {}, rows.map(([a, b]) => b && [h('dt', {}, a), h('dd', {}, b)])),
    h('div', { class: 'actions' }, open ? button([icon('pencil'), 'Edit details'], detailsForm) : button('Open this car', () => openCar(c.id), 'primary'),
      me && button('Rename', () => nameForm('Rename this car', c.name, async name => { await send('PATCH', `/api/cars/${c.id}`, { name }); await reload(); })),
      me?.cars.length > 1 && button('Delete', async () => { if (await confirmBox(`Delete ${c.name} with its photos, history and purchases? Download a backup first if in doubt.`, 'Delete this car')) { await api.call('DELETE', `/api/cars/${c.id}?confirm=${encodeURIComponent(c.name)}`); if (open) leave('/'); else await reload(); } }, 'danger')));
}
const addCar = () => nameForm('Add a car', '', async name => { const c = await send('POST', '/api/cars', { name }); await openCar(c.id); }, 'It starts empty, with the parts and model of an E46 sedan.');

/** at the end of the car tab */
export function model() {
  if (!me) return null;
  const m = me.model, own = [m.body && 'body.glb', m.mech && 'mech.glb', m.catalog && 'catalogue'].filter(Boolean);
  return h('section', {}, h('h2', {}, '3D model'), h('p', { class: 'muted' }, own.length ? `Your own: ${own.join(', ')}.${m.only_body || own.length === 3 ? '' : ' The rest is the built-in E46.'}` : m.links ? 'The built-in E46, with your own links to parts.' : 'The built-in E46 sedan. Another car can have its own model and parts.'),
      h('div', { class: 'actions' }, button('Upload a model', modelForm), m.links || m.catalog ? button('Back to the built-in E46', async () => { if (await confirmBox('Remove your model and catalogue from this car? Status, photos and purchases stay.', 'Remove model')) { await api.call('DELETE', '/api/model'); leave('/'); } }, 'danger') : null));
}
function watch(p) { panel = p; if (Date.now() - fetched > 2e4) { fetched = Date.now(); reload().catch(e => toast(e.message)); } }
/** the page behind the profile button */
export function profile(p) {
  if (accounts) watch(p);
  if (!me) return [h('h1', {}, 'Profile'), accounts ? h('p', { class: 'empty' }, 'Loading') : [h('p', { class: 'empty' }, 'This copy of the app has no account.'), h('section', {}, h('h2', {}, 'Your car'), card({ name: openInfo().name }))]];
  return [h('h1', {}, 'Profile'),
    h('section', { class: 'me' }, h('dl', {},
      h('dt', {}, 'Email'), h('dd', {}, me.name, me.admin && h('span', { class: 'tag' }, 'Admin')),
      h('dt', {}, 'Member since'), h('dd', {}, long(me.since)),
      h('dt', {}, 'Password'), h('dd', {}, me.has_password ? [h('span', { role: 'img', 'aria-label': 'Hidden' }, '••••••••••'), h('button', { type: 'button', class: 'plain', id: 'pw-edit', 'aria-label': 'Change password', title: 'Change password', onclick: passwordForm }, icon('pencil'))] : 'None, you log in with Google'),
      me.google != null && [h('dt', {}, 'Google'), h('dd', {}, me.google ? 'Connected' : 'Not connected', me.google === false && h('a', { class: 'btn', href: '/api/google/start' }, 'Connect'), me.google && me.has_password && button('Disconnect', async () => { if (await confirmBox('Log in only with your password from now on? Your other devices are logged out.', 'Disconnect Google')) { await api.call('DELETE', '/api/account/google'); await reload(); } }))])),
    h('section', {}, h('h2', {}, `Cars (${me.cars.length})`), me.cars.map(card), me.cars.length < me.max_cars ? h('button', { type: 'button', class: 'wide-btn', onclick: addCar }, icon('plus'), 'Add a car') : h('p', { class: 'muted' }, `An account has at most ${me.max_cars} cars.`)),
    h('section', {}, h('h2', {}, 'Storage'), h('div', { class: 'bar' }, h('p', {}, `${mb(me.used)} of ${mb(me.quota)} used`), h('div', {}, h('i', { style: `width:${Math.min(100, me.used / me.quota * 100)}%` })))),
    h('section', {}, h('h2', {}, 'Log out'), h('div', { class: 'actions' }, button('Log out', () => out('/api/logout')), button('Log out everywhere', async () => { if (await confirmBox('Log out on all your devices?', 'Log out everywhere')) await out('/api/logout-everywhere'); }))),
    me.admin && people && adminSection(),
  ];
}
const out = async url => { await send('POST', url); leave('/login'); };

function passwordForm() {
  formDialog('Change password', 'Save password', async v => {
    if (v('pw-new') !== v('pw-again')) throw new Error('The two new passwords are not the same');
    await send('PUT', '/api/account/password', { current: v('pw-old'), new: v('pw-new') }); toast('Password changed'); await reload();
  }, h('input', { type: 'text', autocomplete: 'username', value: me.name, hidden: true, readOnly: true }), secret('pw-old', 'Current password'), secret('pw-new', 'New password', true, 'At least 13 characters, with an upper and a lower case letter, a number and a symbol'), secret('pw-again', 'New password again', true), h('p', { class: 'muted' }, `Your other devices are logged out${me.google ? ' and Google is disconnected' : ''}.`));
}

function modelForm() {
  const file = (id, label, accept, hint) => field(label, h('input', { id, type: 'file', accept }), hint);
  const status = h('p', { role: 'status', class: 'model-error' });
  const f = h('form', {}, h('p', { class: 'muted' }, 'Send only what you want to change. Meshes are named zone__part, like hood__panel, in metres, with the front towards +Z.'),
    file('mo-body', 'Body (.glb)', '.glb', 'Up to 64 MB, exported without compression'), h('label', { class: 'switch' }, h('input', { type: 'checkbox', id: 'mo-only', checked: me.model.only_body }), 'This file is the whole car, leave out the built-in underside and engine'),
    file('mo-mech', 'Underside and engine (.glb)', '.glb'), file('mo-links', 'Which mesh is which part (models.json)', '.json'), file('mo-catalog', 'Parts catalogue (catalog.json)', '.json'),
    h('p', {}, 'To start from: ', h('a', { href: '/models/models.json', download: 'models.json' }, 'current models.json'), ', ', h('a', { href: '/api/catalog', download: 'catalog.json' }, 'current catalog.json')),
    status, h('footer', {}, h('button', { type: 'submit', class: 'primary' }, 'Upload')));
  const d = dialog('Upload a model', f);
  f.addEventListener('submit', async e => {
    e.preventDefault(); const go = f.querySelector('[type=submit]'), form = new FormData(); go.disabled = true; status.textContent = 'Uploading and checking';
    for (const k of ['body', 'mech', 'links', 'catalog']) { const x = f.querySelector(`#mo-${k}`).files[0]; if (x) form.append(k, x); }
    const only = f.querySelector('#mo-only').checked; form.append('only_body', only ? '1' : '0');
    if (only === me.model.only_body && ![...f.querySelectorAll('[type=file]')].some(x => x.files.length)) { status.textContent = 'Choose a file first.'; go.disabled = false; return; }
    try {
      const r = await api.call('POST', '/api/model', form); d.close();
      if (r.dropped) await confirmBox(`Uploaded. ${r.dropped} links to parts were left out, because the mesh or the part is no longer there. Upload a models.json to link the new ones.`, 'Show the car');
      leave('/');
    } catch (err) { status.textContent = err.message; go.disabled = false; }
  });
}

function linkDialog(title, link, text) {
  const url = link.url ?? location.origin + link.path;
  dialog(title, h('div', { class: 'link' }, h('p', {}, text), h('input', { id: 'acc-link', readOnly: true, value: url, 'aria-label': 'Link', onfocus: e => e.target.select() }), h('footer', {}, h('button', { type: 'button', class: 'primary', onclick: () => copy(url) }, icon('copy'), 'Copy link'))));
}
function adminSection() {
  const change = (method, url, body) => async () => { await api.call(method, url, body); await reload(); };
  return h('section', {}, h('h2', {}, 'People'), h('p', { class: 'muted' }, 'You cannot see their cars.'),
    h('ol', { class: 'log people' }, people.people.map(p => row(p.name, [p.admin && 'Admin', p.disabled && 'Disabled', !p.has_password && !p.google && 'No password yet', `${p.cars} car${p.cars === 1 ? '' : 's'}, ${mb(p.used)}`].filter(Boolean).join(' · '),
      p.name !== me.name && [button('Password link', async () => { linkDialog(`New password for ${p.name}`, await send('POST', `/api/people/${p.id}/reset`), 'Works once, for 24 hours. The old password works until it is used.'); await reload(); }),
        button(p.disabled ? 'Enable' : 'Disable', change('PATCH', `/api/people/${p.id}`, { disabled: !p.disabled })),
        button('Delete', async () => { if (await confirmBox(`Delete ${p.name} with all cars, photos and history? This cannot be undone.`, `Delete ${p.name}`)) await change('DELETE', `/api/people/${p.id}?confirm=${encodeURIComponent(p.name)}`)(); }, 'danger')]))),
    links.length ? h('h3', {}, 'Open links') : null,
    links.length ? h('ol', { class: 'log people' }, links.map(l => row(l.reset_for ? `Password for ${l.reset_for}` : l.note || 'Invitation', `Until ${day(l.expires_at)}`, button('Withdraw', change('DELETE', `/api/links/${l.id}`))))) : null,
    h('button', { type: 'button', class: 'wide-btn', onclick: inviteForm }, icon('plus'), 'Invite someone'));
}
function inviteForm() {
  formDialog('Invite someone', 'Create link', async v => { const link = await send('POST', '/api/links', { note: v('inv-note').trim() }); linkDialog('Invitation', link, 'Send this link. It works once, for 7 days.'); await reload(); }, field('Who is it for?', h('input', { id: 'inv-note', maxLength: 60 }), 'Only for your own list'));
}
