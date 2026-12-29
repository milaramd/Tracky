# Backend contract
Rust, axum + tokio + SQLite (rusqlite bundled), single binary `e46`, frontend in ./static embedded with rust-embed (in debug: from disk). JSON everywhere, snake_case. Errors: {"error":"..."} with proper status.
Env: E46_BIND (default 127.0.0.1:8046), E46_DATA (default ./data-dir; holds e46.db, photos/, thumbs/), E46_PASSWORD (optional: when set, everything except /login, POST /api/login, /healthz and login assets needs a session cookie; HttpOnly, SameSite=Lax, 90 days, Secure when E46_SECURE_COOKIE=1; constant-time compare; simple login throttling). Refuse to start on a non-loopback address without a password unless E46_ALLOW_OPEN=1.
Catalogue: ./data/catalog.json embedded (E46_DATA/catalog.json overrides if present); ./data/seed.json applied once on first DB creation.
catalog.json: {"car":{...},"categories":[{"mg","name","diagrams":[{"id","name","zone","parts":[{"id":"31-wishbone/1","pos","name","oem","qty","side","notes","old_refs":[],"alt":[{"brand","ref"}],"conf","source"}]}]}]}
seed.json: {"car":{"km":290000,...},"part_states":[{"part_id","status","priority","note"}],"custom_parts":[...],"pins":[]}
Endpoints
GET  /healthz
GET  /api/catalog            catalogue as is (ETag, gzip)
GET  /api/state              {car:{}, parts:{part_id:State}, custom_parts:[], pins:[], photos:[], purchases:[], part_categories:{part_id:category} (parts that have a state), shopping_view:{}, counts:{}, version}
PATCH /api/car               merge of arbitrary small JSON (name, vin7, km, plate, colour...)
PUT  /api/parts/{*part_id}   partial State: {status, priority, note, oem_override, ref_checked, chosen_brand, chosen_ref}; returns State
     status in: none, ok, watch, todo, ordered, replaced. priority 0..3
     setting status=replaced does not create an event by itself
GET  /api/events?part_id=    newest first
POST /api/events             {part_id, kind: replaced|inspected|ordered|note, date:"YYYY-MM-DD", km, cost_cents, brand, ref, note}; kind replaced -> part status replaced, ordered -> ordered; and car.km is raised if km is higher (all in one transaction)
PATCH/DELETE /api/events/{id}
GET  /api/purchases          newest first; also included in /api/state as `purchases`. This ledger is the ONLY source of money totals.
POST /api/purchases, PATCH/DELETE /api/purchases/{id}   Purchase = {id, part_id|null, name|null, kind: part|fluid|labour|shipping|other, brand, ref, shop, url, qty 1..999 (default 1), unit_cents|null, status: to_buy|bought (default to_buy), bought_on|null, note, category|null (free text, max 60), optional:bool, choice|null (max 100), created_at}
     Responses also carry two computed fields, ignored on input: default_category|null = where it belongs while category is null: from the main group of its part (custom parts: from the catalogue parts of the same zone), else Service for fluid|labour, Shipping for shipping. pick|null = with the same `choice` text (case ignored) as others: counted (the cheapest one still to buy, stands for all in the totals), other, or not_needed (another one is bought).
     optional = nice to have: its own total, and while it is to buy it does not move its part's status. A purchase that becomes optional takes its part off `todo` again if it had put it there and priority and note are still empty.
     needs name or part_id (400 otherwise); url must be http(s); part_id must exist. A purchase created as bought, or changed to bought, with the bought_on key absent -> today; an explicit null means the date is not known and stays null. status to_buy clears bought_on.
     In the same transaction a linked part follows: to_buy -> part status todo if it was none|ok|watch; bought -> ordered if it was none|ok|watch|todo; replaced is never changed. Only when the purchase is created or its status/part_id changes. Deleting a purchase leaves the part alone. Deleting a custom part keeps its purchases: part_id -> null, name filled in.
