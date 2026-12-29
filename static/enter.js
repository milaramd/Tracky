// Logging in, new accounts, invitations, new passwords and what went wrong at Google: one form, by address.
const PAGES = {
  '/login': { title: 'Log in', button: 'Log in', fields: ['name', 'password'], url: '/api/login' },
  '/register': { title: 'Create an account', button: 'Create account', fields: ['name', 'password', 'again'], url: '/api/register' },
  '/setup': { title: 'First account', button: 'Create account', intro: 'This account manages the others.', fields: ['code', 'name', 'password', 'again'], url: '/api/setup' },
  '/invite': { title: 'Your account', button: 'Create account', intro: 'You were invited to keep your own car here. Enter your email and choose a password.', fields: ['name', 'password', 'again'], url: '/api/links/use' },
  '/reset': { title: 'New password', button: 'Save password', fields: ['password', 'again'], url: '/api/links/use' },
};
const GOOGLE = {
  taken: 'There is already an account with this email. Log in with its password, then connect Google under Car > Account.',
  connected: 'Another Google account is connected to this account. Disconnect it first.',
  other: 'This Google account already belongs to another account here.',
  closed: 'There is no account for this Google account, and new ones are by invitation only.',
  unverified: 'Google has not verified the email address of this account.',
  disabled: 'This account is disabled.',
  cancelled: 'Google was not used.',
  expired: 'This took too long or was started in another browser. Try again.',
  busy: 'Too many attempts, try again in 15 minutes.',
};
const $ = id => document.getElementById(id), page = PAGES[location.pathname] ?? PAGES['/login'], form = $('enter'), token = location.hash.slice(1), linked = page.url === '/api/links/use';

async function send(url, body) {
  let res;
  try { res = await fetch(url, body && { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }); } catch { throw new Error('The server is not answering.'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.error ?? `Request failed (${res.status})`), { status: res.status });
  return data;
}

function show(intro) {
  document.title = `${page.title} · E46`; $('title').textContent = page.title; $('go').textContent = page.button; $('go').hidden = false;
  $('intro').textContent = intro ?? ''; $('intro').hidden = !intro;
  for (const f of page.fields) { $(`f-${f}`).hidden = false; form.elements[f].required = true; }
  const fresh = page.fields.includes('again'), pw = form.elements.password;
  pw.autocomplete = fresh ? 'new-password' : 'current-password';
  if (fresh) { pw.minLength = 13; pw.after(Object.assign(document.createElement('small'), { textContent: 'At least 13 characters, with an upper and a lower case letter, a number and a symbol' })); }
  form.elements[page.fields[0]].focus();
}

form.addEventListener('submit', async e => {
  e.preventDefault(); $('error').textContent = '';
  const body = Object.fromEntries(page.fields.map(f => [f, form.elements[f].value]));
  if ('again' in body && body.again !== body.password) { $('error').textContent = 'The two passwords are not the same.'; form.elements.again.select(); return; }
  delete body.again; if (linked) body.token = token;
  $('go').disabled = true;
  try {
    await send(page.url, body);
    await send('/api/account').catch(err => { throw err.status === 401 ? new Error(location.protocol === 'http:' ? 'The browser did not keep the login: open this page with https://' : 'Accepted, but this account cannot be used at the moment.') : err; });
    location.replace('/');
  } catch (err) { $('error').textContent = err.message; $('go').disabled = false; }
});

function other(text, url) { $('other').textContent = text; $('other').href = url; $('other').hidden = false; }

if (location.pathname === '/google') {
  document.title = 'Google · E46'; $('title').textContent = 'Google'; $('error').textContent = GOOGLE[token] ?? 'Google did not answer as expected, try again.'; other('Back', '/');
} else if (linked) {
  send('/api/links/open', { token }).then(({ name }) => show(name ? `For the account ${name}. This ends all its sessions.` : page.intro), err => { $('title').textContent = page.title; $('error').textContent = err.message; });
} else {
  show(page.intro);
  if (page !== PAGES['/setup']) send('/api/login').then(({ signup, google }) => {
    $('google').hidden = !google;
    if (page === PAGES['/register']) other('I have an account', '/login'); else if (signup) other('Create an account', '/register');
  }, err => { $('error').textContent = err.message; });
}
addEventListener('hashchange', () => location.reload());
