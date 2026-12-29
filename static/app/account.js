// Accounts, cars and own 3D models. Only on a server with accounts: it marks the page, everywhere else nothing here shows.
import { h, icon, toast, guard, dialog, confirmBox, field, copy } from './ui.js';
import * as api from './api.js';

const { accounts, car } = document.documentElement.dataset;
if (car) api.headers['x-e46-car'] = car;   // two tabs with different cars must not write to each other's

const get = url => api.call('GET', url), send = (method, url, body) => api.call(method, url, body ?? {});
const mb = n => n < 1e9 ? `${Math.ceil(n / 1048576)} MB` : `${(n / 1073741824).toFixed(1)} GB`;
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

/** below the title: which car is shown */
export function switcher(p) {
  if (!accounts) return null;
  watch(p);
  if (!me) return null;
  return h('div', { class: 'cars' },
    me.cars.length > 1 && field('Car', h('select', { id: 'car-open', onchange: guard(async e => { await send('POST', `/api/cars/${e.target.value}/open`); leave('/'); }) }, me.cars.map(c => h('option', { value: c.id, selected: c.id === me.car }, c.name)))),
    h('div', { class: 'actions' }, button('Rename', () => nameForm('Rename this car', carName(), async name => { await send('PATCH', `/api/cars/${me.car}`, { name }); await reload(); })), button('Details', detailsForm),
      me.cars.length < me.max_cars && button([icon('plus'), 'Add a car'], () => nameForm('Add a car', '', async name => { const c = await send('POST', '/api/cars', { name }); await send('POST', `/api/cars/${c.id}/open`); leave('/'); }, 'It starts empty, with the parts and model of an E46 sedan.')),
      me.cars.length > 1 && button('Delete', async () => { if (await confirmBox(`Delete ${carName()} with its photos, history and purchases? Download a backup first if in doubt.`, 'Delete this car')) { await api.call('DELETE', `/api/cars/${me.car}?confirm=${encodeURIComponent(carName())}`); leave('/'); } }, 'danger')));
}

function nameForm(title, value, save, hint) {
  const f = h('form', {}, field('Name', h('input', { id: 'acc-name', required: true, maxLength: 60, value }), hint), h('footer', {}, h('button', { type: 'submit', class: 'primary' }, 'Save'))), d = dialog(title, f);
  f.addEventListener('submit', guard(async () => { await save(f.querySelector('input').value.trim()); d.close(); }));
}
function detailsForm() {
  const F = { model: 'Model', body: 'Body', built: 'Built', type_code: 'Type code', engine: 'Engine', gearbox: 'Gearbox', steering: 'Steering', vin7: 'VIN serial' }, c = { ...api.store.catalog.car, ...api.store.state.car };
  const f = h('form', {}, h('div', { class: 'grid2' }, Object.entries(F).map(([k, l]) => field(l, h('input', { id: `det-${k}`, maxLength: 80, value: c[k] ?? '' })))), h('footer', {}, h('button', { type: 'submit', class: 'primary' }, 'Save'))), d = dialog('Details of the car', f);
  f.addEventListener('submit', guard(async () => { await api.patchCar(Object.fromEntries(Object.keys(F).map(k => [k, f.querySelector(`#det-${k}`).value.trim() || null]))); d.close(); }));
}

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
  if (!me) return [h('h1', {}, 'Profile'), h('p', { class: 'empty' }, accounts ? 'Loading' : 'This copy of the app has no accounts.')];
  return [h('h1', {}, 'Profile'),
    h('section', {}, h('h2', {}, 'Account'), h('p', {}, 'Logged in as ', h('b', {}, me.name)),
      h('div', { class: 'bar' }, h('p', {}, `${mb(me.used)} of ${mb(me.quota)} used`), h('div', {}, h('i', { style: `width:${Math.min(100, me.used / me.quota * 100)}%` }))),
      h('div', { class: 'actions' }, me.has_password && button('Change password', passwordForm), me.google === false && h('a', { class: 'btn', href: '/api/google/start' }, 'Connect Google'), me.google && me.has_password && button('Disconnect Google', async () => { if (await confirmBox('Log in only with your password from now on? Your other devices are logged out.', 'Disconnect Google')) { await api.call('DELETE', '/api/account/google'); await reload(); } }), button('Log out', () => out('/api/logout')), button('Log out everywhere', async () => { if (await confirmBox('Log out on all your devices?', 'Log out everywhere')) await out('/api/logout-everywhere'); }))),
    me.admin && people && adminSection(),
  ];
}
const out = async url => { await send('POST', url); leave('/login'); };

function passwordForm() {
  const f = h('form', {}, h('input', { type: 'text', autocomplete: 'username', value: me.name, hidden: true, readOnly: true }), secret('pw-old', 'Current password'), secret('pw-new', 'New password', true, 'At least 13 characters, with an upper and a lower case letter, a number and a symbol'), secret('pw-again', 'New password again', true), h('p', { class: 'muted' }, `Your other devices are logged out${me.google ? ' and Google is disconnected' : ''}.`), h('footer', {}, h('button', { type: 'submit', class: 'primary' }, 'Save password'))), d = dialog('Change password', f), v = id => f.querySelector(id).value;
  f.addEventListener('submit', guard(async () => {
    if (v('#pw-new') !== v('#pw-again')) throw new Error('The two new passwords are not the same');
    await send('PUT', '/api/account/password', { current: v('#pw-old'), new: v('#pw-new') }); d.close(); toast('Password changed'); await reload();
  }));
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
  const f = h('form', {}, field('Who is it for?', h('input', { id: 'inv-note', maxLength: 60 }), 'Only for your own list'), h('footer', {}, h('button', { type: 'submit', class: 'primary' }, 'Create link'))), d = dialog('Invite someone', f);
  f.addEventListener('submit', guard(async () => { const link = await send('POST', '/api/links', { note: f.querySelector('input').value.trim() }); d.close(); linkDialog('Invitation', link, 'Send this link. It works once, for 7 days.'); await reload(); }));
}