POST /api/purchases/import?mode=add|update&dry_run=1   mode add (default): what is already there is not touched, its row is reported as `exists`. mode update: matching rows are updated. body = raw CSV (max 1 MB, 2000 rows), any content type. Without dry_run it is applied, all or nothing.
     returns {applied:bool, columns:[recognised], ignored_columns:[...], rows:[{line, action: new|update|exists|skip, problems:[text], warnings:[text], purchase:{...as it would be stored}, part:{id,name,side}|null, matched_by: part_id|number|null, part_status|null, lacks:[category|optional|choice] (what the file has and an `exists` purchase does not)}], summary:{new,update,exists,incomplete (exists rows with lacks),skip,to_buy_cents,optional_cents,bought_cents,unpriced}} (exists and skip rows are not in the money; alternatives count once)
     rows with problems are skipped, the rest go in. Blank lines are ignored.
     Columns (header row required, order free, case/accents/spaces/underscores ignored): id, part (free name), part_id, oem, side (L|R|left|right|izquierda|derecha...), kind, brand, ref, shop, link, qty, unit_price, status (to_buy|bought|fitted), date, priority (0..3 or none|low|medium|urgent), category, optional (yes|no), choice, note, old_ref (import only). A missing column or blank cell keeps the stored value. English and Spanish aliases (price/precio, url/enlace, cantidad, marca, referencia, estado, fecha, nota, tienda, comprado, pendiente, montado...).
     Delimiter , ; or tab detected; UTF-8 with or without BOM, and Windows-1252. Prices: 12.5, 12,50, 1.234,56, "12,50 €". Dates: YYYY-MM-DD, DD/MM/YYYY, DD/MM/YY.
     Part matching: part_id, else oem (spaces/dashes ignored) against catalogue oem, old_refs, alt refs, oem_override, custom parts; then `ref` the same way. Several hits: filter by side, then prefer a part that already has this purchase (same ref + shop; its status may have moved on since the first import), then a part whose status is todo/ordered/watch, then an exact oem hit, then first; warn if still ambiguous. No hit: purchase is stored unlinked, without a warning (part: null); only a part_id that does not exist gets one.
     status fitted = bought + part status replaced + one `replaced` event (date, brand, ref, no cost) unless that part already has a replaced event on that date. priority goes to the part state.
     A bought row without a date keeps bought_on null (no guess). A fitted row without a date sets the part to replaced but logs no event, with a warning.
     mode add: same matching, but a row with another brand than the stored purchase is another product and goes in; an id only counts when part, name and brand agree (it may come from another copy of the app); a part's priority is only set when it has none.
     old_ref: the number the purchase had until now. A row that finds no match otherwise then takes the purchase of the same part or name with that number, whatever its brand and shop. A purchase without a number also matches by part or name plus shop.
     Re-import does not duplicate: match by id, else by (part_id or lower-case name) + ref + shop + status-independent; update only non-empty cells. Each stored purchase answers to one row, so two equal rows stay two purchases.
GET  /api/purchases.csv      same columns, comma, UTF-8 BOM, CRLF, round-trips through import. Content-Disposition attachment; filename e46-shopping.csv
PUT  /api/settings/shopping   {categories:[text] (empty = all, "" = without category), show: all|to_buy|bought, optional:bool, sort: priority|category|price|name|date}; read back as shopping_view in /api/state. Not in the backup.
PUT  /api/settings/look       {place: folder in static/places or "studio", glass:bool, clear: 0..95 (percent), mode: auto|dark|light, marks:bool (damage marks on the model)}; read back as look in /api/state, null until chosen. Not in the backup.
PUT  /api/settings/tune       {now: what the model wears, saved: [{name, set}]}, kept as it comes; read back as tune in /api/state.
PUT  /api/settings/prefs      {tab: work|shopping|damage|catalog|car, layer: body|under|wheels|engine|interior, status:bool, sharpness: saver|balanced|sharp, speed: 40..200 (percent), glide:bool, names:bool, turntable:bool, text: normal|large|larger, distance: km|mi (only shown, stored in km), awake:bool}. A missing key gets its default, so {} resets. Read back as prefs in /api/state, always complete. Not in the backup.
GET  /api/prices?q=          live offers from the eBay Browse API (EBAY_ES, new, fixed price, ships to Spain): {configured:bool, offers:[{title, price_cents, shipping_cents|null, seller, url}]} cheapest total first, max 20. Without keys: {configured:false, offers:[]}. Upstream trouble -> 502 with a readable error.
GET/PUT /api/settings/ebay   {configured:bool} / {client_id, client_secret} (both empty = remove). PUT checks the keys by requesting a token first; 400 when eBay refuses them. The secret is never returned, logged or put in the backup.
     Migration: part_states.shop_url/price_cents and events.cost_cents become purchases (no double counting: skip a part_state price when that part has an event with a cost). shop_url/price_cents then leave PartState. events.cost_cents stays readable as history but is not used for totals. Backups without `purchases` (older app) must import with the same conversion.
