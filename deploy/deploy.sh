#!/bin/bash
# Builds the image here, copies it to the server and installs it there. Asks for the sudo password.
set -euo pipefail
cd "$(dirname "$0")/.."
host=marcel@sofreg.it port=10960

docker build -t localhost/tracky:latest .
ssh -p "$port" "$host" mkdir -p tracky
docker save localhost/tracky:latest | gzip | ssh -p "$port" "$host" 'cat > tracky/tracky.tar.gz'
scp -P "$port" deploy/{install.sh,tracky.container,tracky.network,tracky.env} "$host:tracky/"
ssh -t -p "$port" "$host" sudo bash tracky/install.sh
