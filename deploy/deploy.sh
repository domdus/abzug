#!/bin/bash
# Rollt den aktuellen Commit dieses Repos in den Abzug-LXC.
#
#   ./deploy/deploy.sh
#
# Es wird bewusst der Stand des letzten Commits ausgeliefert (git archive),
# nicht das Arbeitsverzeichnis: was laeuft, ist damit immer das, was im Repo
# steht. Nicht committete Aenderungen werden nur gemeldet.
set -euo pipefail

CTID="${CTID:-127}"
PVE="${PVE:-}"
KEY="${KEY:-$HOME/.ssh/id_ed25519}"
URL="${URL:-}"   # z. B. http://abzug.local:8080 - leer = keine Abschlusspruefung

if [ -z "$PVE" ]; then
  echo "PVE fehlt: PVE=root@<proxmox-host> ./deploy/deploy.sh" >&2
  exit 2
fi

cd "$(dirname "$0")/.."

if [ -n "$(git status --porcelain)" ]; then
  echo "Hinweis: es gibt nicht committete Aenderungen - ausgeliefert wird der letzte Commit."
fi

REV="$(git rev-parse --short HEAD)"
TARBALL="/tmp/abzug-$REV.tar"
echo "Deploye $REV nach CT $CTID ..."

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git archive --format=tar HEAD | tar -xf - -C "$TMP"

tar -cf - -C "$TMP" . | ssh -i "$KEY" -o BatchMode=yes "$PVE" "
  cat > $TARBALL &&
  pct push $CTID $TARBALL $TARBALL &&
  pct exec $CTID -- bash -c '
    rm -rf /opt/abzug-src && mkdir -p /opt/abzug-src &&
    tar -xf $TARBALL -C /opt/abzug-src &&
    chmod +x /opt/abzug-src/deploy/install.sh &&
    /opt/abzug-src/deploy/install.sh
  '
"

echo
if [ -n "$URL" ]; then
  echo "Health:"
  curl -fsS "$URL/api/health" && echo
fi
echo "Deployed: $REV"
