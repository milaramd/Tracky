# e46

Tracks the parts and body damage of one car. A single Rust binary with the frontend
built in; data lives in SQLite plus a directory of photos.

## Quick start

```sh
cargo run --release                    # http://127.0.0.1:8046, data in ./data-dir
```

A new data folder starts with the work list from `data/seed.json`. To bring your own data along, use Download backup on the phone
and Restore backup here (Settings).

To open it from a phone on the same network, set a password:

```sh
E46_BIND=0.0.0.0:8046 E46_PASSWORD=something-long ./target/release/e46
```

### Not in the repository

- `android/e46.keystore` and `android/signing.properties`: the key the phone app is signed with. Android only installs an update over the
  old app if it has the same signature, so keep a copy somewhere safe and never commit it. Without them the build uses the debug key.
- `android/app/src/main/assets/initial.zip`: data a fresh install of the phone app starts with. Optional.
- `tools/*.blend`: the working files of the 3D model. Only the scripts in `tools/` need them; the finished models are in `static/`.
  Those scripts (not the ones in `tools/kit/`) use the path `/home/claude/e46`, so link it to your copy first: `sudo mkdir -p /home/claude && sudo ln -s "$PWD" /home/claude/e46`.

## Shopping and costs

The Shopping tab holds everything bought or still to buy, with prices and links; its totals are the only place money is counted.
Import CSV shows a preview first. **Only add** leaves everything that is there alone, **Update and add** also changes matching rows. `optional` (yes/no) is for nice-to-have things, rows with the same `choice` are alternatives and only the cheapest counts. `old_ref` finds a row whose number was corrected. Columns (any order, English or Spanish headers): `part, part_id, oem, side, kind, brand, ref, shop, link, qty, unit_price, status, date, priority, note, category, optional, choice`.
`status` is `to_buy`, `bought` or `fitted`. Rows are matched to the car by `part_id` or by part number. Download CSV gives the same format, so a list can be edited in a spreadsheet and imported again.
"Find prices" uses the eBay API with your own developer keys (Settings > Price search).


## Tuning and places

- `static/kit/<id>.glb` and `.json`: wheels and body parts to try on. Made by the scripts in `tools/kit/`; `python3 tools/kit/finish.py` then bakes the shading into them,
  takes the preview pictures and writes `kit.json` (`--thumbs` takes all pictures again). `wheels*.py`, `body_*.py` and `lamps_*.py` rebuild only the ids you name.
  In the `.json`: `replaces` is what comes off the car, `needs` the bumpers a lip, diffuser or exhaust fits (`null` is the original one), `facts` the entry
  in `data/mods.json` (approval and products) when it is not the part's own id or slot. Materials `halo`, `led-white` and `led-red` light up with the lamps.
- `static/places/<id>/`: surroundings. `pano.webp` is a 360 degree picture, `place.glb` the simple geometry it is projected on, `place.json` the lights.
  `tools/places/<id>.py` rebuilds one, `python3 tools/places/check.py <id> out.png` shows it with the car, `python3 tools/places/index.py` lists them for the app.
- Shading (`_AO` in the models) comes from `tools/bake_ao.py`, the shadow on the ground from `tools/bake_shadow.py`; run both after `tools/build_models.py`.
- To lower the car the app raises wheels and ground (`static/app/build.js`), so damage marks and part positions never move.

## Phone app

`android/` wraps the same server and page in an APK. It works offline: the server runs inside the app, on a port only the
phone can reach, and the data stays in the app's own storage. Phone and server are separate copies: move data with
Settings > Download backup / Restore backup (a restore replaces everything).

```sh
export ANDROID_HOME=~/Android/Sdk          # platform 36, build-tools 36.0.0, an NDK (r28 or newer)
rustup target add aarch64-linux-android
cd android && ./gradlew assembleRelease    # app/build/outputs/apk/release/app-release.apk
```

- `android/tracky.apk` is the last build, for phones with a 64-bit ARM processor. It is built without `initial.zip`: this repository is public.
- `signing.properties` and `e46.keystore` sign it. Keep both: Android only installs an update signed with the same key,
  otherwise you have to uninstall first, which deletes the data. Raise `version` in `Cargo.toml` for each update: the app name, the version shown under Car and the Android version all come from it.
