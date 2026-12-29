#!/bin/bash
# On the server: sudo bash ~/tracky/install.sh
# Installs or updates Tracky, and can be run again. In the Caddyfile it replaces the block
# of rodiride.sofreg.it and leaves the others alone. deploy.sh puts the files next to it.
set -euo pipefail
[ "$EUID" = 0 ] || { echo "run this with sudo" >&2; exit 1; }
cd "$(dirname "$0")"

stack=/opt/stack/tracky
caddyfile=/opt/stack/caddy/Caddyfile
health=http://127.0.0.1:8046/healthz

if systemctl is-active -q tracky; then
  echo "== copy of the data, in $stack/backup/before-update"
  podman exec systemd-tracky sh -c 'rm -rf /backup/before-update && e46 copy /backup/before-update'
fi

echo "== container"
podman load -q -i tracky.tar.gz
install -d -m 755 "$stack"
install -d -m 700 -o 10001 -g 10001 "$stack/data" "$stack/backup"
[ -e "$stack/tracky.env" ] || install -m 600 tracky.env "$stack/tracky.env"
install -m 644 tracky.container tracky.network /etc/containers/systemd/
systemctl daemon-reload
systemctl restart tracky
for _ in {1..30}; do curl -sf "$health" >/dev/null && break; sleep 1; done
curl -sf "$health" >/dev/null || { journalctl -u tracky -n 30 --no-pager; echo "Tracky does not answer; Caddy was not touched" >&2; exit 1; }
podman exec systemd-tracky getent hosts oauth2.googleapis.com >/dev/null \
  || echo "warning: no DNS in the container, login with Google will not work"

if ! grep -q '^sofreg\.it {' "$caddyfile"; then
  echo "== caddy, the old file stays as $caddyfile.bak-tracky"
  new=$(mktemp)
  awk '/^# Rodi Vision/{next} /^rodiride\.sofreg\.it/{skip=1} !skip{print} /^}/{skip=0}' "$caddyfile" >"$new"
  cat >>"$new" <<'EOF'
# Tracky, container on this host
sofreg.it {
	header Strict-Transport-Security "max-age=31536000"
	reverse_proxy 127.0.0.1:8046
}
EOF
  podman exec -i systemd-caddy caddy validate --adapter caddyfile --config - <"$new"
  cp -a "$caddyfile" "$caddyfile.bak-tracky"
  # Written in place: the container has this one file mounted, a new file would not be seen.
  cat "$new" >"$caddyfile"
  rm "$new"
  if ! systemctl reload caddy; then
    cat "$caddyfile.bak-tracky" >"$caddyfile"
    echo "Caddy refused the new file, the old one is back" >&2
    exit 1
  fi
fi

echo "== check, the first certificate can take a minute"
for _ in {1..60}; do curl -sf https://sofreg.it/healthz >/dev/null && break; sleep 1; done
curl -sf https://sofreg.it/healthz >/dev/null || { echo "https://sofreg.it does not answer: journalctl -u caddy" >&2; exit 1; }
echo "https://sofreg.it is up"
code=$(podman logs systemd-tracky 2>&1 | grep -o 'enter the code .*' | tail -1) || true
[ -z "$code" ] || echo "First account, the admin: open https://sofreg.it/setup and $code"