POST /api/custom-parts, PATCH/DELETE /api/custom-parts/{id}   {zone, diagram_id?, name, oem, qty, side, notes}; ids like "custom/12", use the same State mechanism (delete removes state, events; photos too)
POST /api/pins, PATCH/DELETE /api/pins/{id}   {zone, kind: dent|scratch|rust|crack|chip|leak|wear|other, severity 1..3, pos:[x,y,z], normal:[x,y,z], title, note, status: open|fixed, found_on, size_mm}
POST /api/photos             multipart: file (repeatable), target_type (car|zone|part|pin), target_id, caption, taken_on ; returns [Photo]. Accept JPEG/PNG/WebP up to 40 MB each; HEIC -> 415 with a clear message. Sniff content, not extension. Apply EXIF orientation, read EXIF date into taken_on if empty, STRIP metadata (GPS!) by re-encoding: stored JPEG max side 4096 q88, thumb max side 480. Decode in spawn_blocking with pixel limits.
GET  /photos/{id}.jpg, /thumbs/{id}.jpg (immutable cache headers), PATCH /api/photos/{id} (caption, target_*, taken_on), DELETE /api/photos/{id} (files too)
Photo: {id,target_type,target_id,caption,taken_on,width,height,created_at}
GET  /api/export             zip: backup.json (state+all events, version 3; 1 and 2 are still read) + photos/ ; POST /api/import (same zip; replaces everything, only with ?confirm=replace; zip-slip and zip-bomb safe)
Static: / -> index.html, correct mime for .glb (model/gltf-binary), .js, .woff2; gzip/br for text and glb; ETag. Security headers incl. CSP: default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self' blob:; worker-src 'self' blob:.
CSRF: reject state-changing requests whose Origin (if present) does not match Host. Validate all inputs (lengths, enums, finite numbers). WAL mode, foreign keys, migrations via user_version.

# Accounts (E46_USERS=1)
Each car is its own App with its own database and router (src/accounts/cars.rs). src/accounts/mod.rs finds the session, opens the car and passes the request on: every endpoint above works unchanged on the car that the session has open. Handlers never see another car. In local mode none of the endpoints below exist.
The name of an account is an email address; nothing checks that it belongs to the person. A password has 13 to 256 characters, with an upper and a lower case letter, a number and a symbol.
Session cookie `__Host-e46_session` (HttpOnly, Secure, SameSite=Lax, 90 days), stored as a hash. Writes need a matching Origin (Host, and E46_URL if set) and no foreign Sec-Fetch-Site. Header `x-e46-car: <id>` (sent by the page): 409 when the session has another car open. 401 without a session, 507 when the storage is full, 429 after 10 failed logins per address or 20 per account in 15 minutes.
GET  /login /register /setup /invite /reset /google       static/enter.html. /google explains why Google did not work, the reason is behind the #
POST /api/setup              {code, name, password}: first account, admin; 409 once there is one
GET  /api/login              {signup, google}: what the login page offers
POST /api/login              {name, password}
POST /api/register           {name, password}: new account, logs in. 403 without E46_SIGNUP or before the first account, 409 if taken, 429 after 5 per address in 15 minutes
GET  /api/google/start       to Google and back to /api/google/callback, then to / or /google#reason. Logged in: connects Google to this account. Otherwise logs in, or creates an account like /api/register. An account that merely has the same address is never opened: it says `taken`
DELETE /api/account/google   disconnects it and ends all other sessions; 409 without a password
POST /api/logout, /api/logout-everywhere
POST /api/links/open         {token} -> {name|null}; name = whose password the link sets
POST /api/links/use          {token, name?, password}: creates the invited account or sets the password; logs in. Links work once
GET  /api/account            {name, admin, has_password, google:true|false|null (not offered), cars:[{id,name}], car, max_cars, used, quota, model}
PUT  /api/account/password   {current, new}: ends all other sessions, disconnects Google (so does a password link)
POST /api/cars {name}, PATCH /api/cars/{id} {name}, DELETE /api/cars/{id}?confirm=<name>, POST /api/cars/{id}/open (this session only). At most 10
GET/POST/DELETE /api/model   own 3D model of the open car. POST multipart: body, mech (GLB), links (models.json), catalog (catalog.json), only_body=1 (leave out the built-in mech.glb). All or nothing; returns {nodes, linked, dropped}. 400 says what is wrong. DELETE goes back to the built-in one
GET  /models/{file}          own file, else the built-in one
Admin: GET /api/people, PATCH /api/people/{id} {disabled}, DELETE /api/people/{id}?confirm=<name>, POST /api/people/{id}/reset -> {path, url|null}; GET/POST /api/links {note} -> {path, url|null}, DELETE /api/links/{id}
Command line: e46 user add EMAIL [--admin], user reset EMAIL, user list, copy FOLDER
