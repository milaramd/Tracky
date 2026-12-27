# e46

Tracks the parts and body damage of one car. A single Rust binary with the frontend
built in; data lives in SQLite plus a directory of photos.

## Quick start

The archive ships a Linux x86_64 build and a filled database (work list, damage marks, photos):

```sh
E46_DATA=./data-dir ./bin/e46          # http://127.0.0.1:8046
```

To open it from a phone on the same network, set a password:

```sh
E46_BIND=0.0.0.0:8046 E46_PASSWORD=something-long E46_DATA=./data-dir ./bin/e46
```

## Shopping and costs

The Shopping tab holds everything bought or still to buy, with prices and links; its totals are the only place money is counted.
Import CSV shows a preview first. Columns (any order, English or Spanish headers): `part, part_id, oem, side, kind, brand, ref, shop, link, qty, unit_price, status, date, priority, note`.
`status` is `to_buy`, `bought` or `fitted`. Rows are matched to the car by `part_id` or by part number. Download CSV gives the same format, so a list can be edited in a spreadsheet and imported again.
"Find prices" uses the eBay API with your own developer keys (Car > Price search).

## Phone app

`android/` wraps the same server and page in an APK. It works offline: the server runs inside the app, on a port only the
phone can reach, and the data stays in the app's own storage. Phone and server are separate copies: move data with
Car > Download backup / Restore backup (a restore replaces everything).

```sh
export ANDROID_HOME=~/Android/Sdk          # platform 36, build-tools 36.0.0, an NDK (r28 or newer)
rustup target add aarch64-linux-android
cd android && ./gradlew assembleRelease    # app/build/outputs/apk/release/app-release.apk
```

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

### systemd

```sh
cargo build --release
sudo install -m 755 target/release/e46 /usr/local/bin/
sudo install -m 600 /dev/null /etc/e46.env
sudoedit /etc/e46.env      # E46_PASSWORD=...  E46_SECURE_COOKIE=1
sudo install -m 644 deploy/e46.service /etc/systemd/system/
sudo systemctl enable --now e46
```

### Docker

```sh
docker build -t e46 .
docker run -d --name e46 -p 127.0.0.1:8046:8046 -v e46:/data --env-file e46.env e46
```

The container listens on all its interfaces, so `E46_PASSWORD` is required. It runs as
uid 10001; a bind mount has to be writable for it.

## Reverse proxy

The original `Host` header has to reach the app, or every write is refused with 403.

Caddy does that by itself:

```
car.example.com {
    reverse_proxy 127.0.0.1:8046
}
```

nginx:

```nginx
server {
    listen 443 ssl;
    server_name car.example.com;
    # ssl_certificate ...

    client_max_body_size 512m;          # photos: 40 MB each, 512 MB per upload

    location / {
        proxy_pass http://127.0.0.1:8046;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-For $remote_addr;
    }

    location = /api/import {
        client_max_body_size 8g;        # a whole backup
        proxy_request_buffering off;
        proxy_read_timeout 15m;
        proxy_pass http://127.0.0.1:8046;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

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

Or stop the service and copy the data directory. Do not copy `e46.db` alone while the
app runs: recent changes are still in `e46.db-wal`.

## Test

```sh
cargo test
```

## Data and model

- `data/catalog.json`: 194 diagrams, 2180 rows. `conf` says where a number comes from: `exact` (RealOEM, type AM11),
  `e46` (listed for the E46, not this exact car), `unverified` (no source). Part ids come from diagram id + position: keep them when editing.
- `static/models/body.glb` is the coupé model reworked into the sedan, `mech.glb` is built from scratch. `models.json` links mesh names to part ids.
- `tools/` holds the scripts that made them, with their original absolute paths. They need Blender's `bpy` and are not needed to run the app.
- `API.md` describes the HTTP API.
