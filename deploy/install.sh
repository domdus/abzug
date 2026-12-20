#!/bin/sh
# Abzug installer — idempotent. Run as root inside the container.
set -eu

PREFIX=/opt/abzug
DATA=/var/lib/abzug
CONF=/etc/abzug
SRC=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)

apt-get install -y -qq python3-fastapi python3-uvicorn python3-pydantic \
  python3-pil sane-utils sane-airscan curl ca-certificates \
  tesseract-ocr tesseract-ocr-osd tesseract-ocr-deu >/dev/null

id -u abzug >/dev/null 2>&1 || useradd --system --home "$DATA" --shell /usr/sbin/nologin abzug

install -d -o root -g root -m 0755 "$PREFIX" "$PREFIX/app" "$PREFIX/web"
install -d -o abzug -g abzug -m 0750 "$DATA" "$DATA/sessions"

install -o root -g root -m 0644 "$SRC"/app/*.py "$PREFIX/app/"
rm -rf "$PREFIX/web/assets"
cp -a "$SRC/web/." "$PREFIX/web/"
chown -R root:root "$PREFIX/web"
find "$PREFIX/web" -type d -exec chmod 0755 {} +
find "$PREFIX/web" -type f -exec chmod 0644 {} +

install -d -o root -g root -m 0750 "$CONF"
if [ ! -f "$CONF/abzug.env" ]; then
  install -o root -g root -m 0600 "$SRC/deploy/abzug.env.example" "$CONF/abzug.env"
  echo "Hinweis: $CONF/abzug.env neu angelegt (Archiv-Ziele noch leer)."
fi

install -o root -g root -m 0644 "$SRC/deploy/abzug.service" /etc/systemd/system/abzug.service
# airscan.conf gehoert dem Dienstbenutzer, damit die Oberflaeche Geraete
# hinzufuegen kann, ohne dass der Dienst als root laeuft.
touch /etc/sane.d/airscan.conf
chown abzug:abzug /etc/sane.d/airscan.conf
chmod 0644 /etc/sane.d/airscan.conf

systemctl daemon-reload
systemctl enable abzug.service >/dev/null
# restart, nicht "enable --now": bei laufendem Dienst laedt --now keinen neuen Code
systemctl restart abzug.service
sleep 2
systemctl --no-pager --lines=0 status abzug.service | head -5
curl -fsS http://127.0.0.1:8080/api/health && echo