- `app/src/main/assets/initial.zip` is the data a fresh install starts with (a zipped data dir). Without it the app starts
  with the plain work list.
- `-Pabi=arm64-v8a,x86_64` also builds for the emulator.

## Run from source

```sh
cargo run --release        # http://127.0.0.1:8046, data in ./data-dir
```

A debug build (`cargo run`) reads `static/` and `data/` from disk, so frontend changes
only need a page reload.

| Variable | Default | |
|---|---|---|
| `E46_BIND` | `127.0.0.1:8046` | Address and port |
| `E46_DATA` | `./data-dir` | Database, photos and thumbnails |
| `E46_PASSWORD` | – | Asks for this password. Changing it ends all sessions |
| `E46_SECURE_COOKIE` | `0` | Set to `1` when served over HTTPS |
| `E46_ALLOW_OPEN` | `0` | Without a password the app only starts on a loopback address; `1` lifts that |
| `E46_EBAY_ID`, `E46_EBAY_SECRET` | – | eBay developer keys for live prices, instead of those entered in the app. Looking up a price is the only time the app goes online |

`data/seed.json` fills a new database once. A `catalog.json` or `seed.json` in
`E46_DATA` takes precedence over the built-in one; restart after changing the catalogue.

`E46_USERS=1` turns on accounts, see below; `E46_PASSWORD` and `E46_ALLOW_OPEN` do not apply then.

| Variable | Default | |
|---|---|---|
| `E46_USERS` | `0` | `1`: several accounts, each with their own cars |
| `E46_URL` | – | Public address, like `https://sofreg.it`: used in links, and writes from any other site are refused |
| `E46_TRUSTED_PROXIES` | – | Addresses or networks whose `X-Forwarded-For` is believed, like `127.0.0.1,::1`. Without it all visitors behind the proxy share one limit for failed logins |
| `E46_QUOTA_MB` | `2048` | Storage per account |
| `E46_SIGNUP` | `0` | `1`: anybody can create an account, up to 100 in all. Email addresses are not verified |
| `E46_GOOGLE_ID`, `E46_GOOGLE_SECRET` | – | Turn on "Continue with Google", see below. Needs `E46_URL` |
| `E46_SECURE_COOKIE` | `1` with accounts | `0` only to try it without HTTPS on another machine |

## Run it on your server

One program for several people. Each has an account, each account has one or more cars, and each car has its own database, photos,
settings, 3D model and catalogue. In the app nobody sees the cars of others, not even the admin. A new car starts empty, as an E46 sedan.
People log in with email and password, or with Google. The admin sends invitation links (Profile > People); with `E46_SIGNUP=1` anybody can
create an account. There are no emails: whoever forgets the password asks the admin for a password link.

The app speaks plain HTTP on port 8046 and needs a reverse proxy with HTTPS in front. The examples use `sofreg.it`; replace it if the
app gets another name. It has to be a (sub)domain of its own, not a folder like `sofreg.it/car`.

### sofreg.it

That server runs its services as Podman containers under systemd, with Caddy in front. `deploy/deploy.sh` builds the image here, copies it
over and runs `deploy/install.sh` there with sudo, for the first time and for every update. The data is in `/opt/stack/tracky/data`; before
an update a copy goes to `/opt/stack/tracky/backup/before-update`.

```sh
deploy/deploy.sh
sudo journalctl -u tracky                                       # on the server, like the next one
sudo podman exec systemd-tracky e46 user reset you@example.com
```

### Automatic deployment

Every push runs `cargo test` on GitHub (`.github/workflows/deploy.yml`). On `main` it then publishes the image as
`ghcr.io/milaramd/tracky`, tagged `main` and with the commit. The server looks for a new `main` every 5 minutes and puts it live. If that
does not start, `tracky-deploy` puts back the old image and the data from before the update, and does not try that image again.

Set it up once, after `deploy/deploy.sh` has run and the first image is published:

