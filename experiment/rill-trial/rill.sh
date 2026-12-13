#!/bin/bash
# Runs the Rill command line from its container image on the project in ./project.
#   ./rill.sh validate        build the project and run its checks
#   ./rill.sh start           serve the dashboard at http://localhost:9009
cd "$(dirname "$0")"
PORTS=""; EXTRA=""
[ "$1" = "start" ] && PORTS="-p 127.0.0.1:9009:9009 --name rill-trial -d" && EXTRA="--no-open --allowed-origins http://localhost:9009"
docker run --rm $PORTS --platform linux/amd64 -v "$PWD/project":/project -w /project --entrypoint rill rilldata/rill:v0.93.5 "$@" $EXTRA