1. GitHub: profile > Packages > tracky > Package settings > Change visibility > Public. The server has no login there.
2. `deploy/setup-auto.sh` copies `tracky-deploy` and its timer to the server, puts the published image live and turns the timer on. It asks
   for the sudo password. `sudo journalctl -u tracky-deploy` on the server shows what each update did.

From then on `main` decides what runs: an image from `deploy/deploy.sh` is replaced within 5 minutes. Changes to `tracky.container` and
the other files in `deploy/` are not part of the image and still have to be installed by hand.

In `/opt/stack/tracky`, `data-before-update` is the data from before the last update and `data-failed-update` that of the last one that
did not start. Delete `failed-image` to try the same image again.

### Login with Google

1. <https://console.cloud.google.com/auth/clients>: create a project, fill in the consent screen (External) and publish it, or only listed
   test users can log in. It asks for the email address only, so Google does not have to review it.
2. Create a client of type Web application, with the redirect URI `https://sofreg.it/api/google/callback`.
3. Put its id and secret into `E46_GOOGLE_ID` and `E46_GOOGLE_SECRET` (on sofreg.it: `/opt/stack/tracky/tracky.env`) and restart.

An account with a password is not opened by a Google account with the same address, because nobody has checked who created it. Log in with
the password first, then Profile > Connect Google.

### With systemd

```sh
cargo build --release
sudo install -m 755 target/release/e46 /usr/local/bin/
sudo useradd --system --no-create-home --shell /usr/sbin/nologin e46
sudo install -m 600 deploy/e46.env.example /etc/e46.env && sudoedit /etc/e46.env
sudo install -m 644 deploy/e46.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now e46
```

Then the proxy: `deploy/Caddyfile` (gets the certificate by itself) or `deploy/nginx.conf` (certificate from certbot).
Switch off the site that answers on this name now, and keep a copy of it.

Create the first account, the admin, in one of two ways:

- `sudo journalctl -u e46 | grep 'enter the code' | tail -1` shows a setup code. Open `https://sofreg.it/setup` and enter it.
  The code changes with every start and is gone once there is an account.
- `sudo -u e46 env E46_DATA=/var/lib/e46 E46_URL=https://sofreg.it e46 user add you@example.com --admin` prints a link that sets the password.

`e46 user reset EMAIL` prints a new password link, also for an admin who is locked out. `e46 user list` shows who has which folder.
Run these as the user `e46`, never as root: files that belong to root stop the service.

### With docker compose

```sh
export E46_SITE=sofreg.it
docker compose -f deploy/compose.yaml up -d --build
docker compose -f deploy/compose.yaml logs e46        # the setup code
docker compose -f deploy/compose.yaml exec e46 e46 user add you@example.com --admin     # or this
```

This includes Caddy. If the server already has a web server on port 443, remove the `caddy` service, publish `127.0.0.1:8046:8046`
from `e46`, and set `E46_TRUSTED_PROXIES` to `172.30.46.1`, the address under which the host appears in the container.

### Move the data from the phone

1. Phone: Settings > Download backup.
2. Server: log in, Settings > Restore backup, choose the zip. It replaces everything in the car that is open.

Phone and server stay separate copies. The other direction works the same way. What you entered under Car > Edit details
is in the backup; what the phone knows from its own catalogue, such as the build date, is not. eBay keys and an own 3D model are not in it either.

### Back up the server

`e46 copy FOLDER` copies the whole data folder with all accounts while the server runs. It reads the databases through SQLite; a plain
`cp` or `rsync` of a running `e46.db` can give a broken copy. The folder must be empty or new.

```sh
sudo install -d -o e46 -g e46 -m 700 /var/backups/e46
sudo -u e46 env E46_DATA=/var/lib/e46 e46 copy /var/backups/e46/$(date +%F)
```

```sh
docker compose -f deploy/compose.yaml exec e46 e46 copy /backup/today
docker compose -f deploy/compose.yaml cp e46:/backup/today ./e46-$(date +%F)
docker compose -f deploy/compose.yaml exec e46 rm -r /backup/today
```

The copy holds password hashes, sessions and eBay keys: keep it as safe as the server. To go back, stop the service, put the copy in
place of `/var/lib/e46` (owner `e46`) and start it.

### Update

Make a copy first: a newer version may convert the databases, and an older one then refuses to open them.

```sh
git pull && cargo build --release
sudo install -m 755 target/release/e46 /usr/local/bin/ && sudo systemctl restart e46
```

```sh
git pull && docker compose -f deploy/compose.yaml up -d --build
```

### One car with a single password

Without `E46_USERS` the server runs like on the phone. Put `E46_PASSWORD=...` and `E46_SECURE_COOKIE=1` in `/etc/e46.env` instead, or:

```sh
docker build -t e46 .
docker run -d --name e46 -p 127.0.0.1:8046:8046 -v e46:/data --env-file e46.env e46
```

The container listens on all its interfaces, so `E46_PASSWORD` is required. It runs as uid 10001; a bind mount has to be writable for it.

### Data folder with accounts

```
accounts.db                    names, password hashes, sessions, links, who owns which car
users/<user>/cars/<car>/       a data folder like that of the phone: e46.db, photos/, thumbs/
    models/, catalog.json      only after an upload
```

A `catalog.json` directly in `E46_DATA` replaces the built-in one for everybody. `seed.json` is not used with accounts.

### Another car

Car > Upload a model takes any of: `body.glb`, `mech.glb` (underside and engine), `models.json` (which mesh is which part) and
`catalog.json`. What is missing stays the built-in E46.

- Every mesh is named `zone__part`, like `hood__panel`. The zones are those of the built-in `models.json`; an unknown one is refused.
- Metres, front towards +Z, up +Y, left of the car +X, at most 64 MB, no Draco or Meshopt compression, textures inside the file.
- `models.json` is `{"nodes": {"hood__panel": ["part id", ...]}}`. Start from the current one, the form has links to both files.
- The markers for parts without a mesh and the camera positions are those of an E46.

## Backup

`GET /api/export` returns a zip with everything: `backup.json` and `photos/`.

```sh
# login.json: {"password":"..."}, chmod 600
curl -sf -c /tmp/e46.jar -H 'Content-Type: application/json' -d @login.json \
    http://127.0.0.1:8046/api/login
curl -sf -b /tmp/e46.jar -OJ http://127.0.0.1:8046/api/export
```

Restoring **replaces everything** in the running instance:

```sh
curl -f -b /tmp/e46.jar -H 'Content-Type: application/zip' -T e46-backup-2026-12-24.zip \
    -X POST 'http://127.0.0.1:8046/api/import?confirm=replace'
```

With accounts, `/api/login` takes `{"name":"<email>","password":"..."}` and the backup is that of the open car.

Or stop the service and copy the data directory, or use `e46 copy` (see above). Do not copy `e46.db` alone while the
app runs: recent changes are still in `e46.db-wal`.

## Test

```sh
cargo test
```

## Data and model

- `data/catalog.json`: 194 diagrams, 2180 rows. `conf` says where a number comes from: `exact` (RealOEM, type AM11),
  `e46` (listed for the E46, not this exact car), `unverified` (no source). Part ids come from diagram id + position: keep them when editing.
- `static/models/body.glb` is the coupé model reworked into the sedan, `mech.glb` is built from scratch. `models.json` links mesh names to part ids.
- To rebuild the sedan from the local `tools/norm.blend` with its packed textures, run `python tools/body.py`.
  It uses `tools/sedan_details.py` for the cabin, lamps and exterior fittings. Install DejaVu Sans (`DejaVuSans.ttf`) for the instrument and radio symbols. Set `OUT` to an existing directory for a trial build.
- To refresh the shared models from `assets/`, run `python tools/build_models.py`, then `python tools/bake_ao.py`,
  then `python tools/bake_shadow.py`. The two models share the same lighting bake. Tracky supplies paint and plate text per car.
- The model build uses Blender's `bpy`, NumPy, SciPy, Shapely, Pillow, Embreex and OpenCV. Running the app only needs the finished files.
- `API.md` describes the HTTP API.
